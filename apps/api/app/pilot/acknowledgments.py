"""Record reasons for continuing review alongside immutable run findings."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator
from sqlalchemy import DateTime, ForeignKeyConstraint, String, UniqueConstraint, Uuid, select
from sqlalchemy.orm import Mapped, mapped_column

from .models import PILOT_SCHEMA, PilotBase, new_id, utc_now
from .review_routes import get_run
from .review_types import as_utc
from .router import Session, get_operation

router = APIRouter(prefix="/pilot", tags=["verification acknowledgments"])


class PilotAcknowledgment(PilotBase):
    __tablename__ = "acknowledgments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "workspace_id", "operation_id"],
            [f"{PILOT_SCHEMA}.runs.{column}" for column in ("id", "workspace_id", "operation_id")],
        ),
        UniqueConstraint("run_id", "finding_key"),
        {"schema": PILOT_SCHEMA},
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    operation_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    workspace_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    finding_key: Mapped[str] = mapped_column(String(160))
    reason: Mapped[str] = mapped_column(String(1200))
    reviewer_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AcknowledgmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    finding_key: Annotated[str, StringConstraints(min_length=1, max_length=160)]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1200)]


class AcknowledgmentView(AcknowledgmentInput):
    model_config = ConfigDict(from_attributes=True)

    id: str
    run_id: str
    reviewer_id: str
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def canonical_timestamp(cls, value: datetime) -> datetime:
        return as_utc(value)


def acknowledgments_query(session: Session, operation_id: UUID | str, run_id: UUID | str):
    return select(PilotAcknowledgment).where(
        PilotAcknowledgment.workspace_id == session.workspace_id,
        PilotAcknowledgment.operation_id == str(operation_id),
        PilotAcknowledgment.run_id == str(run_id),
    )


def list_acknowledgments(session: Session, operation_id: UUID | str, run_id: UUID | str) -> tuple[AcknowledgmentView, ...]:
    get_run(session, operation_id, run_id)
    rows = session.db.scalars(acknowledgments_query(session, operation_id, run_id).order_by(
        PilotAcknowledgment.created_at, PilotAcknowledgment.id,
    ))
    return tuple(AcknowledgmentView.model_validate(row) for row in rows)


@router.get("/operations/{operation_id}/runs/{run_id}/acknowledgments")
def run_acknowledgments(operation_id: UUID, run_id: UUID, response: Response,
                        session: Session) -> tuple[AcknowledgmentView, ...]:
    response.headers["Cache-Control"] = "private, no-store"
    return list_acknowledgments(session, operation_id, run_id)


@router.post("/operations/{operation_id}/runs/{run_id}/acknowledgments", status_code=201)
def acknowledge_finding(operation_id: UUID, run_id: UUID, data: AcknowledgmentInput, response: Response,
                        session: Session) -> AcknowledgmentView:
    get_operation(session, operation_id, lock=True, active=True)
    run = get_run(session, operation_id, run_id)
    finding = next((item for item in run.findings if item["key"] == data.finding_key), None)
    if finding is None:
        raise HTTPException(404, "Finding not found.")
    if finding["status"] == "pass":
        raise HTTPException(409, "Only open findings can be acknowledged.")
    response.headers["Cache-Control"] = "private, no-store"
    previous = session.db.scalar(acknowledgments_query(session, operation_id, run_id).where(
        PilotAcknowledgment.finding_key == data.finding_key,
    ))
    if previous:
        if previous.reason != data.reason:
            raise HTTPException(409, "This finding already has a recorded acknowledgment.")
        response.status_code = 200
        return AcknowledgmentView.model_validate(previous)
    record = PilotAcknowledgment(
        operation_id=run.operation_id, workspace_id=run.workspace_id, run_id=run.id,
        finding_key=data.finding_key, reason=data.reason, reviewer_id=session.reviewer_id,
    )
    session.db.add(record)
    session.db.flush()
    return AcknowledgmentView.model_validate(record)
