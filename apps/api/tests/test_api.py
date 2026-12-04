"""End to end: the demo's Stage 1 story, through the real API, on a throw-away SQLite database."""
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app import db as dbmod
from app.config import settings
from app.db import Base, make_engine
from app.main import create_app

app = create_app(legacy=True)

ACTOR = {"X-Actor": "amine@atlas.example"}


@pytest.fixture()
def client(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path}/test.db")
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override():
        s = TestSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[dbmod.get_db] = override
    settings.storage_dir = tmp_path / "storage"
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def upload(c, op_id, doc_type, name, fields=None):
    r = c.post(f"/api/operations/{op_id}/documents", data={"doc_type": doc_type}, files={"file": (name, b"%PDF-1.4 synthetic " + name.encode(), "application/pdf")}, headers=ACTOR)
    assert r.status_code == 201, r.text
    doc = r.json()
    if fields:
        r = c.put(f"/api/documents/{doc['id']}/fields", json={"fields": [{"name": k, "value": v} for k, v in fields.items()]}, headers=ACTOR)
        assert r.status_code == 200, r.text
    return doc


def test_stage1_story(client):
    c = client
    org = c.post("/api/organizations", json={"name": "Atlas (synthétique)"}).json()
    co = c.post("/api/companies", json={"org_id": org["id"], "name": "SARL Atlas Équipement", "nif": "000216099012345"}, headers=ACTOR).json()
    c.post(f"/api/companies/{co['id']}/financial-statements", json={"fiscal_year": 2025, "net_equity": "62400000", "share_capital": "20000000"}, headers=ACTOR)
    c.post(f"/api/companies/{co['id']}/encours", json={"bank": "Banque A", "as_of": "2026-02-28", "amount": "41300000"}, headers=ACTOR)
    prof = c.post("/api/bank-profiles", json={"org_id": org["id"], "bank_name": "Banque A", "category": "resale_as_is", "required_documents": ["proforma", "rc", "balance_sheet", "encours_statement"]}).json()
    op = c.post("/api/operations", json={"org_id": org["id"], "company_id": co["id"], "reference": "IMP-2026-0142", "title": "Articles ménagers inox",
                                         "category": "resale_as_is", "supplier_name": "Ningbo Steelware Co., Ltd", "declared_banks": ["Banque A", "Banque B"],
                                         "bank_profile_id": prof["id"]}, headers=ACTOR).json()

    lines = [{"description": "Casseroles", "quantity": 1200, "unit_price": "12.50"}, {"description": "Poêles", "quantity": 800, "unit_price": "16.25"},
             {"description": "Cocottes", "quantity": 400, "unit_price": "31.00"}, {"description": "Ustensiles", "quantity": 1000, "unit_price": "9.60"}]
    upload(c, op["id"], "proforma", "proforma.pdf", {"number": "NSW-2026-118", "issued_on": "2026-03-02", "valid_until": "2026-04-02", "currency": "EUR",
                                                    "incoterm": "FOB", "named_place": "Ningbo", "total": "50000.00", "importer_name": "SARL Atlas Équipement",
                                                    "importer_nif": "000216099012345", "supplier_name": "Ningbo Steelware Co., Ltd", "lines": json.dumps(lines)})
    upload(c, op["id"], "rc", "rc.pdf")
    upload(c, op["id"], "balance_sheet", "bilan_2025.pdf")

    # 1. one bank statement missing: not ready
    run = c.post(f"/api/operations/{op['id']}/checks/stage1?as_of=2026-03-10", headers=ACTOR).json()
    rep = c.get(f"/api/operations/{op['id']}/readiness").json()
    assert rep["verdict"] == "not_ready" and rep["advisory"] is True
    rows = {r["rule"]: r for r in rep["rows"]}
    assert rows["R-S1-002"]["result"] == "needs_input" and rows["R-S1-011"]["result"] == "needs_input"

    # 2. the missing statement arrives: ready, ratio 94.4 %
    c.post(f"/api/companies/{co['id']}/encours", json={"bank": "Banque B", "as_of": "2026-02-27", "amount": "17600000"}, headers=ACTOR)
    upload(c, op["id"], "encours_statement", "encours_B.pdf")
    c.post(f"/api/operations/{op['id']}/checks/stage1?as_of=2026-03-10", headers=ACTOR)
    rep = c.get(f"/api/operations/{op['id']}/readiness").json()
    assert rep["verdict"] == "ready", rep
    assert "94.4 %" in {r["rule"]: r for r in rep["rows"]}["R-S1-011"]["message"]

    # 3. domiciled on 14/03, draft B/L dated 12/03: chronology lock blocks; a green light cannot be approved
    c.put(f"/api/operations/{op['id']}/domiciliation", json={"bank": "Banque A", "reference": "16-0045-2026-0312", "domiciled_on": "2026-03-14"}, headers=ACTOR)
    bl = upload(c, op["id"], "bl", "bl_draft.pdf", {"on_board_date": "2026-03-12"})
    c.post(f"/api/operations/{op['id']}/checks/stage1?as_of=2026-03-15", headers=ACTOR)
    assert c.get(f"/api/operations/{op['id']}/readiness").json()["verdict"] == "hold"
    d = c.post(f"/api/operations/{op['id']}/directive", headers=ACTOR).json()
    assert d["kind"] == "do_not_ship_yet" and d["status"] == "draft"
    assert c.post(f"/api/directives/{d['id']}/send", headers=ACTOR).status_code == 409  # not approved yet
    assert c.post(f"/api/directives/{d['id']}/approve").status_code == 401  # no identified person
    assert c.post(f"/api/directives/{d['id']}/approve", headers=ACTOR).json()["status"] == "approved"
    assert c.post(f"/api/directives/{d['id']}/send", headers=ACTOR).json()["status"] == "sent"
    assert c.get(f"/api/operations/{op['id']}").json()["state"] == "hold"

    # 4. corrected B/L dated 18/03: cleared to ship after approval
    c.put(f"/api/documents/{bl['id']}/fields", json={"fields": [{"name": "on_board_date", "value": "2026-03-18"}]}, headers=ACTOR)
    c.post(f"/api/operations/{op['id']}/checks/stage1?as_of=2026-03-19", headers=ACTOR)
    d2 = c.post(f"/api/operations/{op['id']}/directive", headers=ACTOR).json()
    assert d2["kind"] == "cleared_to_ship"
    c.post(f"/api/directives/{d2['id']}/approve", headers=ACTOR)
    c.post(f"/api/directives/{d2['id']}/send", headers=ACTOR)
    assert c.get(f"/api/operations/{op['id']}").json()["state"] == "cleared_to_ship"

    # 5. the audit chain is intact
    v = c.get("/api/audit/verify").json()
    assert v["valid"] is True and v["rows"] > 10


