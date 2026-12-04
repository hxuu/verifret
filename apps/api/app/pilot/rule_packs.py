"""Load reviewed generic rule plans and bind them to private operation evidence."""

from datetime import date
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import Field, HttpUrl, StringConstraints, model_validator

from ..config import settings
from ..rules.reconciliation import (
    Check, DateCheck, FieldRef, Observation, RulePlan, StrictShape, WeightCheck, check_refs, evaluate,
)
from .review_types import Evidence, FieldRevision, Finding, Snapshot, decimal_text, select_field

DEFAULT_PACK = Path(__file__).with_name("shipment_weights.json")
MAX_PACK_BYTES = 32 * 1024
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]


class Review(StrictShape):
    reviewer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    confirmed_on: date
    professional_role: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)] | None = None
    official_source: HttpUrl | None = None


class ReviewedCheck(StrictShape):
    key: Slug
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    check: Check


class ReviewedPack(StrictShape):
    id: Slug
    version: Annotated[str, StringConstraints(pattern=r"^[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}$")]
    classification: Literal["synthetic", "operational"]
    review: Review
    checks: Annotated[tuple[ReviewedCheck, ...], Field(min_length=1, max_length=16)]

    @model_validator(mode="after")
    def check_review(self):
        if len({item.key for item in self.checks}) != len(self.checks):
            raise ValueError("Use a distinct key for each reviewed rule")
        if self.classification == "operational" and (
            not self.review.professional_role or not self.review.official_source
        ):
            raise ValueError("Operational activation requires a named professional review and official source")
        return self

    def plan(self) -> RulePlan:
        return RulePlan(checks=tuple(item.check for item in self.checks))


def load_reviewed_pack(path: Path) -> tuple[ReviewedPack, str]:
    try:
        with path.open("rb") as pack_file:
            raw = pack_file.read(MAX_PACK_BYTES + 1)
        if len(raw) > MAX_PACK_BYTES:
            raise ValueError("Rule pack exceeds the supported size")
        pack = ReviewedPack.model_validate_json(raw)
        if pack.classification != "synthetic":
            raise ValueError("The pilot runs synthetic packs")
    except (OSError, ValueError):
        raise HTTPException(503, "The reviewed rule pack is unavailable.") from None
    return pack, sha256(raw).hexdigest()


def private_candidates(snapshot: Snapshot) -> dict[tuple[str, str], list[FieldRevision]]:
    sides = {document.id: document.origin for document in snapshot.documents}
    candidates: dict[tuple[str, str], list[FieldRevision]] = {}
    for item in snapshot.fields:
        candidates.setdefault((sides[item.document_id], item.field), []).append(item)
    return candidates


def resolve_ref(
    ref: FieldRef, candidates: list[FieldRevision],
) -> tuple[FieldRevision | None, str | None, list[FieldRevision]]:
    if ref.kind == "mark":
        candidates = [item for item in candidates if item.source.format in {"pdf", "image"}]
    scoped = [item for item in candidates if item.scope == "shipment" and item.status != "excluded"]
    observation, reason = select_field(scoped)
    if not scoped and any(item.status != "excluded" for item in candidates):
        reason = "incomparable scope"
    if observation is not None and ref.kind == "mark" and observation.normalized == "unclear":
        return None, "unclear", scoped
    return observation, reason, scoped or [item for item in candidates if item.status != "excluded"]


def evaluate_reviewed_pack(snapshot: Snapshot) -> tuple[Finding, ...]:
    pack, digest = load_reviewed_pack(settings.reviewed_rule_pack_path or DEFAULT_PACK)
    candidates = private_candidates(snapshot)
    plan = pack.plan()
    resolved = {
        ref: resolve_ref(ref, candidates.get((ref.side, ref.field), []))
        for check in plan.checks for ref in check_refs(check)
    }
    observations = tuple(
        Observation(ref=ref, value=field.normalized, evidence=field.id, confirmed=True)
        for ref, (field, _, _) in resolved.items() if field is not None and field.normalized is not None
    )
    results = []
    for verdict, reviewed in zip(evaluate(plan, observations), pack.checks, strict=True):
        check = reviewed.check
        evidence: list[Evidence] = []
        missing = []
        for ref in check_refs(check):
            field, reason, relevant = resolved[ref]
            if field is None:
                missing.append(f"{ref.side} {ref.field.replace('_', ' ')} ({reason})")
                evidence.extend(snapshot.evidence_for(item) for item in relevant)
            else:
                evidence.append(snapshot.evidence_for(field))
        details = {
            "rule_pack": pack.id, "rule_pack_digest": digest, "rule_program": check.model_dump_json(),
        }
        message = "Confirm one comparable observation for each input."
        if not missing:
            result_text, measurements = describe_outcome(check, verdict.status, verdict.evidence)
            message = result_text
            details.update(measurements)
        results.append(Finding(
            key=reviewed.key if pack.id == "weights" else f"pack:{pack.id}:{reviewed.key}",
            rule_id=f"{pack.id}.{reviewed.key}", rule_version=f"{pack.version}-{pack.classification}",
            title=reviewed.title, status=verdict.status, message=message, evidence=tuple(evidence),
            missing=tuple(missing), details=details,
        ))
    return tuple(results)


def describe_outcome(check: Check, status: str, evidence: tuple[Observation, ...]) -> tuple[str, dict[str, str]]:
    if isinstance(check, WeightCheck):
        tolerance = decimal_text(Decimal(check.tolerance_bps) / 100)
        declared, *parts = [Decimal(item.value) for item in evidence]
        message = f"The weights agree within {tolerance}%." if status == "pass" else (
            f"The weights differ by more than {tolerance}%."
        )
        return message, {"declared_kg": decimal_text(declared), "expected_kg": decimal_text(sum(parts, Decimal(0)))}
    if isinstance(check, DateCheck):
        return ("The dates are in the required order." if status == "pass" else
                "The dates are out of the required order."), {}
    return ("The mark is present." if status == "pass" else "The mark is absent."), {}
