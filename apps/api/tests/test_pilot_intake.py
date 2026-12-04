from fastapi.testclient import TestClient

from app.main import app


def test_pilot_does_not_accept_caller_selected_identity():
    with TestClient(app) as client:
        assert client.get("/api/pilot/operations", headers={"X-Actor": "reviewer@example.com"}).status_code == 401
        assert client.get("/api/operations", headers={"X-Actor": "reviewer@example.com"}).status_code == 404


def test_document_intake_requires_a_session():
    with TestClient(app) as client:
        response = client.post(
            "/api/pilot/operations/e824286c-6e4d-4826-8369-8580f0d0830e/documents",
            content=b"not a document",
        )
        assert response.status_code == 401
