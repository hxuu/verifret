"""Evaluate a closed rule language on confirmed, source-linked observations."""

import re
from datetime import date
from decimal import Decimal, localcontext
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


Side = Literal["exporter", "importer"]
Kind = Literal["weight_kg", "date", "mark"]
FIELDS: dict[str, Kind] = {
    "gross_weight": "weight_kg",
    "net_weight": "weight_kg",
    "packaging_weight": "weight_kg",
    "domiciliation_date": "date",
    "transport_issue_date": "date",
    "on_board_date": "date",
    "stamp_present": "mark",
    "signature_present": "mark",
}


class StrictShape(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class FieldRef(StrictShape):
    side: Side
    field: Literal[
        "gross_weight", "net_weight", "packaging_weight", "domiciliation_date",
        "transport_issue_date", "on_board_date", "stamp_present", "signature_present",
    ]

    @property
    def kind(self) -> Kind:
        return FIELDS[self.field]


class WeightCheck(StrictShape):
    op: Literal["weight_matches_sum"]
    total: FieldRef
    parts: Annotated[tuple[FieldRef, ...], Field(min_length=1, max_length=8)]
    tolerance_bps: Annotated[int, Field(strict=True, ge=0, le=1000)] = 50

    @model_validator(mode="after")
    def check_types(self):
        parts = {(part.side, part.field) for part in self.parts}
        if self.total.kind != "weight_kg" or any(part.kind != "weight_kg" for part in self.parts):
            raise ValueError("Weight checks require weight fields")
        if len(parts) != len(self.parts) or (self.total.side, self.total.field) in parts:
            raise ValueError("Weight checks require distinct total and part references")
        return self


class DateCheck(StrictShape):
    op: Literal["date_before"]
    earlier: FieldRef
    later: FieldRef

    @model_validator(mode="after")
    def check_types(self):
        if self.earlier.kind != "date" or self.later.kind != "date" or self.earlier == self.later:
            raise ValueError("Date checks require distinct date fields")
        return self


class MarkCheck(StrictShape):
    op: Literal["mark_present"]
    mark: FieldRef

    @model_validator(mode="after")
    def check_type(self):
        if self.mark.kind != "mark":
            raise ValueError("Mark checks require stamp or signature observations")
        return self


Check = Annotated[WeightCheck | DateCheck | MarkCheck, Field(discriminator="op")]


class RulePlan(StrictShape):
    checks: Annotated[tuple[Check, ...], Field(min_length=1, max_length=16)]


class Observation(StrictShape):
    ref: FieldRef
    value: Annotated[str, Field(min_length=1, max_length=40)]
    evidence: Annotated[str, Field(min_length=1, max_length=500)]
    confirmed: Annotated[bool, Field(strict=True)]

    @model_validator(mode="after")
    def validate_confirmed_value(self):
        if self.confirmed:
            self.normalized()
        return self

    def normalized(self) -> Decimal | date | bool:
        if self.ref.kind == "weight_kg":
            if not re.fullmatch(r"[0-9]{1,13}(?:\.[0-9]{1,14})?", self.value):
                raise ValueError("Use a decimal weight in kilograms with up to fourteen decimal places")
            value = Decimal(self.value)
            if value > Decimal("1e12"):
                raise ValueError("Invalid weight in kilograms")
            return value
        if self.ref.kind == "date":
            value = date.fromisoformat(self.value)
            if value.isoformat() != self.value:
                raise ValueError("Dates must use YYYY-MM-DD")
            return value
        if self.value not in {"present", "absent"}:
            raise ValueError("A mark observation must be present or absent")
        return self.value == "present"


class Finding(StrictShape):
    check: int
    status: Literal["pass", "fail", "needs_input"]
    evidence: tuple[Observation, ...]
    missing: tuple[FieldRef, ...] = ()


def compare_amounts(declared: Decimal, expected: Decimal, tolerance_bps: int) -> bool:
    with localcontext() as context:
        context.prec = 40
        return abs(declared - expected) * 10_000 <= abs(expected) * tolerance_bps


def check_refs(check: Check) -> tuple[FieldRef, ...]:
    if isinstance(check, WeightCheck):
        return (check.total, *check.parts)
    if isinstance(check, DateCheck):
        return (check.earlier, check.later)
    return (check.mark,)


def evaluate(plan: RulePlan, observations: tuple[Observation, ...]) -> tuple[Finding, ...]:
    sources = {(item.ref.side, item.ref.field): item for item in observations}
    if len(sources) != len(observations):
        raise ValueError("Resolve competing observations before checking")

    findings = []
    for index, check in enumerate(plan.checks, start=1):
        evidence = []
        missing = []
        for ref in check_refs(check):
            item = sources.get((ref.side, ref.field))
            if item is None or not item.confirmed:
                missing.append(ref)
            else:
                evidence.append(item)
        if missing:
            findings.append(Finding(check=index, status="needs_input", evidence=tuple(evidence), missing=tuple(missing)))
            continue
        values = [item.normalized() for item in evidence]
        if isinstance(check, WeightCheck):
            with localcontext() as context:
                context.prec = 40
                total, *parts = values
                expected = sum(parts, Decimal(0))
                # The plan's parts are the reference. An expected zero only matches zero.
                passed = compare_amounts(total, expected, check.tolerance_bps)
        elif isinstance(check, DateCheck):
            passed = values[0] < values[1]
        else:
            passed = values[0] is True
        findings.append(Finding(check=index, status="pass" if passed else "fail", evidence=tuple(evidence)))
    return tuple(findings)
