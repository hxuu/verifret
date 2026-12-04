"""Opt-in acceptance tests against a running disposable Verifret Supabase stack."""
import os

import pytest
from playwright.sync_api import expect, sync_playwright

from .browser_helpers import accept_invite, create_operation, upload_document
from .fixtures import native_invoice, scanned_fixture
from .isolation import verify_operations, verify_original, verify_row_policy
from .pilot_api import PilotAPI
from .provision import provision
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
