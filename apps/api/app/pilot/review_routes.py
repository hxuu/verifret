"""Workspace-scoped observation revisions and immutable verification runs."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import func, select

from .equations import MAX_EQUATIONS_PER_OPERATION
from .models import PilotDocument, new_id
from .review import evaluate_snapshot
from .review_models import PilotEquationRevision, PilotFieldRevision, PilotRun
from .review_types import (
    MARK_FIELDS, DocumentVersion, EquationInput, EquationRevision, FieldInput, FieldRevision, Finding,
    Snapshot, as_utc, normalize_value,
)
from .router import Session, get_document, get_operation
from .sources import read_source

router = APIRouter(prefix="/pilot", tags=["verification review"])


class RunSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    operation_id: str
    reviewer_id: str
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def canonical_timestamp(cls, value: datetime) -> datetime:
        return as_utc(value)


class RunView(RunSummary):
    snapshot: Snapshot
    findings: tuple[Finding, ...]


def get_run(session: Session, operation_id: UUID | str, run_id: UUID | str) -> PilotRun:
    run = session.db.scalar(select(PilotRun).where(
        PilotRun.id == str(run_id), PilotRun.operation_id == str(operation_id),
        PilotRun.workspace_id == session.workspace_id,
    ))
    if run is None:
        raise HTTPException(404, "Verification run not found.")
    return run


def revision_query(model, session: Session, operation_id: UUID):
    return select(model).where(
        model.operation_id == str(operation_id), model.workspace_id == session.workspace_id,
    )


def revision_data(row) -> dict:
    return {
        **row.payload, "id": row.id, "observation_id": row.observation_id, "revision": row.revision,
        "document_id": row.document_id, "reviewer_id": row.reviewer_id, "created_at": as_utc(row.created_at),
    }


def latest_revisions(model, session: Session, operation_id: UUID, document_ids: list[str]):
    if not document_ids:
        return []
    ranks = revision_query(model, session, operation_id).where(
        model.document_id.in_(document_ids),
    ).with_only_columns(
        model.id,
        func.row_number().over(partition_by=model.observation_id, order_by=model.revision.desc()).label("position"),
    ).subquery()
    return list(session.db.scalars(select(model).join(
        ranks, model.id == ranks.c.id,
    ).where(ranks.c.position == 1).order_by(model.observation_id)))



def get_current_document(session: Session, operation_id: UUID, document_id: UUID | str) -> PilotDocument:
    document = get_document(session, operation_id, document_id)
    if document.archived_at is not None:
        raise HTTPException(409, "This document is archived. Restore it before adding evidence.")
    newer = session.db.scalar(select(PilotDocument.id).where(
        PilotDocument.workspace_id == session.workspace_id,
        PilotDocument.operation_id == str(operation_id),
        PilotDocument.series_id == document.series_id, PilotDocument.version > document.version,
    ).limit(1))
    if newer:
        raise HTTPException(409, "Review the current document version.")
    return document


def field_history(session: Session, operation_id: UUID, observation_id: UUID):
    rows = session.db.scalars(revision_query(PilotFieldRevision, session, operation_id).where(
        PilotFieldRevision.observation_id == str(observation_id),
    ).order_by(PilotFieldRevision.revision.desc())).all()
    if not rows:
        raise HTTPException(404, "Field observation not found.")
    return rows


def add_field_revision(
    session: Session, document: PilotDocument, data: FieldInput, prior: PilotFieldRevision | None = None,
):
    if data.field in MARK_FIELDS and data.source.format == "xlsx":
        raise HTTPException(422, "Select a visual PDF or image region for a mark observation.")
    if prior is None:
        if data.status == "excluded":
            raise HTTPException(422, "Only an existing observation can be excluded.")
        original, available = read_source(session, document, data.source)
        if original is None and available and data.status == "confirmed" and data.field not in MARK_FIELDS:
            original = data.value
    else:
        if (data.field, data.scope, data.source.model_dump(mode="json")) != (
            prior.payload["field"], prior.payload["scope"], prior.payload["source"],
        ):
            raise HTTPException(422, "A correction must keep the field, scope, and source location.")
        original = prior.payload["original_reading"]
        available = prior.payload["source_available"]

    status = data.status if available or data.status == "excluded" else "unavailable"
    normalized = None
    if status == "confirmed":
        try:
            normalized = normalize_value(data.field, data.value, data.unit)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    row = PilotFieldRevision(
        operation_id=document.operation_id, workspace_id=session.workspace_id, document_id=document.id,
        observation_id=prior.observation_id if prior else new_id(), revision=prior.revision + 1 if prior else 1,
        reviewer_id=session.reviewer_id,
        payload={
            "field": data.field, "scope": data.scope, "source": data.source.model_dump(mode="json"),
            "status": status, "original_reading": original, "source_available": available,
            "entered_value": data.value, "entered_unit": data.unit, "normalized": normalized,
        },
    )
    session.db.add(row)
    session.db.flush()
    return field_view(row)


def field_view(row: PilotFieldRevision) -> FieldRevision:
    data = revision_data(row)
    del data["source_available"]
    return FieldRevision.model_validate(data)


@router.post("/operations/{operation_id}/documents/{document_id}/fields", status_code=201)
def capture_field(operation_id: UUID, document_id: UUID, data: FieldInput, session: Session) -> FieldRevision:
    get_operation(session, operation_id, lock=True, active=True)
    document = get_current_document(session, operation_id, document_id)
    return add_field_revision(session, document, data)


@router.get("/operations/{operation_id}/documents/{document_id}/fields")
def list_document_fields(
    operation_id: UUID, document_id: UUID, session: Session, response: Response,
) -> tuple[FieldRevision, ...]:
    response.headers["Cache-Control"] = "private, no-store"
    document = get_document(session, operation_id, document_id)
    return tuple(field_view(row) for row in latest_revisions(PilotFieldRevision, session, operation_id, [document.id]))


@router.put("/operations/{operation_id}/fields/{observation_id}")
def correct_field(operation_id: UUID, observation_id: UUID, data: FieldInput, session: Session) -> FieldRevision:
    get_operation(session, operation_id, lock=True, active=True)
    prior = field_history(session, operation_id, observation_id)[0]
    document = get_current_document(session, operation_id, prior.document_id)
    return add_field_revision(session, document, data, prior)


@router.get("/operations/{operation_id}/fields/{observation_id}/history")
def list_field_history(
    operation_id: UUID, observation_id: UUID, session: Session, response: Response,
) -> tuple[FieldRevision, ...]:
    response.headers["Cache-Control"] = "private, no-store"
    return tuple(field_view(row) for row in field_history(session, operation_id, observation_id))


def add_equation_revision(
    session: Session, document: PilotDocument, data: EquationInput, prior: PilotEquationRevision | None = None,
) -> EquationRevision:
    if prior is None:
        if data.status == "excluded":
            raise HTTPException(422, "Only an existing equation can be excluded.")
        count = session.db.scalar(select(func.count(func.distinct(PilotEquationRevision.observation_id))).where(
            PilotEquationRevision.workspace_id == session.workspace_id,
            PilotEquationRevision.operation_id == document.operation_id,
            PilotEquationRevision.document_id.in_([
                item.id for item in current_documents(session, document.operation_id)
            ]),
        ))
        if count >= MAX_EQUATIONS_PER_OPERATION:
            raise HTTPException(422, "The operation reached its equation limit.")
        original, available = read_source(session, document, data.source)
        if original is None and available:
            original = data.expression
    else:
        if (data.key, data.source.model_dump(mode="json")) != (prior.payload["key"], prior.payload["source"]):
            raise HTTPException(422, "A correction must keep the equation key and source location.")
        original = prior.payload["original_reading"]
        available = prior.payload["source_available"]

    payload = data.model_dump(mode="json")
    payload["original_reading"] = original
    payload["source_available"] = available
    if not available and data.status != "excluded":
        payload["status"] = "unavailable"
    row = PilotEquationRevision(
        operation_id=document.operation_id, workspace_id=session.workspace_id, document_id=document.id,
        observation_id=prior.observation_id if prior else new_id(), revision=prior.revision + 1 if prior else 1,
        reviewer_id=session.reviewer_id, payload=payload,
    )
    session.db.add(row)
    session.db.flush()
    return equation_view(row)


def equation_view(row: PilotEquationRevision) -> EquationRevision:
    data = revision_data(row)
    del data["source_available"]
    return EquationRevision.model_validate(data)


@router.post("/operations/{operation_id}/documents/{document_id}/equations", status_code=201)
def capture_equation(operation_id: UUID, document_id: UUID, data: EquationInput, session: Session) -> EquationRevision:
    get_operation(session, operation_id, lock=True, active=True)
    document = get_current_document(session, operation_id, document_id)
    return add_equation_revision(session, document, data)


@router.get("/operations/{operation_id}/documents/{document_id}/equations")
def list_document_equations(
    operation_id: UUID, document_id: UUID, session: Session, response: Response,
) -> tuple[EquationRevision, ...]:
    response.headers["Cache-Control"] = "private, no-store"
    document = get_document(session, operation_id, document_id)
    return tuple(equation_view(row) for row in latest_revisions(PilotEquationRevision, session, operation_id, [document.id]))


@router.put("/operations/{operation_id}/equations/{observation_id}")
def correct_equation(
    operation_id: UUID, observation_id: UUID, data: EquationInput, session: Session,
) -> EquationRevision:
    get_operation(session, operation_id, lock=True, active=True)
    prior = session.db.scalar(revision_query(PilotEquationRevision, session, operation_id).where(
        PilotEquationRevision.observation_id == str(observation_id),
    ).order_by(PilotEquationRevision.revision.desc()).limit(1))
    if prior is None:
        raise HTTPException(404, "Equation observation not found.")
    document = get_current_document(session, operation_id, prior.document_id)
    return add_equation_revision(session, document, data, prior)


def current_documents(session: Session, operation_id: UUID | str) -> list[PilotDocument]:
    all_documents = session.db.scalars(select(PilotDocument).where(
        PilotDocument.workspace_id == session.workspace_id, PilotDocument.operation_id == str(operation_id),
        PilotDocument.archived_at.is_(None),
    ).order_by(PilotDocument.series_id, PilotDocument.version.desc()))
    current = {}
    for document in all_documents:
        current.setdefault(document.series_id, document)
    return list(current.values())


def load_snapshot(session: Session, operation_id: UUID) -> Snapshot:
    documents = tuple(DocumentVersion.model_validate(document) for document in current_documents(session, operation_id))
    ids = [document.id for document in documents]
    fields = tuple(field_view(row) for row in latest_revisions(PilotFieldRevision, session, operation_id, ids))
    equations = tuple(equation_view(row) for row in latest_revisions(PilotEquationRevision, session, operation_id, ids))
    return Snapshot(documents=documents, fields=fields, equations=equations)


@router.get("/operations/{operation_id}/inputs")
def read_current_inputs(operation_id: UUID, session: Session, response: Response) -> Snapshot:
    get_operation(session, operation_id, lock=True)
    response.headers["Cache-Control"] = "private, no-store"
    return load_snapshot(session, operation_id)


@router.post("/operations/{operation_id}/runs", status_code=201)
def create_run(operation_id: UUID, session: Session, response: Response) -> RunView:
    get_operation(session, operation_id, lock=True, active=True)
    snapshot = load_snapshot(session, operation_id)
    findings = evaluate_snapshot(snapshot)
    run = PilotRun(
        operation_id=str(operation_id), workspace_id=session.workspace_id, reviewer_id=session.reviewer_id,
        snapshot=snapshot.model_dump(mode="json"), findings=[item.model_dump(mode="json") for item in findings],
    )
    session.db.add(run)
    session.db.flush()
    response.headers["Cache-Control"] = "private, no-store"
    return RunView.model_validate(run)


@router.get("/operations/{operation_id}/runs")
def list_runs(operation_id: UUID, session: Session, response: Response) -> list[RunSummary]:
    get_operation(session, operation_id)
    response.headers["Cache-Control"] = "private, no-store"
    runs = session.db.scalars(select(PilotRun).where(
        PilotRun.operation_id == str(operation_id), PilotRun.workspace_id == session.workspace_id,
    ).order_by(PilotRun.created_at.desc(), PilotRun.id.desc()))
    return [RunSummary.model_validate(run) for run in runs]


@router.get("/operations/{operation_id}/runs/{run_id}")
def read_run(operation_id: UUID, run_id: UUID, session: Session, response: Response) -> RunView:
    response.headers["Cache-Control"] = "private, no-store"
    return RunView.model_validate(get_run(session, operation_id, run_id))
