from hashlib import sha256

import pymupdf
from playwright.sync_api import expect

from .totp import current_totp


def extracted_report(data: bytes) -> str:
    with pymupdf.open(stream=data, filetype="pdf") as report:
        return "\n".join(page.get_text() for page in report)


def assert_report_bytes(preview, download, fragments):
    assert preview == download
    content = " ".join(extracted_report(download).split())
    for fragment in fragments:
        assert fragment.casefold() in content.casefold()


def preview_report(page, operation, run):
    path = f"/operations/{operation}/runs/{run['id']}/reports"
    with page.expect_response(
        lambda response: response.request.method == "POST" and response.url.endswith(path)
    ) as pending:
        page.get_by_role("button", name="Preview verification report", exact=True).click()
    response = pending.value
    assert response.status == 201
    artifact = response.json()
    expect(page.locator('iframe[title="Verification report PDF preview"]')).to_be_visible()
    base = f"{response.url}/{artifact['id']}"
    token = response.request.all_headers()["authorization"]
    preview = page.request.get(f"{base}/preview", headers={"Authorization": token})
    assert preview.ok
    assert sha256(preview.body()).hexdigest() == artifact["sha256"]
    assert page.request.get(f"{base}/download", headers={"Authorization": token}).status == 409
    return artifact, base, token, preview.body()


def approve_report(page, base, *, enroll=False):
    if enroll:
        page.get_by_role("button", name="Set up MFA", exact=True).click()
        secret = page.get_by_label("Authenticator setup key", exact=True).inner_text()
        page.get_by_role("textbox", name="Authenticator code", exact=True).fill(current_totp(secret))
        page.get_by_role("button", name="Verify MFA", exact=True).click()
    with page.expect_response(
        lambda response: response.request.method == "POST" and response.url == f"{base}/approve"
    ) as pending:
        page.get_by_role("button", name="Approve report", exact=True).click()
    response = pending.value
    assert response.ok, f"Approval returned HTTP {response.status}"
    approval = response.json()
    assert approval["approval"]["reviewer_id"]
    assert approval["approval"]["approved_at"]
    with page.expect_download() as pending_download:
        page.get_by_role("button", name="Download approved PDF", exact=True).click()
    return response.request.all_headers()["authorization"], pending_download.value.path().read_bytes()
