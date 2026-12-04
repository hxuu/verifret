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
    form = page.locator("form").filter(has=page.get_by_role("button", name="Upload document", exact=True))
    if replacer:
        select_document(page, replacer)
        page.get_by_role("button", name="Replace document", exact=True).click()
    else:
        page.locator("select[name=origin]").select_option(origin)
        page.locator("select[name=document_type]").select_option(document_type)
    if status:
        form.locator("select[name=status]").select_option(status)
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


def select_document(page: Page, document: dict):
    page.get_by_role("button", name=document["filename"], exact=False).first.click()


def field_form(page: Page):
    return page.locator("form").filter(has=page.get_by_role("button", name="Save field", exact=True))


def select_source(form, source, page: Page):
    if "cell" in source:
        page.get_by_role("button", name=f"Select {source['cell']}", exact=True).click()
        return
    if "page" in source:
        page.get_by_role("combobox", name="Page", exact=True).last.select_option(str(source["page"]))
    for name, coordinate in zip(("Left", "Top", "Right", "Bottom"), source["box"], strict=True):
        form.get_by_label(name, exact=True).fill(str(coordinate))


def confirm_field(
    page: Page, operation: str, document: dict, field: str, source: dict,
    value: str, unit: str | None = None, scope: str = "shipment",
):
    select_document(page, document)
    form = field_form(page)
    form.get_by_role("combobox", name=re.compile("^Field")).select_option(field)
    form.get_by_label("Scope", exact=True).fill(scope)
    select_source(form, source, page)
    value_control = form.get_by_label(re.compile("^Value"))
    if value_control.evaluate("(element) => element.tagName") == "SELECT":
        value_control.select_option(value)
    else:
        value_control.fill(value)
    if unit:
        unit_control = form.get_by_label("Unit", exact=True)
        if unit_control.evaluate("(element) => element.tagName") == "SELECT":
            unit_control.select_option(unit)
        else:
            unit_control.fill(unit)
    form.locator("select[name=status]").select_option("confirmed")
    with page.expect_response(
        lambda response: response.url.endswith(f"/api/pilot/operations/{operation}/documents/{document['id']}/fields")
        and response.request.method == "POST"
    ) as pending:
        form.get_by_role("button", name="Save field", exact=True).click()
    response = pending.value
    assert response.status == 201, f"Evidence save returned HTTP {response.status}"
    return next(
        item for item in authenticated_get(page, response)
        if item["field"] == field and item["scope"] == scope and item["entered_value"] == value
    )


def authenticated_get(page: Page, response: Response, suffix: str = ""):
    listing = page.request.get(
        response.url + suffix, headers={"Authorization": response.request.all_headers()["authorization"]},
    )
    assert listing.ok, f"Read returned HTTP {listing.status}"
    return listing.json()


def run_verification(page: Page, operation: str):
    with page.expect_response(
        lambda response: response.url.endswith(f"/api/pilot/operations/{operation}/runs")
        and response.request.method == "POST"
    ) as pending:
        page.get_by_role("button", name="Run verification", exact=True).click()
    response = pending.value
    assert response.status == 201, f"Verification returned HTTP {response.status}"
    run_id = authenticated_get(page, response)[0]["id"]
    return authenticated_get(page, response, f"/{run_id}")


def save_equation(page: Page, operation: str, document: dict, equation: dict):
    select_document(page, document)
    page.get_by_role("button", name="Document equation", exact=True).click()
    form = page.get_by_role("form", name="Document equation form")
    select_source(form, equation["source"], page)
    form.locator("input[name=key]").fill(equation["key"])
    form.get_by_label("Equation text", exact=True).fill(equation["expression"])
    form.get_by_role("combobox", name=re.compile("^Arithmetic")).select_option(equation["operation"])
    for name, target in (
        ("declared", equation["declared"]),
        *((f"input-{index}", target) for index, target in enumerate(equation["inputs"], start=1)),
    ):
        form.locator(f"select[name={name}]").select_option(json.dumps(target, separators=(",", ":")))
    form.locator("select[name=status]").select_option("confirmed")
    with page.expect_response(
        lambda response: response.url.endswith(f"/api/pilot/operations/{operation}/documents/{document['id']}/equations")
        and response.request.method == "POST"
    ) as pending:
        form.get_by_role("button", name="Save equation", exact=True).click()
    response = pending.value
    assert response.status == 201, f"Equation save returned HTTP {response.status}"
    return next(item for item in authenticated_get(page, response) if item["key"] == equation["key"])


def acknowledge(page: Page, finding_title: str, reason: str, filename: str):
    article = page.get_by_role("article").filter(
        has=page.get_by_role("heading", name=finding_title, exact=True),
    ).filter(has_text=filename)
    article.get_by_text("Acknowledge finding", exact=True).click()
    article.get_by_role("textbox", name="Reason").fill(reason)
    with page.expect_response(
        lambda response: response.request.method == "POST" and response.url.endswith("/acknowledgments")
    ) as pending:
        article.get_by_role("button", name="Record acknowledgment", exact=True).click()
    assert pending.value.status == 201
    expect(article.get_by_text(reason, exact=False)).to_be_visible()
