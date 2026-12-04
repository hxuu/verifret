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
import unicodedata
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


# --- Obfuscation-resistant matching ---------------------------------------------------------
# A document (or a tester) can hide a sensitive term from a naive matcher with case changes,
# accents, full-width or look-alike letters, invisible characters, or separators between the
# letters ("A.t.l.a.s", "A t l a s"). Matching therefore runs on a folded copy of the text and
# maps each hit back to the original characters, so the replacement covers the exact span.

HOMOGLYPHS = str.maketrans({
    # Cyrillic
    "а": "a", "в": "b", "е": "e", "ё": "e", "к": "k", "м": "m", "н": "h", "о": "o", "р": "p",
    "с": "c", "т": "t", "у": "y", "х": "x", "і": "i", "ї": "i", "ј": "j", "ѕ": "s", "ԁ": "d",
    "һ": "h", "ӏ": "l", "ԛ": "q", "ԝ": "w", "ɡ": "g",
    # Greek
    "α": "a", "β": "b", "ε": "e", "η": "n", "ι": "i", "κ": "k", "μ": "u", "ν": "v", "ο": "o",
    "ρ": "p", "τ": "t", "υ": "u", "χ": "x", "ϲ": "c", "ζ": "z",
    # Latin look-alikes
    "ı": "i", "ł": "l", "ø": "o", "đ": "d", "ħ": "h", "ŀ": "l", "ſ": "s",
})
LEET = {
    "a": "a4@", "b": "b8", "e": "e3€", "g": "g9", "i": "i1!|l", "l": "l1|i", "o": "o0",
    "s": "s5$", "t": "t7+", "z": "z2",
}
SEPARATOR = r"[\W_]{0,3}"


def fold_char(char: str) -> str:
    if unicodedata.category(char) == "Cf":  # zero-width spaces, joiners, soft hyphens, bidi marks
        return ""
    decomposed = unicodedata.normalize("NFKD", char)
    stripped = "".join(item for item in decomposed if not unicodedata.combining(item))
    return stripped.casefold().translate(HOMOGLYPHS)


def fold(text: str) -> tuple[str, list[int]]:
    """Folded text plus, for each folded character, the index of its original character."""
    out: list[str] = []
    positions: list[int] = []
    for index, char in enumerate(text):
        for item in fold_char(char):
            out.append(item)
            positions.append(index)
    return "".join(out), positions


def core(term: str) -> str:
    folded, _ = fold(term)
    return "".join(char for char in folded if char.isalnum())


def term_regex(term: str) -> str | None:
    letters = core(term)
    if len(letters) < 2:
        return None
    numeric = letters.isdigit()
    parts = []
    for char in letters:
        variants = char if numeric or char not in LEET else LEET[char]
        parts.append("[" + "".join(re.escape(item) for item in variants) + "]")
    body = SEPARATOR.join(parts)
    if numeric:
        return rf"(?<!\d){body}(?!\d)"
    return rf"(?<![^\W_]){body}(?![^\W_])"


def variants(term: str) -> list[str]:
    """The term itself, plus its digits alone when it carries a long number (RC, NIF, IBAN)."""
    out = [term]
    digits = "".join(char for char in core(term) if char.isdigit())
    if len(digits) >= 6 and digits != core(term):
        out.append(digits)
    return out


def pattern(terms: tuple[str, ...] | list[str]) -> re.Pattern[str] | None:
    pieces = {item for term in terms for item in (term_regex(value) for value in variants(term)) if item}
    if not pieces:
        return None
    # Longest first so a longer term wins over a term it contains.
    return re.compile("|".join(sorted(pieces, key=len, reverse=True)))


def spans(text: str, terms: tuple[str, ...] | list[str]) -> list[tuple[int, int]]:
    compiled = pattern(terms)
    if compiled is None or not text:
        return []
    folded, positions = fold(text)
    found: list[tuple[int, int]] = []
    for match in compiled.finditer(folded):
        if match.end() == match.start():
            continue
        start, end = positions[match.start()], positions[match.end() - 1] + 1
        if found and start <= found[-1][1]:
            found[-1] = (found[-1][0], max(found[-1][1], end))
        else:
            found.append((start, end))
    return found


def redact(text: str, terms: tuple[str, ...] | list[str]) -> tuple[str, int]:
    hits = spans(text, terms)
    for start, end in reversed(hits):
        text = text[:start] + PLACEHOLDER + text[end:]
    return text, len(hits)


def contains_term(text: str | None, terms: tuple[str, ...] | list[str]) -> bool:
    return bool(text) and bool(spans(text, terms))


def workspace_terms(session: PilotSession) -> tuple[str, ...]:
    rows = session.db.scalars(select(PilotRedactionTerm.term).where(
        PilotRedactionTerm.workspace_id == session.workspace_id,
    )).all()
    return tuple(rows)


MATCHER_VERSION = "2"


def fingerprint(terms: tuple[str, ...] | list[str]) -> str:
    joined = "\0".join(sorted({core(term) for term in terms}))
    return hashlib.sha256(f"{MATCHER_VERSION}\0{joined}".encode("utf-8")).hexdigest() if joined else ""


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
