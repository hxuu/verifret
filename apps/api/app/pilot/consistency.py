"""Procedure consistency: every document of one import procedure must tell the same story.

All current documents of a procedure (operation) are compared with each other, whatever side
they come from. Values are compared after unit conversion (weights in kg; amounts only within the
same currency, never converted). Some facts are functions of other facts, so a value missing from
one document can be derived from values in that same document before it is compared:

    gross = net + packaging              (and each of the three from the other two)
    gross or net = sum of item weights   (packing-list lines)
    declared amount = sum of line amounts (same currency)

Rules (rule_id → meaning):

    procedure.agree.<field>      every document that states <field> agrees with the others
    procedure.currency           amounts of the procedure use one currency
    procedure.internal.<field>   a document states two different values for <field>
    procedure.arithmetic.<doc>   gross = net + packaging and gross >= net inside one document
    procedure.lines.<doc>.<kind> item lines add up to the document total
    procedure.balance            procedure-level gross = net + packaging across documents
    procedure.date_order         domiciliation precedes the on-board and transport issue dates
    procedure.coverage           there is something to compare at all

A failing rule never edits data. It names the documents that disagree and asks a person to
validate: either the document really is wrong, or the reader misread it.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field as dataclass_field
from datetime import date
from decimal import Decimal

from .review_types import (
    DATE_FIELDS, MONEY_FIELDS, WEIGHT_FIELDS, WEIGHT_TOLERANCE_BPS, DocumentVersion, Evidence, FieldRevision,
    Finding, Snapshot, decimal_text,
)

RULE_VERSION = "1.0.0"
COMPARED = ("gross_weight", "net_weight", "packaging_weight", "declared_amount",
            "domiciliation_date", "transport_issue_date", "on_board_date")
LABELS = {
    "gross_weight": "Gross weight", "net_weight": "Net weight", "packaging_weight": "Packaging weight",
    "declared_amount": "Declared amount", "domiciliation_date": "Domiciliation date",
    "transport_issue_date": "Transport document issue date", "on_board_date": "On-board date",
    "component_weight": "Item weights", "component_amount": "Line amounts",
}
AMOUNT_TOLERANCE = Decimal("0.01")


@dataclass(frozen=True)
class Fact:
    document: DocumentVersion
    field: str
    value: Decimal | date
    unit: str | None  # "kg" for weights, ISO code for amounts, None for dates
    evidence: tuple[Evidence, ...]
    derived: str | None = None  # formula when the value was computed from other facts

    def text(self) -> str:
        if isinstance(self.value, date):
            shown = self.value.isoformat()
        else:
            shown = f"{decimal_text(self.value)} {self.unit}"
        return f"{shown} (derived: {self.derived})" if self.derived else shown


@dataclass
class DocumentFacts:
    document: DocumentVersion
    facts: dict[str, Fact] = dataclass_field(default_factory=dict)
    conflicts: dict[str, list[FieldRevision]] = dataclass_field(default_factory=dict)
    components: dict[str, list[FieldRevision]] = dataclass_field(default_factory=lambda: defaultdict(list))


def weights_agree(a: Decimal, b: Decimal) -> bool:
    largest = max(abs(a), abs(b))
    return abs(a - b) <= largest * WEIGHT_TOLERANCE_BPS / Decimal(10000)


def same(fact: Fact, other: Fact) -> bool:
    if fact.field in WEIGHT_FIELDS:
        return weights_agree(fact.value, other.value)
    if fact.field in MONEY_FIELDS:
        return fact.unit == other.unit and abs(fact.value - other.value) < AMOUNT_TOLERANCE
    return fact.value == other.value


def parse(revision: FieldRevision) -> tuple[Decimal | date, str | None]:
    if revision.field in DATE_FIELDS:
        return date.fromisoformat(revision.normalized), None
    if revision.field in WEIGHT_FIELDS:
        return Decimal(revision.normalized), "kg"
    return Decimal(revision.normalized), revision.entered_unit


def collect(snapshot: Snapshot) -> list[DocumentFacts]:
    by_document: dict[str, list[FieldRevision]] = defaultdict(list)
    for item in snapshot.fields:
        if item.status == "confirmed" and item.normalized is not None:
            by_document[item.document_id].append(item)
    out = []
    for document in snapshot.documents:
        facts = DocumentFacts(document)
        grouped: dict[str, list[FieldRevision]] = defaultdict(list)
        for item in by_document[document.id]:
            if item.field in {"component_weight", "component_amount"}:
                facts.components[item.field].append(item)
            elif item.scope == "shipment" and item.field in COMPARED:
                grouped[item.field].append(item)
        for name, items in grouped.items():
            first = items[0]
            value, unit = parse(first)
            candidates = [Fact(document, name, *parse(item), (snapshot.evidence_for(item),)) for item in items]
            alternative_values = [alt for item in items for alt in item.alternatives]
            if any(not same(candidates[0], other) for other in candidates[1:]) or alternative_values:
                facts.conflicts[name] = items
                continue
            facts.facts[name] = Fact(document, name, value, unit, tuple(c.evidence[0] for c in candidates))
        out.append(facts)
    return out


def derive(doc: DocumentFacts) -> None:
    """Fill gross/net/packaging from the other two inside one document."""
    f = doc.facts
    gross, net, pack = f.get("gross_weight"), f.get("net_weight"), f.get("packaging_weight")
    if gross and net and not pack and gross.value >= net.value:
        f["packaging_weight"] = Fact(doc.document, "packaging_weight", gross.value - net.value, "kg",
                                     gross.evidence + net.evidence, "gross − net")
    elif gross and pack and not net and gross.value >= pack.value:
        f["net_weight"] = Fact(doc.document, "net_weight", gross.value - pack.value, "kg",
                               gross.evidence + pack.evidence, "gross − packaging")
    elif net and pack and not gross:
        f["gross_weight"] = Fact(doc.document, "gross_weight", net.value + pack.value, "kg",
                                 net.evidence + pack.evidence, "net + packaging")
    amounts = doc.components.get("component_amount", [])
    currencies = {item.entered_unit for item in amounts}
    if len(amounts) >= 2 and len(currencies) == 1 and "declared_amount" not in f and "declared_amount" not in doc.conflicts:
        total = sum((Decimal(item.normalized) for item in amounts), Decimal(0))
        f["declared_amount"] = Fact(doc.document, "declared_amount", total, currencies.pop(), (), "sum of line amounts")


def finding(key: str, rule: str, status: str, title: str, message: str, evidence=(), details=None,
            missing=(), blocking=False, suspects=()) -> Finding:
    details = dict(details or {})
    if status == "fail":
        details["validation"] = "required"
        if suspects:
            # The documents most likely to be wrong, i.e. the ones a "misread" verdict applies to.
            details["suspects"] = ",".join(dict.fromkeys(suspects))
    return Finding(key=f"procedure:{key}", rule_id=f"procedure.{rule}", rule_version=RULE_VERSION,
                   status=status, title=title, message=message, evidence=tuple(evidence),
                   details=details, missing=tuple(missing), blocking=blocking)


def dedupe(evidence) -> tuple[Evidence, ...]:
    seen, out = set(), []
    for item in evidence:
        identity = (item.document_id, item.field_revision_id, item.field)
        if identity not in seen:
            seen.add(identity)
            out.append(item)
    return tuple(out)


def clusters(facts: list[Fact]) -> list[list[Fact]]:
    groups: list[list[Fact]] = []
    for fact in facts:
        for group in groups:
            if same(group[0], fact):
                group.append(fact)
                break
        else:
            groups.append([fact])
    return sorted(groups, key=len, reverse=True)


def agreement(name: str, facts: list[Fact]) -> list[Finding]:
    label = LABELS[name]
    details = {item.document.filename: item.text() for item in facts}
    evidence = dedupe(e for item in facts for e in (item.evidence or ()))
    groups = clusters(facts)
    if len(groups) == 1:
        return [finding(f"agree:{name}", f"agree.{name}", "pass", f"{label} agrees",
                        f"{len(facts)} documents state the same {label.lower()}: {facts[0].text()}.",
                        evidence, details)]
    majority = groups[0] if len(groups[0]) > len(groups[1]) else None
    if majority:
        outliers = [fact for group in groups[1:] for fact in group]
        suspects = [fact.document.id for fact in outliers]
        named = ", ".join(f"{fact.document.filename} says {fact.text()}" for fact in outliers)
        message = (f"{len(majority)} document(s) say {majority[0].text()}, but {named}. "
                   "Validate whether the document is wrong or the reader misread it.")
    else:
        suspects = []
        named = "; ".join(f"{fact.document.filename}: {fact.text()}" for fact in facts)
        message = f"The documents disagree with no majority ({named}). Validate which document is wrong."
    if name in WEIGHT_FIELDS:
        message += f" Weights are compared in kg with a {decimal_text(Decimal(WEIGHT_TOLERANCE_BPS) / 100)}% tolerance."
    return [finding(f"agree:{name}", f"agree.{name}", "fail", f"{label} differs between documents", message,
                    evidence, details, suspects=suspects)]


def evaluate_procedure(snapshot: Snapshot) -> tuple[Finding, ...]:
    documents = collect(snapshot)
    findings: list[Finding] = []

    for doc in documents:
        for name, items in doc.conflicts.items():
            values = sorted({f"{item.entered_value} {item.entered_unit or ''}".strip() for item in items}
                            | {alt for item in items for alt in item.alternatives})
            findings.append(finding(
                f"internal:{doc.document.id}:{name}", f"internal.{name}", "fail",
                f"{LABELS[name]} stated twice in {doc.document.filename}",
                f"{doc.document.filename} states different values for the {LABELS[name].lower()}: "
                f"{', '.join(values)}. Validate which one the document means.",
                [snapshot.evidence_for(item) for item in items], suspects=[doc.document.id]))
        derive(doc)

        gross, net, pack = (doc.facts.get(key) for key in ("gross_weight", "net_weight", "packaging_weight"))
        if gross and net and net.value > gross.value * (1 + Decimal(WEIGHT_TOLERANCE_BPS) / 10000):
            findings.append(finding(
                f"arithmetic:{doc.document.id}:order", "arithmetic.gross_below_net", "fail",
                f"Net above gross in {doc.document.filename}",
                f"Net weight {net.text()} is above gross weight {gross.text()}.", gross.evidence + net.evidence,
                suspects=[doc.document.id]))
        elif gross and net and pack and not (gross.derived or net.derived or pack.derived):
            total = net.value + pack.value
            ok = weights_agree(gross.value, total)
            findings.append(finding(
                f"arithmetic:{doc.document.id}:balance", "arithmetic.balance", "pass" if ok else "fail",
                f"Gross = net + packaging in {doc.document.filename}",
                f"Gross {gross.text()} {'matches' if ok else 'does not match'} net + packaging "
                f"{decimal_text(total)} kg.", gross.evidence + net.evidence + pack.evidence,
                suspects=[doc.document.id]))

        lines = doc.components.get("component_weight", [])
        if len(lines) >= 2:
            total = sum((Decimal(item.normalized) for item in lines), Decimal(0))
            targets = [fact for fact in (gross, net) if fact and not fact.derived]
            if targets:
                ok = any(weights_agree(fact.value, total) for fact in targets)
                findings.append(finding(
                    f"lines:{doc.document.id}:weight", "lines.weight", "pass" if ok else "fail",
                    f"Item weights add up in {doc.document.filename}",
                    f"The {len(lines)} item weights total {decimal_text(total)} kg; the document states "
                    + " / ".join(fact.text() for fact in targets) + ".",
                    [snapshot.evidence_for(item) for item in lines] + [e for fact in targets for e in fact.evidence],
                    suspects=[doc.document.id]))
        amounts = doc.components.get("component_amount", [])
        declared = doc.facts.get("declared_amount")
        if len(amounts) >= 2 and declared and not declared.derived:
            currencies = {item.entered_unit for item in amounts}
            total = sum((Decimal(item.normalized) for item in amounts), Decimal(0))
            ok = currencies == {declared.unit} and abs(total - declared.value) < AMOUNT_TOLERANCE
            findings.append(finding(
                f"lines:{doc.document.id}:amount", "lines.amount", "pass" if ok else "fail",
                f"Line amounts add up in {doc.document.filename}",
                f"The {len(amounts)} lines total {decimal_text(total)} {'/'.join(sorted(c or '?' for c in currencies))}; "
                f"the declared amount is {declared.text()}.",
                [snapshot.evidence_for(item) for item in amounts] + list(declared.evidence),
                suspects=[doc.document.id]))

    by_field: dict[str, list[Fact]] = defaultdict(list)
    for doc in documents:
        for name, fact in doc.facts.items():
            by_field[name].append(fact)

    amounts = by_field.pop("declared_amount", [])
    currencies = {fact.unit for fact in amounts}
    if len(currencies) > 1:
        findings.append(finding(
            "currency", "currency", "fail", "Documents use different currencies",
            "Amounts are never converted between currencies: "
            + "; ".join(f"{fact.document.filename}: {fact.text()}" for fact in amounts) + ".",
            dedupe(e for fact in amounts for e in fact.evidence)))
    for code in sorted(c for c in currencies if c):
        same_currency = [fact for fact in amounts if fact.unit == code]
        if len({fact.document.id for fact in same_currency}) >= 2:
            findings.extend(agreement("declared_amount", same_currency))

    compared = 0
    for name in COMPARED:
        facts = by_field.get(name, [])
        if len({fact.document.id for fact in facts}) >= 2:
            compared += 1
            findings.extend(agreement(name, facts))

    def consensus(name: str) -> Fact | None:
        facts = by_field.get(name, [])
        if not facts:
            return None
        groups = clusters(facts)
        if len(groups) > 1 and len(groups[0]) == len(groups[1]):
            return None
        group = groups[0]
        return next((fact for fact in group if not fact.derived), group[0])

    gross, net, pack = consensus("gross_weight"), consensus("net_weight"), consensus("packaging_weight")
    if gross and net and pack and len({gross.document.id, net.document.id, pack.document.id}) > 1:
        total = net.value + pack.value
        ok = weights_agree(gross.value, total)
        findings.append(finding(
            "balance", "balance", "pass" if ok else "fail", "Procedure weights balance",
            f"Across documents, gross {gross.text()} {'matches' if ok else 'does not match'} net {net.text()} "
            f"+ packaging {pack.text()} = {decimal_text(total)} kg.",
            dedupe(gross.evidence + net.evidence + pack.evidence)))

    domiciliation = consensus("domiciliation_date")
    later = [fact for fact in (consensus("on_board_date"), consensus("transport_issue_date")) if fact]
    if domiciliation and later:
        early = [fact for fact in later if fact.value <= domiciliation.value]
        findings.append(finding(
            "date_order", "date_order", "fail" if early else "pass", "Domiciliation comes first",
            ("Domiciliation " + domiciliation.text() + " is not before "
             + ", ".join(f"{LABELS[fact.field].lower()} {fact.text()} ({fact.document.filename})" for fact in early)
             + ". Goods may not ship before the bank domiciliation.") if early else
            "Domiciliation " + domiciliation.text() + " precedes the shipping dates.",
            dedupe(domiciliation.evidence + tuple(e for fact in later for e in fact.evidence)),
            blocking=bool(early)))

    if compared == 0 and not amounts:
        findings.append(finding(
            "coverage", "coverage", "needs_input", "Nothing to cross-check yet",
            "At least two documents of this procedure must state the same fact (weight, amount or date) "
            "before they can be compared.",
            [snapshot.evidence_for(document) for document in snapshot.documents],
            missing=("A second document stating the same weight, amount or date",)))
    return tuple(findings)
