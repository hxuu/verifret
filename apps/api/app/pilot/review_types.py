"""Typed observations, evidence, and immutable verification results."""

import re
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

FieldName = Literal[
    "gross_weight", "net_weight", "packaging_weight", "component_weight",
    "domiciliation_date", "transport_issue_date", "on_board_date",
    "stamp_present", "signature_present", "document_reference",
    "declared_amount", "component_amount",
]
WEIGHT_FIELDS = {"gross_weight", "net_weight", "packaging_weight", "component_weight"}
DATE_FIELDS = {"domiciliation_date", "transport_issue_date", "on_board_date"}
MARK_FIELDS = {"stamp_present", "signature_present"}
MONEY_FIELDS = {"declared_amount", "component_amount"}
WEIGHT_UNITS = {"g": Decimal("0.001"), "kg": Decimal("1"), "t": Decimal("1000"), "lb": Decimal("0.45359237")}
MAX_QUANTITY = Decimal("1000000000000")
SYNTHETIC_VERSION = "1.0.0-synthetic"
WEIGHT_TOLERANCE_BPS = 50
AmountText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
Scope = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64, pattern=r"^[\w .-]+$")]
SourceText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1024)]
EquationKey = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")]
Coordinate = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Box = tuple[Coordinate, Coordinate, Coordinate, Coordinate]
ReviewStatus = Literal["confirmed", "unconfirmed", "ambiguous", "unavailable", "excluded"]
FindingStatus = Literal["pass", "fail", "needs_input"]


class Shape(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PDFSource(Shape):
    format: Literal["pdf"]
    page: Annotated[int, Field(ge=1, le=30)]
    box: Box


class WorkbookSource(Shape):
    format: Literal["xlsx"]
    sheet: Annotated[str, StringConstraints(min_length=1, max_length=31)]
    cell: Annotated[str, StringConstraints(pattern=r"^[A-Z]{1,3}[1-9][0-9]{0,3}$")]


class ImageSource(Shape):
    format: Literal["image"]
    box: Box


Source = Annotated[PDFSource | WorkbookSource | ImageSource, Field(discriminator="format")]


class FieldInput(Shape):
    field: FieldName
    scope: Scope = "shipment"
    source: Source
    status: Literal["confirmed", "unconfirmed", "ambiguous", "excluded"] = "unconfirmed"
    value: AmountText | None = None
    unit: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3)] | None = None

    @model_validator(mode="after")
    def unit_matches_field(self):
        if self.unit and self.field not in WEIGHT_FIELDS | MONEY_FIELDS:
            raise ValueError("This field does not take a unit")
        return self


class FieldRevision(Shape):
    id: str
    observation_id: str
    revision: int
    document_id: str
    field: FieldName
    scope: str
    source: Source
    original_reading: str | None
    entered_value: str | None
    entered_unit: str | None
    normalized: str | None
    status: ReviewStatus
    reviewer_id: str
    created_at: datetime
    # Provenance for automatic extraction. Older runs stored without these keys stay valid.
    extracted_by: Literal["reviewer", "model"] = "reviewer"
    quote: str | None = None
    confidence: float | None = None
    alternatives: tuple[str, ...] = ()
    excluded_reason: str | None = None


class FieldTarget(Shape):
    kind: Literal["field"]
    series_id: UUID
    field: FieldName
    scope: Scope = "shipment"


class EquationTarget(Shape):
    kind: Literal["equation"]
    series_id: UUID
    key: EquationKey


Target = Annotated[FieldTarget | EquationTarget, Field(discriminator="kind")]


class EquationInput(Shape):
    key: EquationKey
    source: Source
    expression: SourceText
    operation: Literal["sum", "difference"]
    inputs: Annotated[tuple[Target, ...], Field(min_length=2, max_length=8)]
    declared: FieldTarget
    status: Literal["confirmed", "unconfirmed", "ambiguous", "excluded"] = "unconfirmed"

    @model_validator(mode="after")
    def validate_difference(self):
        if self.operation == "difference" and len(self.inputs) != 2:
            raise ValueError("A difference requires exactly two inputs")
        return self


class EquationRevision(EquationInput):
    id: str
    observation_id: str
    revision: int
    document_id: str
    original_reading: str | None
    reviewer_id: str
    created_at: datetime
    status: ReviewStatus


