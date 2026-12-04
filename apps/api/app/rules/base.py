"""Rule engine primitives.

Rules are pure functions: they receive typed inputs, never touch the database or the network,
and return a list of `Result`. The same inputs always give the same results (AI guarantees AI-001 to AI-012):
the model only extracts values; every decision is taken here, in code, with Decimal arithmetic.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any


class Outcome(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    NEEDS_INPUT = "needs_input"


class Severity(str, Enum):
    BLOCKING = "blocking"
    HIGH = "high"
    ATTENTION = "attention"


@dataclass(frozen=True)
class Evidence:
    """Where a value came from: document, field, value as read, page."""
    document: str
    field: str
    value: str
    page: int | None = None


@dataclass(frozen=True)
class Result:
    rule: str
    outcome: Outcome
    severity: Severity
    message: str
    evidence: tuple[Evidence, ...] = field(default_factory=tuple)

    @property
    def is_blocking_open(self) -> bool:
        return self.outcome != Outcome.PASS and self.severity == Severity.BLOCKING


def ok(rule: str, severity: Severity, message: str, *evidence: Evidence) -> Result:
    return Result(rule, Outcome.PASS, severity, message, tuple(evidence))


def fail(rule: str, severity: Severity, message: str, *evidence: Evidence) -> Result:
    return Result(rule, Outcome.FAIL, severity, message, tuple(evidence))


def needs(rule: str, severity: Severity, message: str, *evidence: Evidence) -> Result:
    return Result(rule, Outcome.NEEDS_INPUT, severity, message, tuple(evidence))


def _default(o: Any) -> Any:
    if isinstance(o, Decimal):
        return str(o)
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    if isinstance(o, Enum):
        return o.value
    if is_dataclass(o):
        return asdict(o)
    raise TypeError(type(o))


def input_hash(payload: Any) -> str:
    """sha256 of the canonical JSON of the inputs, stored with every check run (DR-006)."""
    data = json.dumps(payload, default=_default, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def fmt_da(amount: Decimal) -> str:
    q = amount.quantize(Decimal("1"))
    return f"{q:,}".replace(",", " ") + " DA"
