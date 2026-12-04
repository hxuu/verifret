"""Stage 1 service: database -> rule inputs -> check run -> readiness report and supplier directive."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..models import (BankEncours, BankProfile, CheckRun, Company, Domiciliation, Document, Finding,
                      FinancialStatement, Operation, SupplierDirective)
from ..rules import stage1
from ..rules.base import Severity, input_hash

TRANSPORT_TYPES = {"bl": "Connaissement", "awb": "Lettre de transport aérien", "cmr": "Lettre de voiture CMR"}


def _d(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


def _fields(doc: Document) -> dict[str, str]:
    return {f.name: f.value for f in doc.fields}


def build_input(db: Session, op: Operation, as_of: date) -> stage1.Stage1Input:
    company = db.get(Company, op.company_id)
    profile = db.get(BankProfile, op.bank_profile_id) if op.bank_profile_id else None
    docs = list(op.documents)

    proforma = None
    pf_doc = next((d for d in docs if d.doc_type == "proforma"), None)
    if pf_doc:
        f = _fields(pf_doc)
        lines = tuple(
            stage1.ProformaLine(l["description"], Decimal(str(l["quantity"])), Decimal(str(l["unit_price"])))
            for l in json.loads(f.get("lines", "[]"))
        )
        proforma = stage1.Proforma(
            number=f.get("number", pf_doc.filename), issued_on=_d(f.get("issued_on")), valid_until=_d(f.get("valid_until")),
            currency=f.get("currency"), incoterm=f.get("incoterm"), named_place=f.get("named_place"),
            total=Decimal(f["total"]) if f.get("total") else None, importer_name=f.get("importer_name"),
            importer_nif=f.get("importer_nif"), supplier_name=f.get("supplier_name"), lines=lines,
        )

    transport = tuple(
        stage1.TransportDate(TRANSPORT_TYPES[d.doc_type], d.doc_type, date.fromisoformat(_fields(d)["on_board_date"]))
        for d in docs if d.doc_type in TRANSPORT_TYPES and _fields(d).get("on_board_date")
    )
    dom = db.scalar(select(Domiciliation).where(Domiciliation.operation_id == op.id))
    fs = db.scalar(select(FinancialStatement).where(FinancialStatement.company_id == company.id, FinancialStatement.status == "approved")
                   .order_by(FinancialStatement.fiscal_year.desc()).limit(1))
    encours = tuple(stage1.Encours(e.bank, e.as_of, Decimal(e.amount))
                    for e in db.scalars(select(BankEncours).where(BankEncours.company_id == company.id)).all())

    return stage1.Stage1Input(
        as_of=as_of, category=op.category, company_name=company.name, company_nif=company.nif, supplier_name=op.supplier_name,
        required_documents=tuple(profile.required_documents) if profile else (),
        present_documents=tuple(sorted({d.doc_type for d in docs})),
        proforma=proforma, domiciliation_date=dom.domiciled_on if dom else None, transport_dates=transport,
        net_equity=Decimal(fs.net_equity) if fs else None, share_capital=Decimal(fs.share_capital) if fs else None,
        declared_banks=tuple(op.declared_banks or ()), encours=encours,
    )


def run(db: Session, op: Operation, as_of: date, actor: str) -> CheckRun:
    inp = build_input(db, op, as_of)
    results = stage1.evaluate(inp)
    cr = CheckRun(operation_id=op.id, stage="1", pack=stage1.PACK, pack_version=stage1.VERSION, input_hash=input_hash(inp), as_of=as_of)
    for i, r in enumerate(results):
        cr.findings.append(Finding(position=i, rule=r.rule, outcome=r.outcome.value, severity=r.severity.value, message=r.message,
                                   evidence=[e.__dict__ for e in r.evidence]))
    db.add(cr)
    op.state = "stage1_review"
    db.flush()
    audit.record(db, actor, "stage1.run", "operation", op.id, {"check_run": cr.id, "input_hash": cr.input_hash, "version": cr.pack_version})
    return cr


LABELS = {
    "R-S1-001": "Chronologie : domiciliation avant toute mise à bord",
    "R-S1-002": "Dossier complet selon le profil de la banque",
    "R-S1-010": "Actif net au moins égal au capital social",
    "R-S1-011": "Encours toutes banques au plus égaux à l'actif net",
    "R-S1-012": "Relevés d'encours de toutes les banques déclarées",
    "R-S1-030": "Fournisseur et importateur conformes",
    "R-S1-031": "Lignes et total du proforma",
    "R-S1-032": "Devise et Incoterm",
    "R-S1-033": "Dates du proforma",
}


def readiness(cr: CheckRun) -> dict:
    """Bank Readiness Report (FR-103): PASS / FAIL / NEEDS INPUT per condition, advisory only (CON-009)."""
    rows = [{"rule": f.rule, "condition": LABELS.get(f.rule, f.rule), "result": f.outcome, "severity": f.severity,
             "message": f.message, "evidence": f.evidence} for f in cr.findings]
    dossier_rows = [r for r in rows if r["rule"] != "R-S1-001"]
    blocking_open = [r for r in dossier_rows if r["result"] != "pass" and r["severity"] in ("blocking", "high")]
    chrono = next((r for r in rows if r["rule"] == "R-S1-001"), None)
    if blocking_open:
        rec = "Ne pas déposer : " + "; ".join(r["condition"].lower() for r in blocking_open) + "."
        verdict = "not_ready"
    elif chrono and chrono["result"] == "fail":
        rec = "Dossier bancaire en ordre, mais un document de transport est daté avant la domiciliation."
        verdict = "hold"
    else:
        rec = "Dossier déposable après votre approbation et votre signature. La décision appartient à la banque."
        verdict = "ready"
    return {"check_run_id": cr.id, "pack": cr.pack, "pack_version": cr.pack_version, "input_hash": cr.input_hash,
            "as_of": cr.as_of.isoformat(), "verdict": verdict, "recommendation": rec, "rows": rows, "advisory": True}


def draft_directive(db: Session, op: Operation, cr: CheckRun, actor: str) -> SupplierDirective:
    chrono = next(f for f in cr.findings if f.rule == "R-S1-001")
    go = chrono.outcome == "pass"
    if go:
        subject = f"Feu vert pour l'embarquement, {op.reference}"
        body = "Bonjour, la domiciliation bancaire est faite. Vous pouvez embarquer la marchandise. Merci de dater le document de transport au jour réel de mise à bord."
    else:
        subject = f"NE PAS EMBARQUER, {op.reference}"
        body = f"Bonjour, merci de ne pas embarquer pour le moment. Motif : {chrono.message}"
    d = SupplierDirective(operation_id=op.id, check_run_id=cr.id, kind="cleared_to_ship" if go else "do_not_ship_yet", subject=subject, body=body)
    db.add(d)
    db.flush()
    audit.record(db, actor, "directive.draft", "supplier_directive", d.id, {"kind": d.kind})
    return d


def approve_directive(db: Session, d: SupplierDirective, actor: str) -> SupplierDirective:
    if d.status != "draft":
        raise HTTPException(409, "Cette consigne n'est plus un brouillon.")
    if d.kind == "cleared_to_ship":
        cr = db.get(CheckRun, d.check_run_id)
        if any(f.outcome != "pass" and f.severity == Severity.BLOCKING.value for f in cr.findings):
            raise HTTPException(409, "Feu vert impossible : un contrôle bloquant est encore ouvert.")
    d.status, d.approved_by, d.approved_at = "approved", actor, datetime.now(timezone.utc)
    audit.record(db, actor, "directive.approve", "supplier_directive", d.id, {"kind": d.kind})
    return d


def mark_sent(db: Session, d: SupplierDirective, actor: str) -> SupplierDirective:
    if d.status != "approved" or not d.approved_by:
        raise HTTPException(409, "Envoi refusé : la consigne doit d'abord être approuvée.")
    d.status = "sent"
    op = db.get(Operation, d.operation_id)
    op.state = "cleared_to_ship" if d.kind == "cleared_to_ship" else "hold"
    audit.record(db, actor, "directive.send", "supplier_directive", d.id, {"kind": d.kind})
    return d

