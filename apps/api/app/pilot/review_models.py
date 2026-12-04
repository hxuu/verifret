from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKeyConstraint, Index, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from .models import PILOT_SCHEMA, PilotBase, new_id, utc_now


class DocumentRevision:
    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=new_id)
    observation_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    revision: Mapped[int]
    operation_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    workspace_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    document_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    payload: Mapped[dict] = mapped_column(JSON)
    reviewer_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


def revision_constraints(name: str):
    return (
        ForeignKeyConstraint(
            ["document_id", "workspace_id", "operation_id"],
            [f"{PILOT_SCHEMA}.documents.{column}" for column in ("id", "workspace_id", "operation_id")],
        ),
        UniqueConstraint("observation_id", "revision"),
        Index(f"ix_{name}_workspace_operation_document", "workspace_id", "operation_id", "document_id"),
        {"schema": PILOT_SCHEMA},
    )


class PilotFieldRevision(DocumentRevision, PilotBase):
    __tablename__ = "field_revisions"
    __table_args__ = revision_constraints(__tablename__)


class PilotEquationRevision(DocumentRevision, PilotBase):
    __tablename__ = "equation_revisions"
    __table_args__ = revision_constraints(__tablename__)


class PilotRun(PilotBase):
    __tablename__ = "runs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["operation_id", "workspace_id"],
            [f"{PILOT_SCHEMA}.operations.id", f"{PILOT_SCHEMA}.operations.workspace_id"],
        ),
        UniqueConstraint("id", "workspace_id", "operation_id"),
        Index("ix_runs_workspace_operation_created", "workspace_id", "operation_id", "created_at"),
        {"schema": PILOT_SCHEMA},
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=new_id)
    operation_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    workspace_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    snapshot: Mapped[dict] = mapped_column(JSON)
    findings: Mapped[list] = mapped_column(JSON)
    reviewer_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
