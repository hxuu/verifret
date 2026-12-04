"""Accounts and the admin console.

Identity stays in Supabase Auth. The ``verification.profiles`` row carries the
name, company, role and access status. Every request goes through the same
``verifret_runtime`` role and row-level security as the rest of the pilot; the
database trigger on profiles is the final word on role changes, and this module
repeats those checks to return clear messages.

Invitations, direct account creation, deletion and session bans need the
Supabase service-role key (``IC_SUPABASE_SERVICE_ROLE_KEY``). Without it those
actions answer 503 while suspension is still enforced by this API.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, select, text

from ..config import settings
from .auth import PilotSession, get_pilot_session
from .models import PilotDocument, PilotOperation, PilotProfile, PilotWorkspace

router = APIRouter(tags=["accounts"])
Session = Annotated[PilotSession, Depends(get_pilot_session, scope="function")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
Company = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]
Email = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Role = Literal["reviewer", "admin"]
Status = Literal["active", "suspended"]
BAN_FOREVER = "876000h"


class AccountView(BaseModel):
    user_id: str
    email: str
    full_name: str
    company: str
    role: str
    status: str
    created_at: datetime | None
    workspace_id: str
    assurance: str
    admin_tools: bool


class AccountUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: Name | None = None
    company: Company | None = None


class AdminAccount(BaseModel):
    user_id: str
    email: str
    full_name: str
    company: str
    role: str
    status: str
    created_at: datetime | None
    last_sign_in_at: datetime | None = None
    email_confirmed: bool = True
    operations: int = 0
    documents: int = 0
    reports: int = 0
    is_self: bool = False


class AdminUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: Name | None = None
    company: Company | None = None
    role: Role | None = None
    status: Status | None = None


class AdminCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    full_name: Name = ""
    company: Company = ""
    role: Role = "reviewer"
    # Empty: send an invitation email. Set: create the account with this password.
    password: Annotated[str, Field(min_length=10, max_length=72)] | None = None


def _profile(session: PilotSession, user_id: str) -> PilotProfile:
    profile = session.db.scalar(select(PilotProfile).where(PilotProfile.user_id == user_id))
    if profile is None:
        raise HTTPException(404, "Account not found.")
    return profile


def _own_profile(session: PilotSession) -> PilotProfile:
    profile = session.db.scalar(select(PilotProfile).where(PilotProfile.user_id == session.reviewer_id))
    if profile is None:
        profile = PilotProfile(user_id=session.reviewer_id, email=session.email)
        if session.db.get_bind().dialect.name == "postgresql":
            raise HTTPException(409, "Your account profile is missing. Apply the accounts migration.")
        session.db.add(profile)
        session.db.flush()
    return profile


def _require_admin(session: PilotSession) -> None:
    if not session.is_admin:
        raise HTTPException(403, "Administrator access is required.")


def _other_active_admins(session: PilotSession, user_id: str) -> int:
    return session.db.scalar(select(func.count()).select_from(PilotProfile).where(
        PilotProfile.role == "admin", PilotProfile.status == "active", PilotProfile.user_id != user_id,
    )) or 0


def _accounts(session: PilotSession) -> list[AdminAccount]:
    if session.db.get_bind().dialect.name == "postgresql":
        rows = session.db.execute(text("select * from verification.admin_accounts()")).mappings().all()
        return [AdminAccount(**{**row, "user_id": str(row["user_id"]), "is_self": str(row["user_id"]) == session.reviewer_id})
                for row in rows]
    accounts = []
    for profile in session.db.scalars(select(PilotProfile).order_by(PilotProfile.created_at.desc())).all():
        workspace = session.db.scalar(select(PilotWorkspace.id).where(PilotWorkspace.reviewer_id == profile.user_id))
        operations = session.db.scalar(select(func.count()).select_from(PilotOperation).where(
            PilotOperation.workspace_id == workspace)) or 0 if workspace else 0
        documents = session.db.scalar(select(func.count()).select_from(PilotDocument).where(
            PilotDocument.workspace_id == workspace)) or 0 if workspace else 0
        accounts.append(AdminAccount(
            user_id=profile.user_id, email=profile.email, full_name=profile.full_name, company=profile.company,
            role=profile.role, status=profile.status, created_at=profile.created_at,
            operations=operations, documents=documents, is_self=profile.user_id == session.reviewer_id,
        ))
    return accounts


def _account(session: PilotSession, user_id: str) -> AdminAccount:
    found = next((item for item in _accounts(session) if item.user_id == user_id), None)
    if found is None:
        raise HTTPException(404, "Account not found.")
    return found


def _gotrue(method: str, path: str, **kwargs) -> httpx.Response:
    key = settings.supabase_service_role_key.strip()
    if not settings.supabase_url or not key:
        raise HTTPException(503, "Set IC_SUPABASE_SERVICE_ROLE_KEY on the API to manage accounts.")
    try:
        with httpx.Client(
            base_url=settings.supabase_url, timeout=15, trust_env=False,
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
        ) as client:
            response = client.request(method, path, **kwargs)
    except httpx.HTTPError:
        raise HTTPException(502, "Supabase Auth could not be reached.") from None
    if response.status_code >= 400:
        try:
            body = response.json()
            message = str(body.get("msg") or body.get("message") or body.get("error_description") or "")
        except ValueError:
            message = ""
        status = 409 if response.status_code in {409, 422} else 502
        raise HTTPException(status, message[:200] or "Supabase Auth refused the request.")
    return response


def _web_origin() -> str:
    origin = settings.web_origin.strip() or (settings.cors_origins[0] if settings.cors_origins else "")
    return origin.rstrip("/")


# ---------------------------------------------------------------- self-service


def account_view(session: PilotSession) -> AccountView:
    profile = _own_profile(session)
    return AccountView(
        user_id=session.reviewer_id, email=profile.email or session.email, full_name=profile.full_name,
        company=profile.company, role=profile.role, status=profile.status, created_at=profile.created_at,
        workspace_id=session.workspace_id, assurance=session.assurance, admin_tools=profile.role == "admin",
    )


@router.get("/account", response_model=AccountView)
def read_account(session: Session):
    return account_view(session)


@router.put("/account", response_model=AccountView)
def update_account(data: AccountUpdate, session: Session):
    changes = data.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(422, "Change your name or company.")
    profile = _own_profile(session)
    for key, value in changes.items():
        setattr(profile, key, value)
    session.db.flush()
    return account_view(session)


@router.delete("/account", status_code=204)
def delete_account(session: Session):
    profile = _own_profile(session)
    if profile.role == "admin" and _other_active_admins(session, session.reviewer_id) == 0:
        raise HTTPException(409, "Promote another administrator before deleting the last admin account.")
    operations = session.db.scalar(select(func.count()).select_from(PilotOperation).where(
        PilotOperation.workspace_id == session.workspace_id)) or 0
    if operations:
        raise HTTPException(409, "Your workspace still holds shipment files and their audit trail. "
                                 "Ask an administrator to suspend the account instead.")
    _gotrue("DELETE", f"/auth/v1/admin/users/{session.reviewer_id}")


# ---------------------------------------------------------------------- admin


@router.get("/admin/accounts", response_model=list[AdminAccount])
def admin_accounts(session: Session):
    _require_admin(session)
    return _accounts(session)


@router.get("/admin/capabilities")
def admin_capabilities(session: Session):
    _require_admin(session)
    return {"service_key": bool(settings.supabase_service_role_key.strip() and settings.supabase_url)}


@router.put("/admin/accounts/{user_id}", response_model=AdminAccount)
def admin_update(user_id: UUID, data: AdminUpdate, session: Session):
    _require_admin(session)
    target = _profile(session, str(user_id))
    changes = data.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(422, "Nothing to change.")
    role_change = "role" in changes and changes["role"] != target.role
    status_change = "status" in changes and changes["status"] != target.status
    if (role_change or status_change) and target.user_id == session.reviewer_id:
        raise HTTPException(409, "You cannot change your own role or access. Ask another administrator.")
    removes_admin = target.role == "admin" and target.status == "active" and (
        changes.get("role", "admin") != "admin" or changes.get("status", "active") != "active")
    if removes_admin and _other_active_admins(session, target.user_id) == 0:
        raise HTTPException(409, "Keep at least one active administrator.")
    for key, value in changes.items():
        setattr(target, key, value)
    session.db.flush()
    if status_change:
        _ban(target.user_id, changes["status"] == "suspended")
    return _account(session, target.user_id)


def _ban(user_id: str, banned: bool) -> None:
    """Revoke Supabase sessions too, when the service key is configured."""
    if settings.supabase_service_role_key.strip() and settings.supabase_url:
        _gotrue("PUT", f"/auth/v1/admin/users/{user_id}", json={"ban_duration": BAN_FOREVER if banned else "none"})


@router.post("/admin/accounts", status_code=201, response_model=AdminAccount)
def admin_create(data: AdminCreate, session: Session):
    _require_admin(session)
    metadata = {"full_name": data.full_name, "company": data.company}
    if data.password:
        response = _gotrue("POST", "/auth/v1/admin/users", json={
            "email": str(data.email), "password": data.password, "email_confirm": True, "user_metadata": metadata,
        })
    else:
        response = _gotrue("POST", "/auth/v1/invite", json={"email": str(data.email), "data": metadata},
                           params={"redirect_to": f"{_web_origin()}/auth/callback"})
    try:
        user_id = str(UUID(str(response.json()["id"])))
    except (KeyError, TypeError, ValueError):
        raise HTTPException(502, "Supabase Auth returned an unexpected answer.") from None
    profile = session.db.scalar(select(PilotProfile).where(PilotProfile.user_id == user_id))
    if profile is None:
        raise HTTPException(409, "The account was created but its profile is missing. Apply the accounts migration.")
    profile.full_name, profile.company = data.full_name, data.company
    if data.role != profile.role:
        profile.role = data.role
    session.db.flush()
    return _account(session, user_id)


@router.post("/admin/accounts/{user_id}/reset-password", status_code=202)
def admin_reset_password(user_id: UUID, session: Session):
    _require_admin(session)
    target = _profile(session, str(user_id))
    _gotrue("POST", "/auth/v1/recover", json={"email": target.email},
            params={"redirect_to": f"{_web_origin()}/auth/callback"})
    return {"sent": True}


@router.delete("/admin/accounts/{user_id}", status_code=204)
def admin_delete(user_id: UUID, session: Session):
    _require_admin(session)
    target = _profile(session, str(user_id))
    if target.user_id == session.reviewer_id:
        raise HTTPException(409, "Use your account page to delete your own account.")
    if target.role == "admin" and target.status == "active" and _other_active_admins(session, target.user_id) == 0:
        raise HTTPException(409, "Keep at least one active administrator.")
    if _account(session, target.user_id).operations:
        raise HTTPException(409, "This workspace holds shipment files and an audit trail. Suspend the account instead.")
    _gotrue("DELETE", f"/auth/v1/admin/users/{target.user_id}")
