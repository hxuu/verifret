import io
import json
from urllib.parse import quote
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.pilot import accounts, llm, storage
from app.pilot.auth import PilotSession, get_pilot_session
from app.pilot.models import PilotBase, PilotProfile, PilotWorkspace
from app.pilot.redactions import PLACEHOLDER, redact


@pytest.fixture
def world(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
        execution_options={"schema_translate_map": {"verification": None}},
    )
    PilotBase.metadata.create_all(engine)
    people = {}
    for name, role in (("admin", "admin"), ("alice", "reviewer"), ("bob", "reviewer")):
        user, workspace = str(uuid4()), str(uuid4())
        people[name] = {"user": user, "workspace": workspace, "role": role}
        with Session(engine) as db, db.begin():
            db.add(PilotWorkspace(id=workspace, reviewer_id=user))
            db.add(PilotProfile(user_id=user, email=f"{name}@example.com", role=role))
    current = {"who": "admin"}
    app = create_app()
    objects = {}

    def session():
        who = people[current["who"]]
        with Session(engine, expire_on_commit=False) as db, db.begin():
            profile = db.get(PilotProfile, who["user"])
            if profile.status != "active":
                raise HTTPException(403, "This account is suspended. Contact your administrator.")
            yield PilotSession(who["user"], who["workspace"], "aal1", db, "t", role=profile.role, email=profile.email)

    def object_storage(request):
        path = request.url.path.replace("/authenticated/", "/")
        if request.method == "POST":
            objects[path] = request.content
            return httpx.Response(200)
        return httpx.Response(200, content=objects[path])

    app.dependency_overrides[get_pilot_session] = session
    monkeypatch.setattr(storage, "supabase_client", lambda _: httpx.Client(
        base_url="https://storage.example", transport=httpx.MockTransport(object_storage),
    ))
    calls = []

    def fake_gotrue(method, path, **kwargs):
        calls.append((method, path, kwargs))
        if path in {"/auth/v1/admin/users", "/auth/v1/invite"} and method == "POST":
            user = str(uuid4())
            with Session(engine) as db, db.begin():  # what the auth.users trigger does
                db.add(PilotWorkspace(id=str(uuid4()), reviewer_id=user))
                db.add(PilotProfile(user_id=user, email=kwargs["json"]["email"]))
            return httpx.Response(200, json={"id": user})
        return httpx.Response(200, json={})

    monkeypatch.setattr(accounts, "_gotrue", fake_gotrue)
    with TestClient(app) as client:
        yield client, people, current, calls
    engine.dispose()


def as_(current, who):
    current["who"] = who


def test_account_read_and_update(world):
    client, people, current, _ = world
    as_(current, "alice")
    body = client.get("/api/account").json()
    assert body["email"] == "alice@example.com" and body["role"] == "reviewer" and not body["admin_tools"]
    updated = client.put("/api/account", json={"full_name": "Alice Martin", "company": "Atlas"}).json()
    assert updated["full_name"] == "Alice Martin" and updated["company"] == "Atlas"
    assert client.put("/api/account", json={}).status_code == 422
    assert client.put("/api/account", json={"role": "admin"}).status_code == 422


def test_reviewers_cannot_use_the_admin_console(world):
    client, people, current, _ = world
    as_(current, "alice")
    assert client.get("/api/admin/accounts").status_code == 403
    assert client.put(f"/api/admin/accounts/{people['alice']['user']}", json={"role": "admin"}).status_code == 403


def test_admin_manages_roles_and_access(world):
    client, people, current, calls = world
    listed = client.get("/api/admin/accounts").json()
    assert {item["email"] for item in listed} == {"admin@example.com", "alice@example.com", "bob@example.com"}
    assert next(item for item in listed if item["email"] == "admin@example.com")["is_self"]

    alice = people["alice"]["user"]
    promoted = client.put(f"/api/admin/accounts/{alice}", json={"role": "admin", "full_name": "Alice"}).json()
    assert promoted["role"] == "admin" and promoted["full_name"] == "Alice"
    suspended = client.put(f"/api/admin/accounts/{people['bob']['user']}", json={"status": "suspended"})
    assert suspended.status_code == 200 and suspended.json()["status"] == "suspended"

    as_(current, "bob")
    assert client.get("/api/account").status_code == 403

    # Self changes are refused even with another admin present.
    as_(current, "admin")
    assert client.put(f"/api/admin/accounts/{people['admin']['user']}", json={"role": "reviewer"}).status_code == 409
    # Alice demotes the original admin; she is now the last one and cannot be removed.
    as_(current, "alice")
    assert client.put(f"/api/admin/accounts/{people['admin']['user']}", json={"role": "reviewer"}).status_code == 200
    as_(current, "admin")
    assert client.get("/api/admin/accounts").status_code == 403


def test_last_admin_is_protected(world):
    client, people, current, _ = world
    assert client.delete("/api/account").status_code == 409
    assert client.put(f"/api/admin/accounts/{people['admin']['user']}", json={"status": "suspended"}).status_code == 409


