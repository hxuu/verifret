"""Organizations, companies, bank profiles, operations, documents, domiciliation."""
import hashlib
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, schemas
from ..config import settings
from ..db import get_db
from ..models import (BankEncours, BankProfile, Company, Document, Domiciliation, ExtractedField, FinancialStatement,
                      Operation, Organization)

router = APIRouter()
MAX_UPLOAD = 25 * 1024 * 1024
ALLOWED_EXT = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".xlsx", ".xls", ".csv", ".docx", ".eml", ".msg"}


def actor_of(x_actor: str | None = Header(default=None)) -> str:
    """Until Supabase Auth is wired (increment 3), the caller names itself in the X-Actor header."""
    return x_actor or "anonymous"


def get_or_404(db: Session, model, id_: str):
    obj = db.get(model, id_)
    if obj is None:
        raise HTTPException(404, f"{model.__name__} {id_} introuvable")
    return obj


@router.post("/organizations", response_model=schemas.OrganizationOut, status_code=201)
def create_org(body: schemas.OrganizationIn, db: Session = Depends(get_db)):
    o = Organization(**body.model_dump())
    db.add(o); db.commit()
    return o


@router.post("/companies", response_model=schemas.CompanyOut, status_code=201)
def create_company(body: schemas.CompanyIn, db: Session = Depends(get_db), actor: str = Depends(actor_of)):
    org = get_or_404(db, Organization, body.org_id)
    if org.kind == "micro_importer":
        raise HTTPException(422, "Un espace micro-importateur ne peut pas contenir de société (DR-017).")
    c = Company(**body.model_dump())
    db.add(c); db.flush()
    audit.record(db, actor, "company.create", "company", c.id)
    db.commit()
    return c


@router.post("/companies/{company_id}/financial-statements", status_code=201)
def add_statement(company_id: str, body: schemas.FinancialStatementIn, db: Session = Depends(get_db), actor: str = Depends(actor_of)):
    get_or_404(db, Company, company_id)
    fs = FinancialStatement(company_id=company_id, **body.model_dump())
    db.add(fs); db.flush()
    audit.record(db, actor, "financial_statement.add", "company", company_id, {"fiscal_year": body.fiscal_year})
    db.commit()
    return {"id": fs.id}


@router.post("/companies/{company_id}/encours", status_code=201)
def add_encours(company_id: str, body: schemas.EncoursIn, db: Session = Depends(get_db), actor: str = Depends(actor_of)):
    get_or_404(db, Company, company_id)
    e = BankEncours(company_id=company_id, **body.model_dump())
    db.add(e); db.flush()
    audit.record(db, actor, "encours.add", "company", company_id, {"bank": body.bank})
    db.commit()
    return {"id": e.id}


@router.post("/bank-profiles", response_model=schemas.BankProfileOut, status_code=201)
def create_profile(body: schemas.BankProfileIn, db: Session = Depends(get_db)):
    p = BankProfile(**body.model_dump())
    db.add(p); db.commit()
    return p


@router.get("/bank-profiles", response_model=list[schemas.BankProfileOut])
def list_profiles(org_id: str, db: Session = Depends(get_db)):
    return db.scalars(select(BankProfile).where(BankProfile.org_id == org_id)).all()


@router.post("/operations", response_model=schemas.OperationOut, status_code=201)
def create_operation(body: schemas.OperationIn, db: Session = Depends(get_db), actor: str = Depends(actor_of)):
    company = get_or_404(db, Company, body.company_id)
    if company.org_id != body.org_id:
        raise HTTPException(403, "Cette société n'appartient pas à l'organisation.")
    op = Operation(**body.model_dump())
    db.add(op); db.flush()
    audit.record(db, actor, "operation.create", "operation", op.id, {"reference": op.reference})
    db.commit()
    return op


@router.get("/operations", response_model=list[schemas.OperationOut])
def list_operations(org_id: str, db: Session = Depends(get_db)):
    return db.scalars(select(Operation).where(Operation.org_id == org_id).order_by(Operation.created_at.desc())).all()


@router.get("/operations/{op_id}", response_model=schemas.OperationOut)
def get_operation(op_id: str, db: Session = Depends(get_db)):
    return get_or_404(db, Operation, op_id)


@router.post("/operations/{op_id}/documents", response_model=schemas.DocumentOut, status_code=201)
async def upload_document(op_id: str, doc_type: str = Form(...), file: UploadFile = File(...),
                          db: Session = Depends(get_db), actor: str = Depends(actor_of)):
    op = get_or_404(db, Operation, op_id)
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(415, f"Format {ext or 'inconnu'} non pris en charge.")
    data = await file.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Fichier trop volumineux (25 Mo au plus).")
    digest = hashlib.sha256(data).hexdigest()
    folder = settings.storage_dir / op.org_id / op.id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{digest}{ext}"  # content-addressed: the same file is stored once
    if not path.exists():
        path.write_bytes(data)
    doc = Document(operation_id=op.id, doc_type=doc_type, filename=file.filename or path.name, sha256=digest, size=len(data), storage_path=str(path))
    db.add(doc); db.flush()
    audit.record(db, actor, "document.upload", "document", doc.id, {"sha256": digest, "doc_type": doc_type})
    db.commit()
    return doc


@router.put("/documents/{doc_id}/fields", response_model=schemas.DocumentOut)
def set_fields(doc_id: str, body: schemas.FieldsIn, db: Session = Depends(get_db), actor: str = Depends(actor_of)):
    """Values typed or corrected by a person. The extraction pipeline (increment 2) writes the same table as 'unverified'."""
    doc = get_or_404(db, Document, doc_id)
    existing = {f.name: f for f in doc.fields}
    for f in body.fields:
        if f.name in existing:
            existing[f.name].value, existing[f.name].page, existing[f.name].status = f.value, f.page, "confirmed"
        else:
            doc.fields.append(ExtractedField(name=f.name, value=f.value, page=f.page, status="confirmed"))
    audit.record(db, actor, "fields.confirm", "document", doc.id, {"names": [f.name for f in body.fields]})
    db.commit()
    db.refresh(doc)
    return doc


@router.put("/operations/{op_id}/domiciliation", status_code=200)
def set_domiciliation(op_id: str, body: schemas.DomiciliationIn, db: Session = Depends(get_db), actor: str = Depends(actor_of)):
    op = get_or_404(db, Operation, op_id)
    dom = db.scalar(select(Domiciliation).where(Domiciliation.operation_id == op.id))
    if dom is None:
        dom = Domiciliation(operation_id=op.id, **body.model_dump())
        db.add(dom)
    else:
        dom.bank, dom.reference, dom.domiciled_on = body.bank, body.reference, body.domiciled_on
    op.state = "domiciled"
    db.flush()
    audit.record(db, actor, "domiciliation.record", "operation", op.id, {"reference": body.reference, "date": body.domiciled_on.isoformat()})
    db.commit()
    return {"operation_id": op.id, "state": op.state}
