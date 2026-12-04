from datetime import datetime
from hashlib import sha256
from typing import Annotated, Literal
from urllib.parse import quote, unquote
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError
from sqlalchemy import func, select
from starlette.requests import ClientDisconnect

from ..config import settings
from ..guard import require
from . import provider
from .auth import PilotSession, get_pilot_session
from .llm import SuggestionResult, suggest_fields, test_provider
from .models import PilotDocument, PilotOperation, new_id, utc_now
from .provider import ProviderInput
from .redactions import workspace_terms
from .processor import inspect_document, preview_page
from .storage import MAX_UPLOAD, read_original, store_original

FILE_HEADERS = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}

router = APIRouter(prefix="/pilot", tags=["verification pilot"])
Session = Annotated[PilotSession, Depends(get_pilot_session, scope="function")]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class OperationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Label
    company: Label


class OperationView(OperationInput):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    archived_at: datetime | None = None


class OperationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Label | None = None
    company: Label | None = None


def get_operation(
    session: PilotSession, operation_id: str | UUID, *, lock: bool = False, active: bool = False,
) -> PilotOperation:
    query = select(PilotOperation).where(
        PilotOperation.id == str(operation_id), PilotOperation.workspace_id == session.workspace_id
    )
    operation = session.db.scalar(query.with_for_update() if lock else query)
    if not operation:
        raise HTTPException(404, "Operation not found")
    if active and operation.archived_at is not None:
        raise HTTPException(409, "This shipment file is archived. Restore it before changing it.")
    return operation


def get_document(session: PilotSession, operation_id: str | UUID, document_id: str | UUID) -> PilotDocument:
    document = session.db.scalar(select(PilotDocument).where(
        PilotDocument.id == str(document_id),
        PilotDocument.operation_id == str(operation_id),
        PilotDocument.workspace_id == session.workspace_id,
    ))
    if not document:
        raise HTTPException(404, "Document version not found")
    return document


@router.get("/operations", response_model=list[OperationView])
def operations(session: Session):
    return session.db.scalars(
        select(PilotOperation)
        .where(PilotOperation.workspace_id == session.workspace_id)
        .order_by(PilotOperation.created_at.desc(), PilotOperation.id)
    ).all()


@router.post("/operations", status_code=201, response_model=OperationView)
def create_operation(data: OperationInput, session: Session):
    operation = PilotOperation(workspace_id=session.workspace_id, **data.model_dump())
    session.db.add(operation)
    session.db.flush()
    return operation


@router.get("/operations/{operation_id}", response_model=OperationView)
def operation_detail(operation_id: UUID, session: Session):
    return get_operation(session, operation_id)


@router.put("/operations/{operation_id}", response_model=OperationView)
def update_operation(operation_id: UUID, data: OperationUpdate, session: Session):
    operation = get_operation(session, operation_id, lock=True, active=True)
    changes = data.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(422, "Change the name or the company.")
    for key, value in changes.items():
        setattr(operation, key, value)
    session.db.flush()
    return operation


@router.post("/operations/{operation_id}/archive", response_model=OperationView)
def archive_operation(operation_id: UUID, session: Session):
    operation = get_operation(session, operation_id, lock=True)
    if operation.archived_at is None:
        operation.archived_at = utc_now()
        session.db.flush()
    return operation


@router.post("/operations/{operation_id}/restore", response_model=OperationView)
def restore_operation(operation_id: UUID, session: Session):
    operation = get_operation(session, operation_id, lock=True)
    if operation.archived_at is not None:
        operation.archived_at = None
        session.db.flush()
    return operation


class DocumentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240, pattern=r"^[^/\\\x00-\x1f\x7f]+$")]
    origin: Literal["exporter", "importer"]
    document_type: Literal["domiciliation", "bill_of_lading", "commercial_invoice", "packing_list", "other"]
    status: Literal["draft", "final"] | None = None
    replaces: UUID | None = None


class DocumentView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    operation_id: str
    series_id: str
    version: int
    origin: str
    document_type: str
    status: str | None
    filename: str
    format: str
    digest: str
    preview: dict
    created_at: datetime
    archived_at: datetime | None = None


@router.get("/operations/{operation_id}/documents", response_model=list[DocumentView])
def list_documents(operation_id: UUID, session: Session):
    get_operation(session, operation_id)
    return session.db.scalars(select(PilotDocument).where(
        PilotDocument.operation_id == str(operation_id),
        PilotDocument.workspace_id == session.workspace_id,
    ).order_by(PilotDocument.created_at.desc(), PilotDocument.id)).all()


async def upload_bytes(request: Request) -> bytes:
    data = bytearray()
    try:
        async for chunk in request.stream():
            if len(data) + len(chunk) > MAX_UPLOAD:
                raise HTTPException(413, "The upload exceeds the 10 MiB limit.")
            data.extend(chunk)
    except ClientDisconnect:
        # A proxy or client that gives up mid-body must not surface as a 500.
        raise HTTPException(413, "The upload exceeds the 10 MiB limit.") from None
    return bytes(data)


