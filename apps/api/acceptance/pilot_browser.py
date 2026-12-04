"""Opt-in acceptance tests against a running disposable Verifret Supabase stack."""
import json
import os

import pytest
from playwright.sync_api import expect, sync_playwright

from .browser_helpers import (
    accept_invite, acknowledge, confirm_field, create_operation, run_verification, save_equation, upload_document,
)
from .corpus import equation_documents, generate
from .equation_journey import assert_gross_chain, book_cell, gross_equation, net_equation, pdf_region, workbook_fields
from .fixtures import native_invoice, scanned_fixture
from .isolation import verify_operations, verify_original, verify_row_policy
from .pilot_api import PilotAPI
from .provision import provision
from .replay import SIGNATURE_REGION, STAMP_REGION, UPLOADS, measure
from .report_assertions import approve_report, assert_report_bytes, preview_report
from .unsupported_cases import invalid_uploads

pytestmark = pytest.mark.skipif(
    os.getenv("VERIFRET_PILOT_ACCEPTANCE") != "1",
    reason="Enable the disposable Supabase pilot acceptance environment first",
)


@pytest.fixture(scope="module")
def stack():
    return {
        "web": os.environ["VERIFRET_ACCEPTANCE_WEB"],
        "api": os.environ["VERIFRET_ACCEPTANCE_API"],
        "supabase": os.environ["VERIFRET_ACCEPTANCE_SUPABASE"],
        "key": os.environ["VERIFRET_ACCEPTANCE_SUPABASE_KEY"],
        "service": os.environ["VERIFRET_ACCEPTANCE_SERVICE_KEY"],
        "postgres": os.environ["VERIFRET_ACCEPTANCE_POSTGRES"],
    }


@pytest.fixture(scope="module")
def chromium():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("VERIFRET_ACCEPTANCE_CHROMIUM"))
        yield browser
        browser.close()


@pytest.fixture(scope="module")
def reviewers(stack, chromium):
    accounts = [
        provision(stack["supabase"], stack["service"], stack["postgres"], stack["web"])
        for _ in range(2)
    ]
    contexts = [chromium.new_context() for _ in accounts]
    try:
        sessions = []
        for context, account in zip(contexts, accounts, strict=True):
            page = context.new_page()
            sessions.append((page, accept_invite(page, account), account))
        yield tuple(sessions)
    finally:
        for context in contexts:
            context.close()


def test_invited_reviewers_only_see_their_own_operations_and_originals(stack, reviewers, tmp_path):
    first, second = reviewers
    page, token, account = first
    other_page, other_token, other_account = second
    expect(page.get_by_text("Use synthetic documents only.", exact=False)).to_be_visible()
    expect(page.get_by_text("PDF, XLSX, JPEG, and PNG", exact=False)).to_be_visible()
    operation = create_operation(page, "Synthetic FREIGHT-GREEN-LEAF-19")
    create_operation(other_page, "Synthetic FREIGHT-ORANGE-LEAF-62")
    invoice = native_invoice(tmp_path)
    document = upload_document(page, operation, invoice, "exporter", "commercial_invoice")
    page.get_by_text("Native page text", exact=True).click()
    expect(page.get_by_text("FACTURE COMMERCIALE", exact=False).last).to_be_visible()
    expect(other_page.get_by_text("Synthetic FREIGHT-GREEN-LEAF-19", exact=True)).to_have_count(0)
    verify_operations(stack["api"], token, other_token, operation, document["id"], invoice)
    verify_row_policy(stack["postgres"], other_account.reviewer_id, operation, account.workspace_id)
    verify_original(
        stack["supabase"], stack["key"], token, other_token, account.workspace_id, operation, document["id"],
        invoice.read_bytes(),
    )


def test_unusable_uploads_have_actionable_reasons_and_leave_the_operation_open(stack, reviewers, tmp_path):
    page, token, _ = reviewers[0]
    operation = create_operation(page, "Synthetic format limits")
    with PilotAPI(stack["api"], token) as api:
        for path, status, reason in invalid_uploads(tmp_path):
            result = api.upload(operation, path, "exporter", "commercial_invoice", expected=status)
            assert result["detail"] == reason
        assert api.call("GET", f"operations/{operation}/documents").json() == []
    assert upload_document(page, operation, native_invoice(tmp_path), "exporter", "commercial_invoice")


