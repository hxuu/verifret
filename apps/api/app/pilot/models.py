from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import JSON, DateTime, ForeignKeyConstraint, String, UniqueConstraint, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

PILOT_SCHEMA = "verification"


class PilotBase(DeclarativeBase):
    pass


def new_id() -> str:
    return str(uuid4())


def utc_now() -> datetime:
    return datetime.now(UTC)


class PilotWorkspace(PilotBase):
    __tablename__ = "workspaces"
    __table_args__ = {"schema": PILOT_SCHEMA}

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=new_id)
    reviewer_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), unique=True)


class PilotOperation(PilotBase):
    __tablename__ = "operations"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id"),
        {"schema": PILOT_SCHEMA},
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), index=True)
    title: Mapped[str] = mapped_column(String(160))
    company: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class PilotDocument(PilotBase):
    __tablename__ = "documents"
    __table_args__ = (
        ForeignKeyConstraint(["operation_id", "workspace_id"], [f"{PILOT_SCHEMA}.operations.id", f"{PILOT_SCHEMA}.operations.workspace_id"]),
        UniqueConstraint("id", "workspace_id", "operation_id"),
        UniqueConstraint("series_id", "version"),
        {"schema": PILOT_SCHEMA},
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=new_id)
    operation_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), index=True)
    workspace_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), index=True)
    series_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    version: Mapped[int]
    origin: Mapped[str] = mapped_column(String(8))
    document_type: Mapped[str] = mapped_column(String(24))
    status: Mapped[str | None] = mapped_column(String(5))
    filename: Mapped[str] = mapped_column(String(240))
    format: Mapped[str] = mapped_column(String(4))
    digest: Mapped[str] = mapped_column(String(64))
    preview: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class PilotProfile(PilotBase):
    __tablename__ = "profiles"
    __table_args__ = {"schema": PILOT_SCHEMA}

    user_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), default="")
    full_name: Mapped[str] = mapped_column(String(120), default="")
    company: Mapped[str] = mapped_column(String(160), default="")
    role: Mapped[str] = mapped_column(String(8), default="reviewer")
    status: Mapped[str] = mapped_column(String(9), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class PilotRedactionTerm(PilotBase):
    __tablename__ = "redaction_terms"
    __table_args__ = {"schema": PILOT_SCHEMA}

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=new_id)
    workspace_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), index=True)
    term: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
