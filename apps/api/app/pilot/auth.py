import base64
import binascii
import json
from collections.abc import Iterator
from dataclasses import dataclass
from uuid import UUID

import httpx
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..guard import require
from .models import PilotProfile, PilotWorkspace


@dataclass(frozen=True)
class PilotSession:
    reviewer_id: str
    workspace_id: str
    assurance: str
    db: Session
    token: str
    role: str = "reviewer"
    email: str = ""

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


bearer = HTTPBearer(auto_error=False)


def supabase_client(token: str) -> httpx.Client:
    return httpx.Client(
        base_url=settings.supabase_url,
        headers={"apikey": settings.supabase_publishable_key, "Authorization": f"Bearer {token}"},
        timeout=10,
        trust_env=False,
    )


def verified_identity(token: str) -> tuple[str, str]:
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise HTTPException(503, "Pilot sign-in is unavailable")
    try:
        with supabase_client(token) as client:
            response = client.get("/auth/v1/user")
    except httpx.HTTPError:
        raise HTTPException(503, "Pilot sign-in is unavailable") from None
    if response.status_code >= 500:
        raise HTTPException(503, "Pilot sign-in is unavailable")
    if response.status_code != 200:
        raise HTTPException(401, "A valid reviewer session is required")
    # Supabase accepted this exact token. Only then read its assurance claim.
    try:
        user_id = str(UUID(response.json()["id"]))
        payload = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if claims.get("sub") != user_id or claims.get("role") != "authenticated":
            raise ValueError
    except (AttributeError, KeyError, IndexError, TypeError, ValueError, binascii.Error):
        raise HTTPException(401, "A valid reviewer session is required") from None
    return user_id, "aal2" if claims.get("aal") == "aal2" else "aal1"


def get_pilot_session(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Iterator[PilotSession]:
    if not credentials or len(credentials.credentials) > 8192:
        raise HTTPException(401, "A valid reviewer session is required")
    token = credentials.credentials
    reviewer_id, assurance = verified_identity(token)
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        require(f"reviewer-write:{reviewer_id}", settings.reviewer_writes_per_minute)
    if db.get_bind().dialect.name != "postgresql":
        raise HTTPException(503, "Pilot storage is unavailable")
    # The transaction-local identity is cleared before a pooled connection is reused.
    with db.begin():
        db.execute(text("SET LOCAL ROLE verifret_runtime"))
        db.execute(text("SELECT set_config('request.jwt.claim.sub', :subject, true)"), {"subject": reviewer_id})
        profile = db.scalar(select(PilotProfile).where(PilotProfile.user_id == reviewer_id))
        if profile is not None and profile.status != "active":
            raise HTTPException(403, "This account is suspended. Contact your administrator.")
        workspace_id = db.scalar(select(PilotWorkspace.id).where(PilotWorkspace.reviewer_id == reviewer_id))
        if not workspace_id:
            raise HTTPException(403, "A pilot invitation and workspace are required")
        yield PilotSession(
            reviewer_id, workspace_id, assurance, db, token,
            role=profile.role if profile else "reviewer", email=profile.email if profile else "",
        )
