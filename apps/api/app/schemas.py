from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Category = Literal["resale_as_is", "production_input", "equipment"]


class Orm(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class OrganizationIn(BaseModel):
    name: str
    kind: Literal["importer", "transitaire", "micro_importer"] = "importer"


class OrganizationOut(Orm, OrganizationIn):
    id: str


class CompanyIn(BaseModel):
    org_id: str
    name: str
    nif: str = Field(pattern=r"^\d{15}(\d{5})?$", description="15 digits, or 20 for a secondary establishment")
    share_capital: Decimal | None = None


class CompanyOut(Orm, CompanyIn):
    id: str


class FinancialStatementIn(BaseModel):
    fiscal_year: int
    net_equity: Decimal
    share_capital: Decimal


class EncoursIn(BaseModel):
    bank: str
    as_of: date
    amount: Decimal = Field(ge=0)


class BankProfileIn(BaseModel):
    org_id: str
    bank_name: str
    category: Category
    required_documents: list[str]
    template_source: str | None = None
    template_obtained_on: date | None = None


class BankProfileOut(Orm, BankProfileIn):
    id: str


class OperationIn(BaseModel):
    org_id: str
    company_id: str
    reference: str
    title: str
    category: Category
    supplier_name: str
    declared_banks: list[str] = []
    bank_profile_id: str | None = None


class OperationOut(Orm, OperationIn):
    id: str
    state: str


class FieldIn(BaseModel):
    name: str
    value: str
    page: int | None = None


class FieldsIn(BaseModel):
    """Manual entry or correction of extracted values. Values entered by a person are 'confirmed'."""
    fields: list[FieldIn]


class FieldOut(Orm):
    name: str
    value: str
    page: int | None
    status: str


class DocumentOut(Orm):
    id: str
    doc_type: str
    filename: str
    sha256: str
    size: int
    fields: list[FieldOut] = []


class DomiciliationIn(BaseModel):
    bank: str
    reference: str
    domiciled_on: date


class FindingOut(Orm):
    rule: str
    outcome: str
    severity: str
    message: str
    evidence: list[dict]


class CheckRunOut(Orm):
    id: str
    stage: str
    pack: str
    pack_version: str
    input_hash: str
    as_of: date
    findings: list[FindingOut]


class DirectiveOut(Orm):
    id: str
    kind: str
    subject: str
    body: str
    status: str
    approved_by: str | None


class MicroGoodIn(BaseModel):
    name: str
    quantity: int = Field(gt=0)
    value_dzd: Decimal = Field(ge=0)
    payment: Literal["bea_card", "bea_account", "transfer", "third_party", "cash"]
    category: str | None = None
    shelf_life_ratio: Decimal | None = Field(default=None, ge=0, le=1)
    purchased_on: date | None = None


class MicroCheckIn(BaseModel):
    card_valid_until: date | None
    activity_code: str | None
    authorisation_valid_until: date | None
    cnas: bool
    bea_account: bool
    trip_start: date
    trip_end: date
    trips_in_month: int = Field(ge=1)
    goods: list[MicroGoodIn]
    declared_at: date | None = None
    entry_on: date | None = None

    @field_validator("trip_end")
    @classmethod
    def _order(cls, v: date, info):
        start = info.data.get("trip_start")
        if start and v < start:
            raise ValueError("trip_end before trip_start")
        return v
