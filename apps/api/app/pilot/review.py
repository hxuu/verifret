"""Deterministic checks over current document versions and reviewed observations."""

from .equations import evaluate_equations
from .review_types import Finding, Snapshot
from .rule_packs import evaluate_reviewed_pack as evaluate_weights


def evaluate_snapshot(snapshot: Snapshot) -> tuple[Finding, ...]:
    return (*evaluate_weights(snapshot), *evaluate_equations(snapshot))
