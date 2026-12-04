"""Stage 1 checks, readiness report, supplier directives, micro-import checks, audit verification."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, schemas
from ..db import get_db
from ..models import CheckRun, Operation, SupplierDirective
from ..rules import micro
from ..services import stage1 as svc
from .core import actor_of, get_or_404

router = APIRouter()


@router.post("/operations/{op_id}/checks/stage1", response_model=schemas.CheckRunOut, status_code=201)
def run_stage1(op_id: str, as_of: date | None = None, db: Session = Depends(get_db), actor: str = Depends(actor_of)):
    op = get_or_404(db, Operation, op_id)
    cr = svc.run(db, op, as_of or date.today(), actor)
    db.commit()
    db.refresh(cr)
    return cr


def _latest_run(db: Session, op_id: str) -> CheckRun:
    cr = db.scalar(select(CheckRun).where(CheckRun.operation_id == op_id, CheckRun.stage == "1").order_by(CheckRun.created_at.desc()).limit(1))
    if cr is None:
        raise HTTPException(404, "Aucun contrôle de l'étape 1 n'a encore été lancé.")
    return cr


@router.get("/operations/{op_id}/readiness")
def readiness(op_id: str, db: Session = Depends(get_db)):
    get_or_404(db, Operation, op_id)
    return svc.readiness(_latest_run(db, op_id))


@router.post("/operations/{op_id}/directive", response_model=schemas.DirectiveOut, status_code=201)
def draft_directive(op_id: str, db: Session = Depends(get_db), actor: str = Depends(actor_of)):
    op = get_or_404(db, Operation, op_id)
    d = svc.draft_directive(db, op, _latest_run(db, op_id), actor)
    db.commit()
    return d


@router.post("/directives/{d_id}/approve", response_model=schemas.DirectiveOut)
def approve(d_id: str, db: Session = Depends(get_db), actor: str = Depends(actor_of)):
    if actor == "anonymous":
        raise HTTPException(401, "Une approbation doit être faite par une personne identifiée.")
    d = svc.approve_directive(db, get_or_404(db, SupplierDirective, d_id), actor)
    db.commit()
    return d


@router.post("/directives/{d_id}/send", response_model=schemas.DirectiveOut)
def send(d_id: str, db: Session = Depends(get_db), actor: str = Depends(actor_of)):
    """Marks the directive as sent. Real email delivery comes with the outbound-mail increment; nothing leaves the server here."""
    d = svc.mark_sent(db, get_or_404(db, SupplierDirective, d_id), actor)
    db.commit()
    return d


@router.post("/micro/check")
def micro_check(body: schemas.MicroCheckIn):
    """Stateless micro-import check: rules R-M-001 to R-M-008 and the duty/IFU computation (R-M-011)."""
    inp = micro.MicroInput(
        card_valid_until=body.card_valid_until, activity_code=body.activity_code, authorisation_valid_until=body.authorisation_valid_until,
        cnas=body.cnas, bea_account=body.bea_account, trip_start=body.trip_start, trip_end=body.trip_end, trips_in_month=body.trips_in_month,
        goods=tuple(micro.Good(**g.model_dump()) for g in body.goods), declared_at=body.declared_at, entry_on=body.entry_on,
    )
    results = micro.evaluate(inp)
    return {
        "pack": micro.PACK, "pack_version": micro.VERSION,
        "results": [{"rule": r.rule, "outcome": r.outcome.value, "severity": r.severity.value, "message": r.message,
                     "evidence": [e.__dict__ for e in r.evidence]} for r in results],
        "taxes": {k: str(v) for k, v in micro.taxes(inp).items()},
        "blocking_open": [r.rule for r in results if r.is_blocking_open],
    }


@router.get("/audit/verify")
def verify_audit(db: Session = Depends(get_db)):
    ok, n = audit.verify(db)
    return {"valid": ok, ("rows" if ok else "broken_at"): n}
