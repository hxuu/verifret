"""Increment 1 tables (subset of the 50-table design in SRS section 7).
Types are portable (SQLite for tests and local work, PostgreSQL 16 in production)."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def uid() -> str:
    return str(uuid.uuid4())


def now() -> datetime:
    return datetime.now(timezone.utc)


class Organization(Base):
    __tablename__ = "organizations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(20), default="importer")  # importer | transitaire | micro_importer


class Company(Base):
    __tablename__ = "companies"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    name: Mapped[str] = mapped_column(String(200))
    nif: Mapped[str] = mapped_column(String(20))
    share_capital: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)


class FinancialStatement(Base):
    __tablename__ = "financial_statements"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"))
    fiscal_year: Mapped[int] = mapped_column(Integer)
    net_equity: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    share_capital: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    status: Mapped[str] = mapped_column(String(20), default="approved")


class BankEncours(Base):
    __tablename__ = "bank_encours"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"))
    bank: Mapped[str] = mapped_column(String(120))
    as_of: Mapped[date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))


class BankProfile(Base):
    __tablename__ = "bank_profiles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    bank_name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(30))
    required_documents: Mapped[list] = mapped_column(JSON, default=list)
    template_source: Mapped[str | None] = mapped_column(String(300), nullable=True)
    template_obtained_on: Mapped[date | None] = mapped_column(Date, nullable=True)


class Operation(Base):
    __tablename__ = "operations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"))
    reference: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(30))  # resale_as_is | production_input | equipment
    direction: Mapped[str] = mapped_column(String(10), default="import")
    supplier_name: Mapped[str] = mapped_column(String(200))
    declared_banks: Mapped[list] = mapped_column(JSON, default=list)
    bank_profile_id: Mapped[str | None] = mapped_column(ForeignKey("bank_profiles.id"), nullable=True)
    state: Mapped[str] = mapped_column(String(30), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    documents: Mapped[list[Document]] = relationship(back_populates="operation", cascade="all, delete-orphan")
    __table_args__ = (UniqueConstraint("org_id", "reference"),)


class Domiciliation(Base):
    __tablename__ = "domiciliations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    operation_id: Mapped[str] = mapped_column(ForeignKey("operations.id"), unique=True)
    bank: Mapped[str] = mapped_column(String(120))
    reference: Mapped[str] = mapped_column(String(60))
    domiciled_on: Mapped[date] = mapped_column(Date)


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    operation_id: Mapped[str] = mapped_column(ForeignKey("operations.id"))
    doc_type: Mapped[str] = mapped_column(String(40))  # proforma | rc | nif | balance_sheet | encours_statement | bl | awb | cmr | invoice | packing_list
    filename: Mapped[str] = mapped_column(String(300))
    sha256: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column(Integer)
    storage_path: Mapped[str] = mapped_column(String(500))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    operation: Mapped[Operation] = relationship(back_populates="documents")
    fields: Mapped[list[ExtractedField]] = relationship(back_populates="document", cascade="all, delete-orphan")


class ExtractedField(Base):
    """One value read from a document, with where it was read and its status (SRS 4.3)."""
    __tablename__ = "extracted_fields"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"))
    name: Mapped[str] = mapped_column(String(80))
    value: Mapped[str] = mapped_column(Text)
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="unverified")  # unverified | verified | confirmed | conflict
    document: Mapped[Document] = relationship(back_populates="fields")
    __table_args__ = (UniqueConstraint("document_id", "name"),)


class CheckRun(Base):
    __tablename__ = "check_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    operation_id: Mapped[str] = mapped_column(ForeignKey("operations.id"))
    stage: Mapped[str] = mapped_column(String(10))
    pack: Mapped[str] = mapped_column(String(30))
    pack_version: Mapped[str] = mapped_column(String(20))
    input_hash: Mapped[str] = mapped_column(String(64))
    as_of: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    findings: Mapped[list[Finding]] = relationship(back_populates="run", cascade="all, delete-orphan", order_by="Finding.position")


class Finding(Base):
    __tablename__ = "findings"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    check_run_id: Mapped[str] = mapped_column(ForeignKey("check_runs.id"))
    position: Mapped[int] = mapped_column(Integer)
    rule: Mapped[str] = mapped_column(String(20))
    outcome: Mapped[str] = mapped_column(String(15))
    severity: Mapped[str] = mapped_column(String(15))
    message: Mapped[str] = mapped_column(Text)
    evidence: Mapped[list] = mapped_column(JSON, default=list)
    run: Mapped[CheckRun] = relationship(back_populates="findings")


class SupplierDirective(Base):
    """DO NOT SHIP YET / CLEARED TO SHIP. Cannot be sent without an approval (DR-012)."""
    __tablename__ = "supplier_directives"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    operation_id: Mapped[str] = mapped_column(ForeignKey("operations.id"))
    check_run_id: Mapped[str] = mapped_column(ForeignKey("check_runs.id"))
    kind: Mapped[str] = mapped_column(String(20))  # do_not_ship_yet | cleared_to_ship
    subject: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(15), default="draft")  # draft | approved | sent
    approved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    """Append-only, hash-chained (each row hashes the previous one)."""
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    actor: Mapped[str] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(String(60))
    entity: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(36))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


class MicroImporter(Base):
    __tablename__ = "micro_importers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), unique=True)  # DR-017: one person per org
    full_name: Mapped[str] = mapped_column(String(200))
    activity_code: Mapped[str] = mapped_column(String(10))
    card_valid_until: Mapped[date] = mapped_column(Date)
    authorisation_valid_until: Mapped[date] = mapped_column(Date)
    cnas: Mapped[bool] = mapped_column(Boolean, default=False)
    bea_account: Mapped[bool] = mapped_column(Boolean, default=False)
