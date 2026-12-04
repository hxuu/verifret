"""Deterministic checks over current document versions and reviewed observations."""

from .checklist import evaluate_checklist
from .chronology import evaluate_chronology
from .consistency import evaluate_procedure
from .equations import evaluate_equations
from .review_types import Finding, Snapshot
from .rule_packs import evaluate_reviewed_pack


def evaluate_snapshot(snapshot: Snapshot) -> tuple[Finding, ...]:
    return (
        *evaluate_checklist(snapshot),
        evaluate_chronology(snapshot),
        *evaluate_reviewed_pack(snapshot),
        *evaluate_equations(snapshot),
        *evaluate_procedure(snapshot),
    )