class DocumentVersion(Shape):
    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: str
    series_id: str
    version: int
    digest: str
    origin: str
    document_type: str
    status: str | None
    filename: str
    format: str


class Evidence(Shape):
    document_id: str
    series_id: str
    document_version: int
    filename: str
    origin: str
    source: Source | None = None
    status: ReviewStatus | None = None
    field: str | None = None
    scope: str | None = None
    original_reading: str | None = None
    entered_value: str | None = None
    entered_unit: str | None = None
    normalized: str | None = None
    field_revision_id: str | None = None
    equation_revision_id: str | None = None
    equation_expression: str | None = None
    equation_key: str | None = None
    extracted_by: str | None = None
    quote: str | None = None


class Snapshot(Shape):
    documents: tuple[DocumentVersion, ...]
    fields: tuple[FieldRevision, ...]
    equations: tuple[EquationRevision, ...] = ()

    def evidence_for(self, observation: FieldRevision | EquationRevision | DocumentVersion) -> Evidence:
        document = observation if isinstance(observation, DocumentVersion) else next(
            item for item in self.documents if item.id == observation.document_id
        )
        location = {
            "document_id": document.id, "series_id": document.series_id,
            "document_version": document.version, "filename": document.filename, "origin": document.origin,
        }
        if isinstance(observation, DocumentVersion):
            return Evidence(**location)
        source = {
            "source": observation.source, "status": observation.status, "original_reading": observation.original_reading,
        }
        if isinstance(observation, FieldRevision):
            return Evidence(
                **location, **source, field=observation.field, scope=observation.scope,
                entered_value=observation.entered_value, entered_unit=observation.entered_unit,
                normalized=observation.normalized, field_revision_id=observation.id,
                extracted_by=observation.extracted_by, quote=observation.quote,
            )
        return Evidence(
            **location, **source, equation_revision_id=observation.id,
            equation_expression=observation.expression, equation_key=observation.key,
        )


class Finding(Shape):
    key: str
    rule_id: str
    rule_version: str
    status: FindingStatus
    title: str
    message: str
    blocking: bool = False
    evidence: tuple[Evidence, ...] = ()
    missing: tuple[str, ...] = ()
    details: dict[str, str] = Field(default_factory=dict)


def decimal_text(value: Decimal) -> str:
    if not value:
        return "0"
    return format(value.normalize(), "f")


def parse_decimal(value: str) -> Decimal:
    if not re.fullmatch(r"[0-9]{1,13}(?:[.,][0-9]{1,6})?", value):
        raise ValueError("Enter a decimal using a point or comma, with no thousands separator")
    return Decimal(value.replace(",", "."))


def normalize_value(field: FieldName, value: str | None, unit: str | None) -> str:
    if value is None:
        raise ValueError("Supply a value to confirm the observation")
    if field in WEIGHT_FIELDS:
        if unit not in WEIGHT_UNITS:
            raise ValueError("Choose a supported weight unit")
        weight = parse_decimal(value) * WEIGHT_UNITS[unit]
        if weight > MAX_QUANTITY:
            raise ValueError("Weight exceeds the supported range")
        return decimal_text(weight)
    if field in MONEY_FIELDS:
        if unit is None or not re.fullmatch(r"[A-Z]{3}", unit):
            raise ValueError("Enter the three-letter currency code")
        return decimal_text(parse_decimal(value))
    if field in DATE_FIELDS:
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            raise ValueError("Enter the date as YYYY-MM-DD") from None
        if parsed.isoformat() != value:
            raise ValueError("Enter the date as YYYY-MM-DD")
        return value
    if field in MARK_FIELDS and value not in {"present", "absent", "unclear"}:
        raise ValueError("Choose present, absent, or unclear")
    return value


def as_utc(value: datetime) -> datetime:
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


def select_field(candidates: list[FieldRevision]) -> tuple[FieldRevision | None, str | None]:
    active = [candidate for candidate in candidates if candidate.status != "excluded"]
    if not active:
        return None, "missing"
    if len(active) != 1:
        # Several observations that state exactly the same confirmed value agree; use the first.
        values = {item.normalized for item in active if item.status == "confirmed"}
        if len(values) == 1 and None not in values and all(item.status == "confirmed" for item in active):
            return active[0], None
        return None, "competing observations"
    observation = active[0]
    if observation.status != "confirmed" or observation.normalized is None:
        return None, observation.status
    return observation, None
