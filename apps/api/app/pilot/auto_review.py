"""Automatic review of one import procedure.

Pipeline, in this order, for every current document of the procedure:

1. censor   – the workspace's sensitive terms are replaced with [REDACTED] in the text
2. read     – the AI reader proposes facts from the censored text only
3. ground   – each proposal must be stated by its own quote in the original document
              (same number and unit, same currency, same date); anything else is dropped
4. guard    – a grounded value or quote that matches a sensitive term is withheld
5. record   – surviving facts are saved as observations made by the model, no human step;
              a person's own observation of a field always wins over the model's
6. check    – all documents are compared with each other (procedure consistency rules)
7. ask      – every failing rule asks a person to validate it: the document is wrong,
              or the reader misread it (which excludes the model's observation)
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select

from ..config import settings
from ..guard import require
from . import evidence_text as ev
from . import provider as providers
from .acknowledgments import AcknowledgmentView, PilotAcknowledgment, acknowledgments_query
from .llm import Suggestion, suggest_fields
from .models import PilotDocument, new_id
from .redactions import workspace_terms
from .review import evaluate_snapshot
from .review_models import PilotFieldRevision, PilotRun
from .review_routes import RunView, current_documents, get_run, latest_revisions, load_snapshot
from .review_types import DATE_FIELDS, MONEY_FIELDS, WEIGHT_FIELDS, decimal_text, normalize_value
from .router import Session, get_operation
from .storage import read_original

router = APIRouter(prefix="/pilot", tags=["automatic review"])
MAX_DOCUMENTS = 12


class ExtractedFact(BaseModel):
    field: str
    value: str
    unit: str | None
    quote: str
    page: int | None = None
    sheet: str | None = None
    cell: str | None = None
    confidence: float
    status: Literal["recorded", "unchanged", "kept_reviewer", "rejected_before", "conflict"]
    alternatives: tuple[str, ...] = ()


class DocumentOutcome(BaseModel):
    document_id: str
    filename: str
    backend: str | None = None
    redacted: int = 0
    withheld: int = 0
    facts: list[ExtractedFact] = []
    error: str | None = None


class AutoReview(BaseModel):
    run: RunView
    documents: list[DocumentOutcome]
    pipeline: tuple[str, ...] = ("censor", "read", "ground", "guard", "record", "check", "ask")


def canonical(suggestion: Suggestion) -> str:
    if suggestion.field in WEIGHT_FIELDS | MONEY_FIELDS:
        options = ev.readings(suggestion.value)
        return decimal_text(options.pop()) if len(options) == 1 else suggestion.value
    return suggestion.value


def page_source(document: PilotDocument, suggestion: Suggestion) -> dict | None:
    if suggestion.source:
        return suggestion.source.model_dump(mode="json") if hasattr(suggestion.source, "model_dump") else dict(suggestion.source)
    pages = (document.preview or {}).get("pdf", {}).get("pages", [])
    page = next((item for item in pages if int(item.get("page", 0)) == (suggestion.page or 0)), None)
    if page is None:
        return None
    # The quote was found in the page text but not located on the image: cite the whole page.
    return {"format": "pdf", "page": int(page["page"]), "box": [0, 0, float(page["width"]), float(page["height"])]}


def choose(suggestions: tuple[Suggestion, ...]) -> dict[tuple[str, str], tuple[Suggestion, tuple[str, ...]]]:
    """One suggestion per (field, scope). Distinct values for the same total are kept as alternatives."""
    grouped: dict[str, list[Suggestion]] = defaultdict(list)
    for item in suggestions:
        grouped[item.field].append(item)
    chosen: dict[tuple[str, str], tuple[Suggestion, tuple[str, ...]]] = {}
    for name, items in grouped.items():
        items.sort(key=lambda item: item.confidence, reverse=True)
        if name in {"component_weight", "component_amount"}:
            for index, item in enumerate(items, start=1):
                chosen[(name, f"line-{index}")] = (item, ())
            continue
        best = items[0]
        others = tuple(sorted({f"{canonical(item)} {item.unit or ''}".strip() for item in items[1:]
                               if (canonical(item), item.unit) != (canonical(best), best.unit)}))
        chosen[(name, "shipment")] = (best, others)
    return chosen


def add_revision(session, document: PilotDocument, *, observation_id: str | None, revision: int, payload: dict):
    row = PilotFieldRevision(
        operation_id=document.operation_id, workspace_id=session.workspace_id, document_id=document.id,
        observation_id=observation_id or new_id(), revision=revision, reviewer_id=session.reviewer_id,
        payload=payload,
    )
    session.db.add(row)
    return row


def exclude(session, document: PilotDocument, latest: PilotFieldRevision, reason: str = "superseded") -> None:
    add_revision(session, document, observation_id=latest.observation_id, revision=latest.revision + 1,
                 payload={**latest.payload, "status": "excluded", "excluded_reason": reason})


@router.post("/operations/{operation_id}/auto-review", status_code=201)
def auto_review(operation_id: UUID, session: Session, response: Response) -> AutoReview:
    get_operation(session, operation_id, lock=True, active=True)
    require(f"auto-review:{session.reviewer_id}", max(1, settings.llm_calls_per_minute // 2))
    documents = [session.db.get(PilotDocument, item.id) for item in current_documents(session, operation_id)]
    if not documents:
        raise HTTPException(409, "Upload at least one document before the automatic review.")
    if len(documents) > MAX_DOCUMENTS:
        raise HTTPException(422, f"The automatic review handles up to {MAX_DOCUMENTS} documents per procedure.")
    reader = providers.resolve(session.workspace_id)
    terms = workspace_terms(session)
    latest = latest_revisions(PilotFieldRevision, session, operation_id, [item.id for item in documents])
    outcomes: list[DocumentOutcome] = []

    for document in documents:
        outcome = DocumentOutcome(document_id=document.id, filename=document.filename)
        outcomes.append(outcome)
        try:
            original = read_original(session, document) if document.format == "pdf" else None
            result = suggest_fields(document.preview, original, reader, redactions=terms)
        except HTTPException as exc:
            outcome.error = str(exc.detail)
            continue
        outcome.backend, outcome.redacted, outcome.withheld = result.backend, result.redacted, result.withheld
        current = [row for row in latest if row.document_id == document.id]
        for (name, scope), (suggestion, alternatives) in choose(result.suggestions).items():
            fact = ExtractedFact(
                field=name, value=canonical(suggestion), unit=suggestion.unit, quote=suggestion.quote,
                page=suggestion.page, sheet=suggestion.sheet, cell=suggestion.cell,
                confidence=suggestion.confidence, status="recorded", alternatives=alternatives,
            )
            outcome.facts.append(fact)
            same_field = [row for row in current if row.payload.get("field") == name
                          and row.payload.get("scope") == scope and row.payload.get("status") != "excluded"]
            if any(row.payload.get("extracted_by", "reviewer") == "reviewer" for row in same_field):
                fact.status = "kept_reviewer"  # a person's evidence always wins
                continue
            source = page_source(document, suggestion)
            if source is None:
                continue
            try:
                normalized = normalize_value(name, fact.value, fact.unit)
            except ValueError:
                continue
            if any(row.payload.get("normalized") == normalized and not alternatives for row in same_field):
                fact.status = "unchanged"
                continue
            rejected = [row for row in current if row.payload.get("field") == name and row.payload.get("scope") == scope
                        and row.payload.get("excluded_reason") == "misread" and row.payload.get("normalized") == normalized]
            if rejected:
                fact.status = "rejected_before"  # a person already rejected this exact reading
                continue
            for row in same_field:
                exclude(session, document, row)
            add_revision(session, document, observation_id=None, revision=1, payload={
                "field": name, "scope": scope, "source": source, "status": "confirmed",
                "original_reading": suggestion.quote, "source_available": True,
                "entered_value": fact.value, "entered_unit": fact.unit, "normalized": normalized,
                "extracted_by": "model", "quote": suggestion.quote, "confidence": suggestion.confidence,
                "alternatives": list(alternatives),
            })
            if alternatives:
                fact.status = "conflict"
    session.db.flush()

    snapshot = load_snapshot(session, operation_id)
    findings = evaluate_snapshot(snapshot)
    run = PilotRun(
        operation_id=str(operation_id), workspace_id=session.workspace_id, reviewer_id=session.reviewer_id,
        snapshot=snapshot.model_dump(mode="json"), findings=[item.model_dump(mode="json") for item in findings],
    )
    session.db.add(run)
    session.db.flush()
    response.headers["Cache-Control"] = "private, no-store"
    return AutoReview(run=RunView.model_validate(run), documents=outcomes)


class ValidationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding_key: Annotated[str, StringConstraints(min_length=1, max_length=160)]
    verdict: Literal["document_wrong", "model_misread"]
    # For "model_misread": the document the reader got wrong. Defaults to the finding's suspects.
    document_id: UUID | None = None
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""


class ValidationView(BaseModel):
    acknowledgment: AcknowledgmentView
    verdict: str
    excluded: int


VERDICT_TEXT = {
    "document_wrong": "Validated: the document is wrong.",
    "model_misread": "Validated: the AI reader misread the document; its reading is excluded.",
}


@router.post("/operations/{operation_id}/runs/{run_id}/validations", status_code=201)
def validate_finding(operation_id: UUID, run_id: UUID, data: ValidationInput, session: Session,
                     response: Response) -> ValidationView:
    """A person confirms or rejects what a failing rule says. This is the only human step."""
    get_operation(session, operation_id, lock=True, active=True)
    run = get_run(session, operation_id, run_id)
    found = next((item for item in run.findings if item["key"] == data.finding_key), None)
    if found is None:
        raise HTTPException(404, "Finding not found.")
    if found["status"] == "pass":
        raise HTTPException(409, "Only open findings need validation.")
    if session.db.scalar(acknowledgments_query(session, operation_id, run_id).where(
        PilotAcknowledgment.finding_key == data.finding_key,
    )):
        raise HTTPException(409, "This finding is already validated.")

    excluded = 0
    if data.verdict == "model_misread":
        if data.document_id:
            targets = {str(data.document_id)}
        else:
            targets = {item for item in str(found.get("details", {}).get("suspects", "")).split(",") if item}
        if not targets:
            raise HTTPException(422, "Choose the document the AI reader misread.")
        revision_ids = {item.get("field_revision_id") for item in found.get("evidence", [])
                        if item.get("extracted_by") == "model" and item.get("document_id") in targets}
        revision_ids.discard(None)
        if not revision_ids:
            raise HTTPException(409, "No reading by the AI reader backs this finding for that document. "
                                     "Mark the document as wrong instead.")
        rows = session.db.scalars(select(PilotFieldRevision).where(
            PilotFieldRevision.id.in_(revision_ids), PilotFieldRevision.workspace_id == session.workspace_id,
        )).all()
        for row in rows:
            latest = session.db.scalar(select(PilotFieldRevision).where(
                PilotFieldRevision.observation_id == row.observation_id,
                PilotFieldRevision.workspace_id == session.workspace_id,
            ).order_by(PilotFieldRevision.revision.desc()).limit(1))
            if latest is not None and latest.payload.get("status") != "excluded":
                document = session.db.get(PilotDocument, latest.document_id)
                exclude(session, document, latest, "misread")
                excluded += 1
    reason = VERDICT_TEXT[data.verdict] + (f" {data.note}" if data.note else "")
    record = PilotAcknowledgment(
        operation_id=run.operation_id, workspace_id=run.workspace_id, run_id=run.id,
        finding_key=data.finding_key, reason=reason[:1200], reviewer_id=session.reviewer_id,
    )
    session.db.add(record)
    session.db.flush()
    response.headers["Cache-Control"] = "private, no-store"
    return ValidationView(acknowledgment=AcknowledgmentView.model_validate(record), verdict=data.verdict,
                          excluded=excluded)
