"""Standalone document checks for the synthetic sea-import profile."""

from collections import defaultdict
from decimal import Decimal

from .review_types import (
    MARK_FIELDS, SYNTHETIC_VERSION, DocumentVersion, FieldName, FieldRevision, Finding, Snapshot, select_field,
)

STANDARD_FIELDS: dict[str, tuple[FieldName, ...]] = {
    "domiciliation": ("document_reference", "domiciliation_date"),
    "bill_of_lading": ("document_reference",),
    "commercial_invoice": ("document_reference", "declared_amount"),
    "packing_list": ("gross_weight", "net_weight"),
}
FINAL_MARKS: tuple[FieldName, ...] = ("stamp_present", "signature_present")
FIELD_LABELS: dict[FieldName, str] = {
    "document_reference": "Document reference",
    "domiciliation_date": "Domiciliation date",
    "declared_amount": "Declared amount",
    "gross_weight": "Gross weight",
    "net_weight": "Net weight",
    "stamp_present": "Company stamp",
    "signature_present": "Signer signature or facsimile",
}


def checklist_fields(document: DocumentVersion) -> tuple[FieldName, ...]:
    required = STANDARD_FIELDS.get(document.document_type, ())
    if document.status == "final" and document.document_type in {"commercial_invoice", "packing_list"}:
        return (*required, *FINAL_MARKS)
    return required


def field_check(
    snapshot: Snapshot, document: DocumentVersion, name: FieldName, fields: list[FieldRevision],
) -> Finding:
    mark = name in MARK_FIELDS
    label = FIELD_LABELS[name]
    candidates = [item for item in fields if not mark or item.source.format in {"pdf", "image"}]
    observation, reason = select_field(candidates)
    status = "pass"
    missing = ()
    if observation is None:
        status = "needs_input"
        missing = (f"{label} ({reason})",)
        message = (
            f"Inspect the source and record the {label.lower()} as present, absent, or unclear. "
            "A printed label alone supplies no evidence of a mark."
            if mark else f"Confirm the {label.lower()} in this document."
        )
    elif mark and observation.normalized == "unclear":
        status = "needs_input"
        message = f"The reviewer recorded the {label.lower()} as unclear."
    elif mark and observation.normalized == "absent":
        status = "fail"
        message = f"The reviewer recorded the {label.lower()} as absent."
    elif mark:
        message = f"The reviewer recorded the {label.lower()} as present in the selected region."
    else:
        message = f"The {label.lower()} is confirmed."
    return Finding(
        key=f"checklist:{document.id}:{name}", rule_id=f"checklist.{name}", rule_version=SYNTHETIC_VERSION,
        status=status, title=label, message=message, missing=missing,
        evidence=tuple(snapshot.evidence_for(item) for item in candidates) or (snapshot.evidence_for(document),),
    )


def inconsistent_weights(
    snapshot: Snapshot, document: DocumentVersion, fields: dict[FieldName, list[FieldRevision]],
) -> Finding | None:
    gross, _ = select_field(fields.get("gross_weight", []))
    net, _ = select_field(fields.get("net_weight", []))
    if gross is None or net is None or Decimal(net.normalized) <= Decimal(gross.normalized):
        return None
    return Finding(
        key=f"checklist:{document.id}:gross_below_net", rule_id="checklist.gross_below_net",
        rule_version=SYNTHETIC_VERSION, status="fail", title="Gross weight below net weight",
        message="The confirmed net shipment weight exceeds the gross shipment weight in this document.",
        evidence=(snapshot.evidence_for(gross), snapshot.evidence_for(net)),
    )


def evaluate_checklist(snapshot: Snapshot) -> tuple[Finding, ...]:
    by_document: dict[str, dict[FieldName, list[FieldRevision]]] = defaultdict(lambda: defaultdict(list))
    for item in snapshot.fields:
        if item.scope == "shipment" or item.field in MARK_FIELDS:
            by_document[item.document_id][item.field].append(item)
    findings = []
    for document in snapshot.documents:
        fields = by_document[document.id]
        findings.extend(
            field_check(snapshot, document, field, fields[field])
            for field in checklist_fields(document)
        )
        inconsistency = inconsistent_weights(snapshot, document, fields)
        if inconsistency:
            findings.append(inconsistency)
    return tuple(findings)