def test_scanned_document_has_safe_preview_and_no_native_text(reviewers, tmp_path):
    page, _, _ = reviewers[0]
    operation = create_operation(page, "Synthetic scanned packing list")
    document = upload_document(page, operation, scanned_fixture(tmp_path), "exporter", "packing_list", "final")
    assert document["preview"]["pdf"]["pages"][0]["text"] == ""
    expect(page.get_by_role("img", name="Preview page 1", exact=True)).to_be_visible()


def test_reviewer_links_document_equations_and_rechecks_a_replacement(stack, reviewers, tmp_path):
    page, authorization, _ = reviewers[0]
    operation = create_operation(page, "Synthetic chained reconciliation")
    fixtures = equation_documents(tmp_path)
    invoice = upload_document(page, operation, fixtures["invoice"], "exporter", "commercial_invoice")
    worksheet = upload_document(page, operation, fixtures["worksheet"], "importer", "other")
    gross_source = pdf_region([38, 94, 250, 116])
    confirm_field(page, operation, invoice, "gross_weight", gross_source, "1040", "kg")

    def confirm_workbook(document, component):
        for field, cell, value, scope in workbook_fields(component):
            confirm_field(page, operation, document, field, book_cell(cell), value, "kg", scope)
        save_equation(page, operation, document, net_equation(document))

    confirm_workbook(worksheet, 460)
    save_equation(page, operation, invoice, gross_equation(invoice, worksheet))
    prior = run_verification(page, operation)
    assert_gross_chain(prior, invoice, worksheet, "fail")
    prior_artifact, prior_report, _, prior_preview = preview_report(page, operation, prior)
    _, prior_download = approve_report(page, prior_report, enroll=True)
    assert_report_bytes(prior_preview, prior_download, (
        "gross-definition", "net-definition", "receiving.xlsx", "Receiving totals", "B5", worksheet["id"],
    ))

    revised = upload_document(
        page, operation, fixtures["replacement"], "importer", "other", replacer=worksheet,
    )
    assert revised["series_id"] == worksheet["series_id"] and revised["version"] == 2
    incomplete = run_verification(page, operation)
    gross_key = f"equation:{invoice['series_id']}:gross-definition"
    assert next(item["status"] for item in incomplete["findings"] if item["key"] == gross_key) == "needs_input"
    confirm_workbook(revised, 500)
    current = run_verification(page, operation)
    assert_gross_chain(current, invoice, revised, "pass")
    current_artifact, _, approval_token, _ = preview_report(page, operation, current)
    assert current_artifact["id"] != prior_artifact["id"]
    old_download = page.request.get(f"{prior_report}/download", headers={"Authorization": approval_token})
    assert old_download.ok and old_download.body() == prior_download

    with PilotAPI(stack["api"], authorization) as api:
        historic = api.call("GET", f"operations/{operation}/runs/{prior['id']}").json()
    assert prior == historic
    _, other_authorization, _ = reviewers[1]
    with PilotAPI(stack["api"], other_authorization) as other:
        for path in (
            f"operations/{operation}/documents/{invoice['id']}/fields",
            f"operations/{operation}/documents/{worksheet['id']}/equations",
            f"operations/{operation}/runs/{prior['id']}",
        ):
            other.call("GET", path, 404)
        other.call("POST", f"operations/{operation}/runs", 404)