def test_upload_rejects_unknown_format(client):
    c = client
    org = c.post("/api/organizations", json={"name": "X"}).json()
    co = c.post("/api/companies", json={"org_id": org["id"], "name": "X", "nif": "000216099012345"}).json()
    op = c.post("/api/operations", json={"org_id": org["id"], "company_id": co["id"], "reference": "R1", "title": "t", "category": "equipment", "supplier_name": "S"}).json()
    r = c.post(f"/api/operations/{op['id']}/documents", data={"doc_type": "proforma"}, files={"file": ("x.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 415


def test_micro_workspace_cannot_hold_a_company(client):
    org = client.post("/api/organizations", json={"name": "Yasmine B.", "kind": "micro_importer"}).json()
    r = client.post("/api/companies", json={"org_id": org["id"], "name": "Y", "nif": "000216099012345"})
    assert r.status_code == 422


def test_micro_check_endpoint(client):
    body = {"card_valid_until": "2030-05-11", "activity_code": "080101", "authorisation_valid_until": "2027-02-10", "cnas": True, "bea_account": True,
            "trip_start": "2026-12-08", "trip_end": "2026-12-12", "trips_in_month": 1,
            "goods": [{"name": "Robes", "quantity": 120, "value_dzd": "606800", "payment": "bea_card", "category": "textile"},
                      {"name": "Crème", "quantity": 200, "value_dzd": "90200", "payment": "bea_card", "category": "pharmaceutical"}]}
    r = client.post("/api/micro/check", json=body).json()
    assert "R-M-005" in r["blocking_open"] and "R-M-008" in r["blocking_open"]
    assert r["taxes"]["duty"] == "34850"
