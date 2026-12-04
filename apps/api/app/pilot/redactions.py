"""Sensitive terms a workspace never wants sent to an external AI reader.

Before document text leaves the API for an OpenAI-compatible endpoint or the
Codex CLI, every saved term is replaced with ``[REDACTED]``. The deterministic
grounding step still checks quotes against the *original* parse, so a proposal
that only exists because of the placeholder is dropped rather than repaired.
The stored originals, previews, evidence and reports are never altered.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, select

from .auth import PilotSession, get_pilot_session
from .models import PilotRedactionTerm

PLACEHOLDER = "[REDACTED]"
MAX_TERMS = 200

router = APIRouter(prefix="/pilot", tags=["sensitive terms"])
Session = Annotated[PilotSession, Depends(get_pilot_session, scope="function")]
Term = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]


class TermInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    term: Term


class TermsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    terms: Annotated[list[Term], Field(min_length=1, max_length=MAX_TERMS)]


class TermView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    term: str
    created_at: datetime


class PreviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: Annotated[str, StringConstraints(max_length=4000)]


def normalise(term: str) -> str:
    return re.sub(r"\s+", " ", term).strip()


def workspace_terms(session: PilotSession) -> tuple[str, ...]:
    rows = session.db.scalars(select(PilotRedactionTerm.term).where(
        PilotRedactionTerm.workspace_id == session.workspace_id,
    )).all()
    return tuple(rows)


def pattern(terms: tuple[str, ...] | list[str]) -> re.Pattern[str] | None:
    cleaned = sorted({normalise(term) for term in terms if normalise(term)}, key=len, reverse=True)
    if not cleaned:
        return None
    parts = []
    for term in cleaned:
        body = r"\s+".join(re.escape(piece) for piece in term.split(" "))
        # Word-ish boundaries so "SA" does not eat the middle of "VISA".
        left = r"(?<![\w])" if re.match(r"\w", term) else ""
        right = r"(?![\w])" if re.search(r"\w$", term) else ""
        parts.append(f"{left}{body}{right}")
    return re.compile("|".join(parts), re.IGNORECASE)


def redact(text: str, terms: tuple[str, ...] | list[str]) -> tuple[str, int]:
    compiled = pattern(terms)
    if compiled is None:
        return text, 0
    return compiled.subn(PLACEHOLDER, text)


def fingerprint(terms: tuple[str, ...] | list[str]) -> str:
    joined = "\0".join(sorted({normalise(term).lower() for term in terms}))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest() if joined else ""


def _existing(session: PilotSession, term: str, ignore: str | None = None) -> bool:
    query = select(PilotRedactionTerm.id).where(
        PilotRedactionTerm.workspace_id == session.workspace_id,
        func.lower(PilotRedactionTerm.term) == term.lower(),
    )
    if ignore:
        query = query.where(PilotRedactionTerm.id != ignore)
    return session.db.scalar(query.limit(1)) is not None


def _count(session: PilotSession) -> int:
    return session.db.scalar(select(func.count()).select_from(PilotRedactionTerm).where(
        PilotRedactionTerm.workspace_id == session.workspace_id,
    )) or 0


def _get(session: PilotSession, term_id: UUID) -> PilotRedactionTerm:
    row = session.db.scalar(select(PilotRedactionTerm).where(
        PilotRedactionTerm.id == str(term_id), PilotRedactionTerm.workspace_id == session.workspace_id,
    ))
    if row is None:
        raise HTTPException(404, "Sensitive term not found.")
    return row


@router.get("/redactions", response_model=list[TermView])
def list_terms(session: Session):
    return session.db.scalars(select(PilotRedactionTerm).where(
        PilotRedactionTerm.workspace_id == session.workspace_id,
    ).order_by(func.lower(PilotRedactionTerm.term))).all()


@router.post("/redactions", status_code=201, response_model=list[TermView])
def add_terms(data: TermsInput, session: Session):
    """Add one or many terms. Duplicates (any case) are skipped, not errors."""
    added: list[PilotRedactionTerm] = []
    seen: set[str] = set()
    total = _count(session)
    for raw in data.terms:
        term = normalise(raw)
        key = term.lower()
        if key in seen or _existing(session, term):
            continue
        if total + len(added) >= MAX_TERMS:
            raise HTTPException(422, f"A workspace can keep at most {MAX_TERMS} sensitive terms.")
        seen.add(key)
        row = PilotRedactionTerm(workspace_id=session.workspace_id, term=term)
        session.db.add(row)
        added.append(row)
    session.db.flush()
    return added


@router.put("/redactions/{term_id}", response_model=TermView)
def update_term(term_id: UUID, data: TermInput, session: Session):
    row = _get(session, term_id)
    term = normalise(data.term)
    if _existing(session, term, ignore=row.id):
        raise HTTPException(409, "That term is already on the list.")
    row.term = term
    session.db.flush()
    return row


@router.delete("/redactions/{term_id}", status_code=204)
def delete_term(term_id: UUID, session: Session):
    session.db.delete(_get(session, term_id))
    session.db.flush()


@router.delete("/redactions", status_code=204)
def clear_terms(session: Session):
    for row in session.db.scalars(select(PilotRedactionTerm).where(
        PilotRedactionTerm.workspace_id == session.workspace_id,
    )).all():
        session.db.delete(row)
    session.db.flush()


@router.post("/redactions/preview")
def preview_redaction(data: PreviewInput, session: Session):
    """Show exactly what the AI reader would receive for a sample text."""
    text, count = redact(data.text, workspace_terms(session))
    return {"text": text, "replacements": count}
