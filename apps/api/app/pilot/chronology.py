"""Synthetic chronology lock for draft bills of lading."""

from datetime import date

from .review_types import (
    SYNTHETIC_VERSION, DocumentVersion, Evidence, FieldName, Finding, Snapshot, select_field,
)

TRANSPORT_DATES: tuple[tuple[FieldName, str], ...] = (
    ("transport_issue_date", "issue date"),
    ("on_board_date", "on-board date"),
)


def evaluate_chronology(snapshot: Snapshot) -> Finding:
    evidence: list[Evidence] = []
    missing: list[str] = []
    transport_dates: list[date] = []

    def reviewed_date(documents: list[DocumentVersion], field: FieldName) -> tuple[date | None, str | None]:
        document_ids = {document.id for document in documents}
        candidates = [
            item for item in snapshot.fields
            if item.document_id in document_ids and item.field == field and item.status != "excluded"
        ]
        shipment = [item for item in candidates if item.scope == "shipment"]
        observation, reason = select_field(shipment)
        evidence.extend(snapshot.evidence_for(item) for item in shipment or candidates)
        if candidates and not shipment:
            return None, "incomparable scope"
        if observation and observation.normalized is not None:
            return date.fromisoformat(observation.normalized), None
        return None, reason

    bank_documents = [document for document in snapshot.documents if document.document_type == "domiciliation"]
    domiciliation, reason = reviewed_date(bank_documents, "domiciliation_date")
    if domiciliation is None:
        missing.append(f"Domiciliation date ({reason or 'missing'})")
        if reason == "missing":
            evidence.extend(snapshot.evidence_for(document) for document in bank_documents)

    drafts = [document for document in snapshot.documents
              if document.document_type == "bill_of_lading" and document.status == "draft"]
    if not drafts:
        missing.append("Draft bill of lading")
    for draft in drafts:
        dates = []
        pending = []
        for field, label in TRANSPORT_DATES:
            confirmed, reason = reviewed_date([draft], field)
            if confirmed is not None:
                dates.append(confirmed)
            elif reason != "missing":
                pending.append(f"{draft.filename}, {label} ({reason})")
        transport_dates.extend(dates)
        missing.extend(pending)
        if not dates and not pending:
            missing.append(f"{draft.filename}: confirm an issue date or an on-board date")
            evidence.append(snapshot.evidence_for(draft))

    finding = {
        "key": "chronology_lock", "rule_id": "transport.chronology_lock", "rule_version": SYNTHETIC_VERSION,
        "title": "Chronology lock", "evidence": tuple(evidence), "missing": tuple(missing),
    }
    if domiciliation is not None and any(day <= domiciliation for day in transport_dates):
        return Finding(**finding, status="fail", blocking=True,
                       message="Shipment hold: a draft bill of lading date is on or before domiciliation.")
    if missing:
        return Finding(**finding, status="needs_input",
                       message="Confirm the domiciliation date and applicable draft bill of lading dates.")
    return Finding(**finding, status="pass",
                   message="Domiciliation precedes the confirmed draft bill of lading dates.")
