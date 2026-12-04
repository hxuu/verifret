"""Drive the real Verifret application and collect the authenticated API responses."""
import json
import re
from pathlib import Path
from secrets import token_urlsafe

from playwright.sync_api import Page, Response, expect

from .provision import Invitation


def expect_api(response: Response, status: int):
    assert response.status == status, f"{response.request.method} returned {response.status}, expected {status}"
    return response.json()


def accept_invite(page: Page, invitation: Invitation):
    password = token_urlsafe(20) + "Aa9!"
    page.goto(invitation.link)
    page.get_by_label("Password", exact=True).fill(password)
    page.get_by_role("button", name="Set password", exact=True).click()
    page.get_by_role("button", name="Sign out", exact=True).click()
    page.get_by_label("Email", exact=True).fill(invitation.address)
    page.get_by_label("Password", exact=True).fill(password)
    with page.expect_response(
        lambda response: response.url.endswith("/api/pilot/operations")
        and response.request.method == "GET"
    ) as pending:
        page.get_by_role("button", name="Sign in", exact=True).click()
    response = pending.value
    expect_api(response, 200)
    return response.request.all_headers()["authorization"]


def create_operation(page: Page, title: str):
    page.get_by_label("Operation name").fill(title)
    page.get_by_label("Company").fill("Verifret Synthetic Imports")
    with page.expect_response(
        lambda response: response.url.endswith("/api/pilot/operations")
        and response.request.method == "POST"
    ) as pending:
        page.get_by_role("button", name="Create operation").click()
    result = expect_api(pending.value, 201)
    return result["id"]


def upload_document(
    page: Page,
    operation: str,
    path: Path,
    origin: str,
    document_type: str,
    status: str | None = None,
    replacer: dict | None = None,
):
    if replacer:
        select_document(page, replacer)
        page.get_by_role("button", name="Replace document", exact=True).click()
    else:
        page.locator("select[name=origin]").select_option(origin)
        page.locator("select[name=document_type]").select_option(document_type)
    if status:
        page.locator("select[name=status]").select_option(status)
    page.get_by_label("Document file").set_input_files(path)
    with page.expect_response(
        lambda response: response.url.endswith(f"/api/pilot/operations/{operation}/documents")
        and response.request.method == "POST"
    ) as pending:
        page.get_by_role("button", name="Upload document").click()
    response = pending.value
    assert response.status == 201, f"Upload returned HTTP {response.status}"
    expect(page.get_by_text(path.name, exact=True).first).to_be_visible()
    listing = page.request.get(
        response.url, headers={"Authorization": response.request.all_headers()["authorization"]},
    )
    assert listing.ok, f"Document listing returned HTTP {listing.status}"
    return next(document for document in listing.json() if document["filename"] == path.name)