@router.post("/operations/{operation_id}/documents", status_code=201, response_model=DocumentView)
async def upload_document(operation_id: UUID, request: Request, session: Session):
    require(f"upload:{session.reviewer_id}", settings.uploads_per_minute)
    await run_in_threadpool(lambda: get_operation(session, operation_id, active=True))
    metadata = request.headers.get("X-Document-Metadata", "")
    if len(metadata) > 8192:
        raise HTTPException(422, "Document details are invalid.")
    try:
        info = DocumentInput.model_validate_json(unquote(metadata, errors="strict"))
    except (ValidationError, UnicodeError):
        raise HTTPException(422, "Supply a filename, document origin, type, and applicable status.") from None
    if info.document_type == "bill_of_lading" and info.status is None:
        raise HTTPException(422, "Choose draft or final for a bill of lading.")
    data = await upload_bytes(request)
    preview = await run_in_threadpool(inspect_document, data)

    def save() -> PilotDocument:
        get_operation(session, operation_id, lock=True, active=True)
        series_id = new_id()
        version = 1
        if info.replaces:
            prior = get_document(session, operation_id, info.replaces)
            if prior.archived_at is not None:
                raise HTTPException(409, "Restore the archived document before replacing it.")
            if (prior.origin, prior.document_type) != (info.origin, info.document_type):
                raise HTTPException(409, "A replacement must keep the document origin and type.")
            latest = session.db.scalar(select(func.max(PilotDocument.version)).where(
                PilotDocument.series_id == prior.series_id,
                PilotDocument.workspace_id == session.workspace_id,
            ))
            if latest != prior.version:
                raise HTTPException(409, "Replace the current document version.")
            series_id, version = prior.series_id, prior.version + 1
        document = PilotDocument(
            id=new_id(), workspace_id=session.workspace_id, operation_id=str(operation_id),
            origin=info.origin, document_type=info.document_type, status=info.status, filename=info.filename,
            format=preview["format"], digest=sha256(data).hexdigest(),
            series_id=series_id, version=version, preview=preview,
        )
        session.db.add(document)
        session.db.flush()
        store_original(session, document, data)
        return document

    return await run_in_threadpool(save)


def set_series_archived(session: PilotSession, operation_id: UUID, document_id: UUID, archived: bool) -> list[PilotDocument]:
    get_operation(session, operation_id, lock=True, active=True)
    document = get_document(session, operation_id, document_id)
    versions = session.db.scalars(select(PilotDocument).where(
        PilotDocument.series_id == document.series_id,
        PilotDocument.operation_id == str(operation_id),
        PilotDocument.workspace_id == session.workspace_id,
    ).order_by(PilotDocument.version.desc())).all()
    stamp = utc_now() if archived else None
    for version in versions:
        version.archived_at = stamp
    session.db.flush()
    return list(versions)


@router.post("/operations/{operation_id}/documents/{document_id}/archive", response_model=list[DocumentView])
def archive_document(operation_id: UUID, document_id: UUID, session: Session):
    """Withdraw every version of a document. Past runs and reports keep their snapshot."""
    return set_series_archived(session, operation_id, document_id, True)


@router.post("/operations/{operation_id}/documents/{document_id}/restore", response_model=list[DocumentView])
def restore_document(operation_id: UUID, document_id: UUID, session: Session):
    return set_series_archived(session, operation_id, document_id, False)


@router.post(
    "/operations/{operation_id}/documents/{document_id}/suggestions",
    response_model=SuggestionResult,
)
def document_suggestions(operation_id: UUID, document_id: UUID, session: Session):
    """Propose grounded fields for review. Never creates an observation."""
    document = get_document(session, operation_id, document_id)
    require(f"llm:{session.reviewer_id}", settings.llm_calls_per_minute)
    original = read_original(session, document) if document.format == "pdf" else None
    return suggest_fields(
        document.preview, original, provider.resolve(session.workspace_id),
        redactions=workspace_terms(session),
    )


@router.get("/provider")
def provider_settings(session: Session):
    """Redacted view of the workspace's extraction credentials."""
    return provider.view(session.workspace_id)


@router.put("/provider")
def update_provider_settings(data: ProviderInput, session: Session):
    """Save a workspace reader, encrypted outside the database."""
    return provider.save(session.workspace_id, data)


@router.delete("/provider")
def reset_provider_settings(session: Session):
    return provider.clear(session.workspace_id)


@router.post("/provider/test", response_model=SuggestionResult)
def test_provider_settings(session: Session, data: ProviderInput | None = None):
    """Spend one small call to verify a saved or unsaved reader."""
    require(f"llm:{session.reviewer_id}", settings.llm_calls_per_minute)
    chosen = provider.candidate_for_test(session.workspace_id, data)
    return test_provider(chosen)


@router.get("/operations/{operation_id}/documents/{document_id}/preview")
def document_preview(operation_id: UUID, document_id: UUID, session: Session, page: int = 1):
    document = get_document(session, operation_id, document_id)
    page_count = len(document.preview["pdf"]["pages"]) if document.format == "pdf" else 1
    if document.format == "xlsx" or not 1 <= page <= page_count:
        raise HTTPException(404, "Document preview page not found")
    return Response(preview_page(read_original(session, document), page), media_type="image/png", headers=FILE_HEADERS)


@router.get("/operations/{operation_id}/documents/{document_id}/original")
def document_original(operation_id: UUID, document_id: UUID, session: Session):
    document = get_document(session, operation_id, document_id)
    headers = {**FILE_HEADERS, "Content-Disposition": f"attachment; filename*=UTF-8''{quote(document.filename, safe='')}"}
    return Response(read_original(session, document), media_type="application/octet-stream", headers=headers)
