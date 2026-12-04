"""Deterministic checks over current document versions and reviewed observations."""

from decimal import Decimal

from ..rules.reconciliation import compare_amounts
from .checklist import evaluate_checklist
from .chronology import evaluate_chronology
from .equations import evaluate_equations
from .review_types import (
    SYNTHETIC_VERSION, WEIGHT_TOLERANCE_BPS, FieldRevision, Finding, Snapshot, decimal_text, select_field,
)

WEIGHT_CHECKS = (
    ("gross_weight", "Gross shipment weight", "gross_weight", ("gross_weight",)),
    ("net_weight", "Net shipment weight", "net_weight", ("net_weight",)),
    ("gross_matches_net_packaging", "Gross weight versus net plus packaging", "gross_weight",
     ("net_weight", "packaging_weight")),
)


def evaluate_weights(snapshot: Snapshot) -> tuple[Finding, ...]:
    side_by_document = {item.id: item.origin for item in snapshot.documents}
    candidates: dict[tuple[str, str], list[FieldRevision]] = {}
    for field in snapshot.fields:
        candidates.setdefault((side_by_document[field.document_id], field.field), []).append(field)
    findings = []
    for key, title, exporter_field, importer_fields in WEIGHT_CHECKS:
        refs = (("exporter", exporter_field), *(("importer", name) for name in importer_fields))
        evidence = []
        missing = []
        values = []
        for side, name in refs:
            relevant = candidates.get((side, name), [])
            scoped = [item for item in relevant if item.scope == "shipment"]
            observation, reason = select_field(scoped)
            if not scoped and any(item.status != "excluded" for item in relevant):
                reason = "incomparable scope"
            if observation is None:
                missing.append(f"{side} {name.replace('_', ' ')} ({reason})")
                evidence.extend(snapshot.evidence_for(item) for item in scoped or relevant)
            else:
                values.append(Decimal(observation.normalized))
                evidence.append(snapshot.evidence_for(observation))
        finding = {
            "key": key, "rule_id": f"weights.{key}", "rule_version": SYNTHETIC_VERSION,
            "title": title, "evidence": tuple(evidence), "missing": tuple(missing),
        }
        if missing:
            findings.append(Finding(
                **finding, status="needs_input", message="Confirm a single comparable shipment total for each input.",
            ))
            continue
        declared, *parts = values
        expected = sum(parts, Decimal(0))
        passed = compare_amounts(declared, expected, WEIGHT_TOLERANCE_BPS)
        findings.append(Finding(
            **finding, status="pass" if passed else "fail",
            message="The weights agree within 0.5%." if passed else "The weights differ by more than 0.5%.",
            details={"declared_kg": decimal_text(declared), "expected_kg": decimal_text(expected)},
        ))
    return tuple(findings)


def evaluate_snapshot(snapshot: Snapshot) -> tuple[Finding, ...]:
    return (
        *evaluate_checklist(snapshot),
        evaluate_chronology(snapshot),
        *evaluate_weights(snapshot),
        *evaluate_equations(snapshot),
    )
