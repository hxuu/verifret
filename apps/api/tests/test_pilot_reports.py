from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256

import pypdfium2

from app.pilot.auth import get_pilot_session
from tests.test_pilot_review import field, reviewer, upload, workbook


def test_approval_downloads_the_exact_reviewed_pdf_with_open_findings(reviewer):
    client, operation = reviewer
    bank = upload(client, operation, workbook("2026-11-10"), "importer", "bank.xlsx",
                  document_type="domiciliation")
    draft = upload(client, operation, workbook("2026-11-10"), "exporter", "draft.xlsx",
                   document_type="bill_of_lading", status="draft")
    field(client, operation, bank, "domiciliation_date", "A1", "2026-11-10", unit=None)
    draft_date = field(client, operation, draft, "transport_issue_date", "A1", "2026-11-10", unit=None)
    run = client.post(f"{operation}/runs").json()
    run_path = f"{operation}/runs/{run['id']}"
    acknowledgment = client.post(f"{run_path}/acknowledgments", json={
        "finding_key": "chronology_lock", "reason": "Export review may continue while shipment is on hold.",
    })
    assert acknowledgment.status_code == 201

    response = client.post(f"{run_path}/reports")
    assert response.status_code == 201, response.text
    report = response.json()
    path = f"{run_path}/reports/{report['id']}"
    preview = client.get(f"{path}/preview")
    digest = sha256(preview.content).hexdigest()
    assert preview.headers["cache-control"] == "private, no-store"
    assert report["sha256"] == digest
    assert client.get(f"{path}/download").status_code == 409
    assert client.post(f"{path}/approve", json={"sha256": digest}).status_code == 403
    assert report_text(preview.content, "Shipment hold", "draft.xlsx", draft_date["id"],
                       "Export review may continue")

    use_verified_session(client)
    assert client.post(f"{path}/approve", json={"sha256": "0" * 64}).status_code == 409
    approval = client.post(f"{path}/approve", json={"sha256": digest}).json()["approval"]
    assert approval["approved_at"] and approval["reviewer_id"] == run["reviewer_id"]
    download = client.get(f"{path}/download")
    assert download.status_code == 200
    assert download.content == preview.content
    assert download.headers["content-disposition"].startswith("attachment")


def use_verified_session(client):
    session_provider = contextmanager(client.app.dependency_overrides[get_pilot_session])

    def verified_session():
        with session_provider() as session:
            yield replace(session, assurance="aal2")

    client.app.dependency_overrides[get_pilot_session] = verified_session


def report_text(content, *required):
    with pypdfium2.PdfDocument(content) as pdf:
        text = " ".join(page.get_textpage().get_text_range() for page in pdf)
    return all(value in " ".join(text.split()) for value in required)


def test_acknowledgment_and_new_run_each_leave_earlier_approved_bytes_intact(reviewer):
    client, operation = reviewer
    use_verified_session(client)
    initial_run = client.post(f"{operation}/runs").json()
    path = f"{operation}/runs/{initial_run['id']}"
    earlier_report = client.post(f"{path}/reports").json()
    earlier = f"{path}/reports/{earlier_report['id']}"
    original_pdf = client.get(f"{earlier}/preview").content
    assert client.post(f"{earlier}/approve", json={"sha256": earlier_report["sha256"]}).status_code == 200
    assert client.post(f"{path}/reports").json()["id"] == earlier_report["id"]

    assert client.post(f"{path}/acknowledgments", json={
        "finding_key": "chronology_lock", "reason": "Awaiting synthetic draft bill of lading.",
    }).status_code == 201
    acknowledged = client.post(f"{path}/reports").json()
    assert acknowledged["id"] != earlier_report["id"]
    assert acknowledged["approval"] is None
    assert report_text(client.get(f"{path}/reports/{acknowledged['id']}/preview").content,
                       "Awaiting synthetic draft bill of lading.")
    assert client.get(f"{earlier}/download").content == original_pdf

    new_run = client.post(f"{operation}/runs").json()
    fresh_report = client.post(f"{operation}/runs/{new_run['id']}/reports").json()
    assert fresh_report["approval"] is None
    assert fresh_report["id"] not in {acknowledged["id"], earlier_report["id"]}
    assert len(client.get(f"{path}/reports").json()) == 2