def test_admin_creates_invites_and_deletes(world):
    client, people, current, calls = world
    created = client.post("/api/admin/accounts", json={
        "email": "New@Example.com", "full_name": "New", "company": "Co", "role": "admin", "password": "a-long-password",
    })
    assert created.status_code == 201, created.text
    assert created.json()["role"] == "admin" and created.json()["email"] == "new@example.com"
    invited = client.post("/api/admin/accounts", json={"email": "invitee@example.com"})
    assert invited.status_code == 201 and calls[-1][1] == "/auth/v1/invite"
    assert client.post("/api/admin/accounts", json={"email": "not-an-email"}).status_code == 422

    bob = people["bob"]["user"]
    assert client.delete(f"/api/admin/accounts/{bob}").status_code == 204
    assert calls[-1] == ("DELETE", f"/auth/v1/admin/users/{bob}", {})

    as_(current, "alice")
    client.post("/api/pilot/operations", json={"title": "File", "company": "Co"})
    as_(current, "admin")
    assert client.delete(f"/api/admin/accounts/{people['alice']['user']}").status_code == 409
    assert client.delete(f"/api/admin/accounts/{people['admin']['user']}").status_code == 409


def test_operations_can_be_renamed_archived_and_restored(world):
    client, _, _, _ = world
    operation = client.post("/api/pilot/operations", json={"title": "Old", "company": "Co"}).json()
    path = f"/api/pilot/operations/{operation['id']}"
    renamed = client.put(path, json={"title": "New name"}).json()
    assert renamed["title"] == "New name" and renamed["company"] == "Co"
    archived = client.post(f"{path}/archive").json()
    assert archived["archived_at"]
    assert client.put(path, json={"title": "x"}).status_code == 409
    assert client.post(f"{path}/runs").status_code == 409
    assert client.post(f"{path}/restore").json()["archived_at"] is None
    assert client.post(f"{path}/runs").status_code == 201


def workbook_bytes():
    book = Workbook()
    book.active.title = "Totals"
    book.active.append(["Gross weight", 100])
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def test_documents_can_be_archived_and_restored(world):
    client, _, _, _ = world
    operation = client.post("/api/pilot/operations", json={"title": "File", "company": "Co"}).json()
    path = f"/api/pilot/operations/{operation['id']}"
    document = client.post(f"{path}/documents", content=workbook_bytes(), headers={
        "Content-Type": "application/octet-stream",
        "X-Document-Metadata": quote(json.dumps({
            "filename": "list.xlsx", "origin": "importer", "document_type": "packing_list",
        })),
    })
    assert document.status_code == 201, document.text
    document = document.json()
    archived = client.post(f"{path}/documents/{document['id']}/archive").json()
    assert archived[0]["archived_at"]
    assert client.get(f"{path}/inputs").json()["documents"] == []
    evidence = client.post(f"{path}/documents/{document['id']}/fields", json={
        "field": "gross_weight", "source": {"format": "xlsx", "sheet": "Totals", "cell": "B1"},
        "value": "100", "unit": "kg", "scope": "shipment", "status": "confirmed",
    })
    assert evidence.status_code == 409
    client.post(f"{path}/documents/{document['id']}/restore")
    assert len(client.get(f"{path}/inputs").json()["documents"]) == 1


def test_sensitive_terms_crud_and_isolation(world):
    client, _, current, _ = world
    added = client.post("/api/pilot/redactions", json={"terms": ["Atlas SARL", "atlas sarl", "  Bank  of  Oran "]})
    assert added.status_code == 201
    assert [item["term"] for item in added.json()] == ["Atlas SARL", "Bank of Oran"]
    assert client.post("/api/pilot/redactions", json={"terms": ["ATLAS SARL"]}).json() == []
    terms = client.get("/api/pilot/redactions").json()
    assert len(terms) == 2
    bank = next(item for item in terms if item["term"] == "Bank of Oran")
    assert client.put(f"/api/pilot/redactions/{bank['id']}", json={"term": "atlas sarl"}).status_code == 409
    assert client.put(f"/api/pilot/redactions/{bank['id']}", json={"term": "Banque d'Oran"}).json()["term"] == "Banque d'Oran"
    preview = client.post("/api/pilot/redactions/preview", json={"text": "Paid by ATLAS  sarl via Banque d'Oran."}).json()
    assert preview == {"text": f"Paid by {PLACEHOLDER} via {PLACEHOLDER}.", "replacements": 2}

    as_(current, "alice")
    assert client.get("/api/pilot/redactions").json() == []
    assert client.delete(f"/api/pilot/redactions/{bank['id']}").status_code == 404
    as_(current, "admin")
    assert client.delete(f"/api/pilot/redactions/{bank['id']}").status_code == 204
    assert client.delete("/api/pilot/redactions").status_code == 204
    assert client.get("/api/pilot/redactions").json() == []


def test_redaction_respects_word_boundaries():
    assert redact("VISA paid to SA Holding", ["SA"]) == (f"VISA paid to {PLACEHOLDER} Holding", 1)
    assert redact("nothing here", []) == ("nothing here", 0)


def test_external_reader_never_sees_redacted_terms(monkeypatch):
    seen = {}

    def fake_openai(text, provider):
        seen["text"] = text
        return [{"field": "gross_weight", "value": "1000", "unit": "kg", "quote": "Gross shipment weight 1000 kg",
                 "page": 1, "sheet": None, "cell": None, "confidence": 0.9}]

    monkeypatch.setattr(llm, "_run_openai", fake_openai)
    monkeypatch.setattr(llm, "_cache_path", lambda key: __import__("pathlib").Path("/nonexistent/dir") / key)
    preview = {"format": "pdf", "pdf": {"pages": [{
        "page": 1, "text": "Shipper Atlas SARL\nGross shipment weight 1000 kg", "text_truncated": False,
        "width": 500, "height": 500,
    }]}}
    result = llm.suggest_fields(preview, None, llm.Provider(backend="openai", model="m"), redactions=("Atlas SARL",))
    assert "Atlas" not in seen["text"] and PLACEHOLDER in seen["text"]
    assert result.redacted == 1
    assert [item.value for item in result.suggestions] == ["1000"]
