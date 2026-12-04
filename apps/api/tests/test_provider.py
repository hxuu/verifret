import json
import os

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.main import create_app
from app.pilot.auth import PilotSession, get_pilot_session
from app.pilot.models import PilotBase
from app.pilot.provider import load_record


@pytest.fixture
def reviewer(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    monkeypatch.setattr(settings, "extraction_key", "")
    monkeypatch.setattr(settings, "llm_allow_private_http", True)
    monkeypatch.setattr(settings, "llm_backend", "stub")
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
        execution_options={"schema_translate_map": {"verification": None}},
    )
    PilotBase.metadata.create_all(engine)
    app = create_app()
    workspace, reviewer_id = "11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222"

    def session():
        with Session(engine, expire_on_commit=False) as db, db.begin():
            yield PilotSession(reviewer_id, workspace, "aal1", db, "test-token")

    app.dependency_overrides[get_pilot_session] = session
    with TestClient(app) as client:
        yield client, workspace, tmp_path
    engine.dispose()


def test_provider_defaults_to_the_server(reviewer):
    client, _, _ = reviewer
    body = client.get("/api/pilot/provider").json()
    assert body["backend"] == "inherit"
    assert body["source"] == "server"
    assert body["effective_backend"] == "stub"
    assert body["configured"] is False


def test_openai_key_is_encrypted_and_redacted(reviewer):
    client, workspace, tmp_path = reviewer
    response = client.put("/api/pilot/provider", json={
        "backend": "openai",
        "model": "my-model",
        "base_url": "http://127.0.0.1:9999/v1",
        "api_key": "sk-test-abcd1234",
    })
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["backend"] == "openai"
    assert body["configured"] is True
    assert body["hint"] == "••••1234"
    assert "sk-test" not in json.dumps(body)

    path = tmp_path / "providers" / f"{workspace}.json"
    stored = path.read_text(encoding="utf-8")
    assert "sk-test-abcd1234" not in stored
    assert os.stat(path).st_mode & 0o777 == 0o600
    assert load_record(workspace)["hint"] == "••••1234"

    assert client.get("/api/pilot/provider").json()["model"] == "my-model"


def test_codex_auth_file_is_validated(reviewer):
    client, _, _ = reviewer
    bad = client.put("/api/pilot/provider", json={"backend": "codex", "auth_json": "not json"})
    assert bad.status_code == 422

    auth = json.dumps({"tokens": {"access_token": "a", "refresh_token": "r", "account_id": "acct-999888"}})
    good = client.put("/api/pilot/provider", json={
        "backend": "codex", "model": "gpt-6.2-sol", "auth_json": auth,
    })
    assert good.status_code == 200, good.text
    assert good.json()["hint"].endswith("999888")
    assert "acct-999888" not in json.dumps({**good.json(), "hint": ""})


def test_clear_returns_to_the_server_default(reviewer):
    client, _, _ = reviewer
    client.put("/api/pilot/provider", json={"backend": "stub"})
    assert client.get("/api/pilot/provider").json()["backend"] == "stub"
    cleared = client.delete("/api/pilot/provider")
    assert cleared.status_code == 200
    assert cleared.json()["backend"] == "inherit"


def test_stub_reader_can_be_tested_without_network(reviewer):
    client, _, _ = reviewer
    response = client.post("/api/pilot/provider/test", json={"backend": "stub"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["backend"] == "stub"
    assert {item["field"] for item in body["suggestions"]} >= {"gross_weight", "net_weight"}


def test_plain_http_is_refused_for_a_public_host(reviewer, monkeypatch):
    client, _, _ = reviewer
    monkeypatch.setattr(settings, "llm_allow_private_http", False)
    response = client.put("/api/pilot/provider", json={
        "backend": "openai", "base_url": "http://api.example.com/v1", "api_key": "key",
    })
    assert response.status_code == 422
    assert "https" in response.json()["detail"]


def test_openai_compatible_backend_uses_the_schema(monkeypatch):
    from app.pilot import llm

    monkeypatch.setattr(settings, "llm_allow_private_http", True)
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        answer = {"fields": [{
            "field": "gross_weight", "value": "1000", "unit": "kg", "quote": "Gross shipment weight 1000 kg",
            "page": 1, "sheet": None, "cell": None, "confidence": 0.9,
        }]}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(answer)}}]})

    real = httpx.Client

    def client(**kwargs):
        kwargs.pop("transport", None)
        return real(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(llm.httpx, "Client", client)
    result = llm.test_provider(llm.Provider(
        backend="openai", model="small-model", base_url="http://127.0.0.1:9999/v1",
        api_key="secret",
    ))
    assert seen["url"].endswith("/v1/chat/completions")
    assert seen["body"]["model"] == "small-model"
    assert seen["body"]["response_format"]["type"] == "json_schema"
    assert result.model == "small-model"
    assert result.suggestions[0].field == "gross_weight"
    assert result.suggestions[0].value == "1000"
