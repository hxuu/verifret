"""Evaluate reviewed document equations using only bounded typed references."""

from dataclasses import dataclass
from decimal import Decimal

from ..rules.reconciliation import compare_amounts
from .review_types import (
    MAX_QUANTITY, MONEY_FIELDS, SYNTHETIC_VERSION, WEIGHT_FIELDS, WEIGHT_TOLERANCE_BPS,
    EquationRevision, EquationTarget, Evidence, FieldRevision, Finding, FindingStatus,
    Snapshot, Target, decimal_text, select_field,
)

MAX_EQUATIONS_PER_OPERATION = 64


@dataclass(frozen=True)
class Quantity:
    value: Decimal
    unit: str


@dataclass(frozen=True)
class Resolution:
    value: Quantity | None = None
    evidence: tuple[Evidence, ...] = ()
    reason: str = ""
    invalid: bool = False


def unique_evidence(items: tuple[Evidence, ...]) -> tuple[Evidence, ...]:
    return tuple(dict.fromkeys(items))


def field_quantity(field: FieldRevision) -> Quantity | None:
    if field.normalized is None:
        return None
    if field.field in WEIGHT_FIELDS:
        return Quantity(Decimal(field.normalized), "kg")
    if field.field in MONEY_FIELDS and field.entered_unit:
        return Quantity(Decimal(field.normalized), field.entered_unit)
    return None


def evaluate_equations(snapshot: Snapshot) -> tuple[Finding, ...]:
    series = {item.id: item.series_id for item in snapshot.documents}
    fields: dict[tuple[str, str, str], list[FieldRevision]] = {}
    for item in snapshot.fields:
        fields.setdefault((series[item.document_id], item.field, item.scope), []).append(item)
    equations: dict[tuple[str, str], list[EquationRevision]] = {}
    for item in snapshot.equations:
        if item.status != "excluded":
            equations.setdefault((series[item.document_id], item.key), []).append(item)

    findings: dict[tuple[str, str], Finding] = {}
    resolved: dict[tuple[str, str], Resolution] = {}
    visiting: set[tuple[str, str]] = set()

    def resolve_target(target: Target) -> Resolution:
        if isinstance(target, EquationTarget):
            return resolve_equation((str(target.series_id), target.key))
        candidates = fields.get((str(target.series_id), target.field, target.scope), [])
        evidence = tuple(snapshot.evidence_for(item) for item in candidates)
        observation, reason = select_field(candidates)
        label = f"{target.field.replace('_', ' ')} [{target.scope}]"
        if observation is None:
            return Resolution(evidence=evidence, reason=f"{label}: {reason}")
        quantity = field_quantity(observation)
        if quantity is None:
            return Resolution(evidence=evidence, reason=f"{label}: incompatible quantity")
        return Resolution(value=quantity, evidence=(snapshot.evidence_for(observation),))

    def finish(
        key: tuple[str, str], evidence: tuple[Evidence, ...], status: FindingStatus, message: str,
        *, missing: tuple[str, ...] = (), value: Quantity | None = None, declared: Quantity | None = None,
        invalid: bool = False,
    ) -> Resolution:
        evidence = unique_evidence(evidence)
        details = {}
        if value and declared:
            details = {
                "calculated": decimal_text(value.value), "declared": decimal_text(declared.value), "unit": value.unit,
            }
        findings[key] = Finding(
            key=f"equation:{key[0]}:{key[1]}", rule_id="equations.document_comparison",
            rule_version=SYNTHETIC_VERSION, status=status, title=f"Equation {key[1]}",
            message=message, evidence=evidence, missing=missing, details=details,
        )
        result = Resolution(value=value, evidence=evidence, reason=f"{key[1]}: {message}", invalid=invalid)
        resolved[key] = result
        return result

    def resolve_equation(key: tuple[str, str]) -> Resolution:
        if key in resolved:
            return resolved[key]
        candidates = equations.get(key, [])
        if not candidates:
            return Resolution(reason=f"{key[1]}: missing equation")
        evidence = tuple(snapshot.evidence_for(item) for item in candidates)
        if key in visiting:
            return Resolution(evidence=evidence, reason=f"{key[1]}: circular dependency", invalid=True)
        if len(candidates) != 1:
            return finish(key, evidence, "needs_input", "Resolve competing equation definitions.")
        equation = candidates[0]
        if equation.status != "confirmed":
            return finish(key, evidence, "needs_input", f"The equation source is {equation.status}.")
        visiting.add(key)
        try:
            operands = [resolve_target(target) for target in equation.inputs]
            declared = resolve_target(equation.declared)
        finally:
            visiting.remove(key)
        references = [*operands, declared]
        evidence += tuple(item for reference in references for item in reference.evidence)
        missing = tuple(reference.reason for reference in references if reference.value is None)
        if any(reference.invalid for reference in references):
            return finish(key, evidence, "fail", "An equation dependency is circular or has invalid arithmetic.",
                          missing=missing, invalid=True)
        if missing:
            return finish(key, evidence, "needs_input", "Confirm each listed reference.", missing=missing)
        expected = declared.value
        amounts = [operand.value for operand in operands]
        incompatible = tuple(
            f"Input {index} uses {amount.unit}; expected {expected.unit}."
            for index, amount in enumerate(amounts, 1) if amount.unit != expected.unit
        )
        if incompatible:
            return finish(key, evidence, "needs_input", "The referenced quantities use incompatible units or currencies.",
                          missing=incompatible)
        if equation.operation == "difference":
            calculated = amounts[0].value - amounts[1].value
        else:
            calculated = sum((amount.value for amount in amounts), Decimal(0))
        if not 0 <= calculated <= MAX_QUANTITY:
            return finish(key, evidence, "fail", "Arithmetic produced a value outside the supported range.", invalid=True)
        tolerance = WEIGHT_TOLERANCE_BPS if expected.unit == "kg" else 0
        passed = compare_amounts(expected.value, calculated, tolerance)
        return finish(
            key, evidence, "pass" if passed else "fail",
            "The calculated result matches the declared value." if passed else
            "The calculated result differs from the declared value.",
            value=Quantity(calculated, expected.unit), declared=expected,
        )

    for key in equations:
        resolve_equation(key)
    return tuple(findings[key] for key in equations)
