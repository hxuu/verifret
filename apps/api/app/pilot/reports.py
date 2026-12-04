"""Create, preview, approve, and download private verification reports."""

from datetime import datetime
from hashlib import sha256
from hmac import compare_digest
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import DateTime, ForeignKeyConstraint, LargeBinary, String, UniqueConstraint, Uuid, select
from sqlalchemy.orm import Mapped, mapped_column

from .acknowledgments import list_acknowledgments
from .models import PILOT_SCHEMA, PilotBase, new_id, utc_now
from .report_pdf import render_report
from .review_routes import RunView, get_run
from .review_types import as_utc
from .router import Session, get_operation

REPORTS_PATH = "/operations/{operation_id}/runs/{run_id}/reports"
PDF_PATH = REPORTS_PATH + "/{report_id}"
NO_STORE = "private, no-store"
router = APIRouter(prefix="/pilot", tags=["verification reports"])


class PilotReport(PilotBase):
    __tablename__ = "reports"
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "workspace_id", "operation_id"],
            [f"{PILOT_SCHEMA}.runs.{column}" for column in ("id", "workspace_id", "operation_id")],
        ),
        UniqueConstraint("id", "workspace_id", "operation_id", "sha256"),
        UniqueConstraint("run_id", "acknowledgments_digest"),
        {"schema": PILOT_SCHEMA},
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    workspace_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    operation_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    acknowledgments_digest: Mapped[str] = mapped_column(String(64))
    sha256: Mapped[str] = mapped_column(String(64))
    pdf: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class PilotReportApproval(PilotBase):
    __tablename__ = "report_approvals"
    __table_args__ = (
        ForeignKeyConstraint(
            ["report_id", "workspace_id", "operation_id", "sha256"],
            [f"{PILOT_SCHEMA}.reports.{column}" for column in ("id", "workspace_id", "operation_id", "sha256")],
        ),
        {"schema": PILOT_SCHEMA},
    )

    report_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    operation_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    sha256: Mapped[str] = mapped_column(String(64))
    reviewer_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ApproveReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class ApprovalView(BaseModel):
    reviewer_id: str
    approved_at: datetime


class ReportView(BaseModel):
    id: str
    run_id: str
    sha256: str
    created_at: datetime
    approval: ApprovalView | None


def _report_view(report: PilotReport, approval: PilotReportApproval | None) -> ReportView:
    return ReportView(
        id=report.id, run_id=report.run_id, sha256=report.sha256, created_at=as_utc(report.created_at),
        approval=ApprovalView(reviewer_id=approval.reviewer_id, approved_at=as_utc(approval.approved_at))
        if approval else None,
    )


def _reports(session: Session, operation_id: UUID, run_id: UUID):
    return select(PilotReport, PilotReportApproval).outerjoin(PilotReportApproval).where(
        PilotReport.workspace_id == session.workspace_id,
        PilotReport.operation_id == str(operation_id),
        PilotReport.run_id == str(run_id),
    )


def _report(session: Session, operation_id: UUID, run_id: UUID, report_id: UUID):
    row = session.db.execute(_reports(session, operation_id, run_id).where(
        PilotReport.id == str(report_id),
    )).one_or_none()
    if row is None:
        raise HTTPException(404, "Verification report not found.")
    return row


@router.post(REPORTS_PATH, status_code=201)
def create_report(operation_id: UUID, run_id: UUID, response: Response, session: Session) -> ReportView:
    operation = get_operation(session, operation_id, lock=True, active=True)
    run = RunView.model_validate(get_run(session, operation_id, run_id))
    acknowledgments = list_acknowledgments(session, operation_id, run_id)
    digest = sha256(",".join(item.id for item in acknowledgments).encode("ascii")).hexdigest()
    saved = session.db.execute(_reports(session, operation_id, run_id).where(
        PilotReport.acknowledgments_digest == digest,
    )).one_or_none()
    response.headers["Cache-Control"] = NO_STORE
    if saved is not None:
        return _report_view(*saved)
    pdf = render_report(run, operation.title, operation.company, acknowledgments)
    report = PilotReport(
        run_id=run.id, operation_id=operation.id, workspace_id=session.workspace_id,
        acknowledgments_digest=digest, sha256=sha256(pdf).hexdigest(), pdf=pdf,
    )
    session.db.add(report)
    session.db.flush()
    return _report_view(report, None)


@router.get(REPORTS_PATH)
def saved_reports(operation_id: UUID, run_id: UUID, response: Response, session: Session) -> list[ReportView]:
    get_run(session, operation_id, run_id)
    response.headers["Cache-Control"] = NO_STORE
    return [
        _report_view(report, approval)
        for report, approval in session.db.execute(
            _reports(session, operation_id, run_id).order_by(PilotReport.created_at.desc(), PilotReport.id),
        )
    ]


def _pdf_response(report: PilotReport, disposition: str) -> Response:
    return Response(report.pdf, media_type="application/pdf", headers={
        "Cache-Control": NO_STORE,
        "Content-Disposition": f'{disposition}; filename="verifret-verification-report.pdf"',
        "ETag": f'"{report.sha256}"',
        "X-Content-Type-Options": "nosniff",
    })


@router.get(PDF_PATH + "/preview")
def preview_report(operation_id: UUID, run_id: UUID, report_id: UUID, session: Session) -> Response:
    report, _ = _report(session, operation_id, run_id, report_id)
    return _pdf_response(report, "inline")


@router.post(PDF_PATH + "/approve")
def approve_report(
    operation_id: UUID, run_id: UUID, report_id: UUID, data: ApproveReport, response: Response, session: Session,
) -> ReportView:
    get_operation(session, operation_id, lock=True, active=True)
    report, approval = _report(session, operation_id, run_id, report_id)
    if session.assurance != "aal2":
        raise HTTPException(403, "Verify your second factor before approving a report.")
    if not compare_digest(report.sha256, data.sha256):
        raise HTTPException(409, "The approval does not match the reviewed PDF.")
    if approval is None:
        approval = PilotReportApproval(
            report_id=report.id, operation_id=report.operation_id, workspace_id=report.workspace_id,
            sha256=report.sha256, reviewer_id=session.reviewer_id,
        )
        session.db.add(approval)
        session.db.flush()
    response.headers["Cache-Control"] = NO_STORE
    return _report_view(report, approval)


@router.get(PDF_PATH + "/download")
def download_report(operation_id: UUID, run_id: UUID, report_id: UUID, session: Session) -> Response:
    report, approval = _report(session, operation_id, run_id, report_id)
    if approval is None:
        raise HTTPException(409, "Approve this report before downloading it.")
    return _pdf_response(report, "attachment")