def test_invited_review_records_marks_and_chronology_across_versions(stack, reviewers, tmp_path):
    page, authorization, _ = reviewers[1]
    operation = create_operation(page, "Synthetic invite-to-report")
    case = next(generate(tmp_path))
    visual = upload_document(page, operation, case.documents["visual"], *UPLOADS["visual"])
    confirm_field(page, operation, visual, "stamp_present", {"box": STAMP_REGION}, "present")
    confirm_field(page, operation, visual, "signature_present", {"box": SIGNATURE_REGION}, "absent")
    standalone = run_verification(page, operation)
    mark_key = f"checklist:{visual['id']}:signature_present"
    assert next(finding["status"] for finding in standalone["findings"] if finding["key"] == mark_key) == "fail"
    acknowledgment = "Signature area is blank. Keep reviewing the synthetic shipment."
    acknowledge(page, "Signer signature or facsimile", acknowledgment, visual["filename"])
    with PilotAPI(stack["api"], authorization) as api:
        stored = api.call("GET", f"operations/{operation}/runs/{standalone['id']}").json()
        assert next(finding["status"] for finding in stored["findings"] if finding["key"] == mark_key) == "fail"
        reasons = api.call("GET", f"operations/{operation}/runs/{standalone['id']}/acknowledgments").json()
        assert reasons[0]["reason"] == acknowledgment

    documents = {
        key: upload_document(page, operation, case.documents[key], *UPLOADS[key])
        for key in ("invoice", "worksheet", "domiciliation", "draft")
    }
    for source in case.sources:
        if source.document in documents:
            confirm_field(
                page, operation, documents[source.document], source.field, source.location, source.value, source.unit,
            )
    blocked = run_verification(page, operation)
    results = {finding["key"]: finding for finding in blocked["findings"]}
    assert results["gross_matches_net_packaging"]["status"] == "pass"
    assert results["chronology_lock"]["status"] == "fail" and results["chronology_lock"]["blocking"]
    assert {item["document_id"] for item in results["chronology_lock"]["evidence"]} == {
        documents["domiciliation"]["id"], documents["draft"]["id"],
    }

    acknowledge(page, "Signer signature or facsimile", acknowledgment, visual["filename"])
    artifact, report_url, aal1, preview = preview_report(page, operation, blocked)
    forbidden = page.request.post(
        f"{report_url}/approve", headers={"Authorization": aal1}, data={"sha256": artifact["sha256"]},
    )
    assert forbidden.status == 403
    other_page, other_token, _ = reviewers[0]
    for route in ("preview", "download"):
        assert other_page.request.get(f"{report_url}/{route}", headers={"Authorization": other_token}).status == 404
    aal2, approved = approve_report(page, report_url, enroll=True)
    assert_report_bytes(preview, approved, (
        "Chronology lock", "shipment hold", documents["draft"]["filename"], acknowledgment, "1.0.0-synthetic",
    ))

    corrected_draft = upload_document(
        page, operation, case.documents["corrected_draft"], *UPLOADS["draft"], replacer=documents["draft"],
    )
    corrected_source = next(source for source in case.sources if source.document == "corrected_draft")
    confirm_field(
        page, operation, corrected_draft, corrected_source.field, corrected_source.location, corrected_source.value,
    )
    corrected = run_verification(page, operation)
    result = next(finding for finding in corrected["findings"] if finding["key"] == "chronology_lock")
    assert result["status"] == "pass"
    assert any(item["document_id"] == corrected_draft["id"] and item["document_version"] == 2 for item in result["evidence"])
    with PilotAPI(stack["api"], authorization) as api:
        historic = api.call("GET", f"operations/{operation}/runs/{blocked['id']}").json()
    assert historic == blocked
    corrected_artifact, corrected_url, _, corrected_preview = preview_report(page, operation, corrected)
    assert corrected_artifact["id"] != artifact["id"]
    _, corrected_pdf = approve_report(page, corrected_url)
    assert_report_bytes(corrected_preview, corrected_pdf, ("Chronology lock", corrected_draft["filename"]))
    original = page.request.get(f"{report_url}/download", headers={"Authorization": aal2})
    assert original.ok and original.body() == approved


def test_thirty_operation_corpus_has_no_false_passes(stack, reviewers, tmp_path):
    _, authorization, _ = reviewers[0]
    cases = list(generate(tmp_path))
    assert len(cases) == 30
    assert len({case.family for case in cases if case.held_out}) == 2
    with PilotAPI(stack["api"], authorization) as api:
        summary = measure(
            api, cases, "chronology_lock", lambda document: f"checklist:{document['id']}:signature_present",
        )
    print(json.dumps(summary, indent=2))
    assert summary["operations"] == 30
    assert summary["linked_expected_sources"][0] == summary["linked_expected_sources"][1]
    assert summary["false_passes"] == 0
    assert summary["other_outcome_mismatches"] == []
