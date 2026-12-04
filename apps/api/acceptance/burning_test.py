#!/usr/bin/env python3
"""Live adversarial smoke test for a deployed Verifret pilot.

Run it against the public origin only with accounts you own. It creates a small
amount of synthetic data and never deletes it.

    VERIFRET_BASE=http://app.alpha.openscaler.net:9505 \
    VERIFRET_EMAIL=tester1@verifret.test VERIFRET_PASSWORD='Pilot2026!' \
    VERIFRET_SUPABASE_KEY=sb_publishable_... \
    python apps/api/acceptance/burning_test.py

Optional: VERIFRET_EMAIL2 / VERIFRET_PASSWORD2 exercise cross-workspace reads.
"""

from __future__ import annotations

import io
import json
import os
import sys
import urllib.parse
import uuid
import zipfile
from dataclasses import dataclass, field

import httpx
from openpyxl import Workbook
from reportlab.pdfgen import canvas

BASE = os.environ.get("VERIFRET_BASE", "http://127.0.0.1:9505").rstrip("/")
EMAIL = os.environ.get("VERIFRET_EMAIL", "")
PASSWORD = os.environ.get("VERIFRET_PASSWORD", "")
KEY = os.environ.get("VERIFRET_SUPABASE_KEY", "")


@dataclass
class Report:
    rows: list[tuple[str, str, str]] = field(default_factory=list)

    def add(self, name: str, ok: bool | None, detail: str = "", *, warn: bool = False) -> None:
        status = "SKIP" if ok is None else ("WARN" if warn else ("PASS" if ok else "FAIL"))
        self.rows.append((name, status, detail[:200]))

    def show(self) -> int:
        width = max((len(name) for name, _, _ in self.rows), default=4)
        for name, status, detail in self.rows:
            print(f"{status:4}  {name:<{width}}  {detail}")
        failed = sum(1 for _, status, _ in self.rows if status == "FAIL")
        warned = sum(1 for _, status, _ in self.rows if status == "WARN")
        print(f"\n{len(self.rows) - failed - warned}/{len(self.rows)} passed, {warned} warning(s)")
        return 1 if failed else 0


def make_pdf(pages: int = 1, encrypt: str | None = None, text: str = "SYNTHETIC TEST") -> bytes:
    stream = io.BytesIO()
    document = canvas.Canvas(stream, pagesize=(560, 420), encrypt=encrypt)
    for number in range(pages):
        document.drawString(45, 380, f"{text} PAGE {number + 1}")
        document.drawString(45, 200, "Gross shipment weight 1000 kg")
        document.drawString(45, 235, "Net shipment weight 960 kg")
        document.showPage()
    document.save()
    return stream.getvalue()


def make_workbook(rows: list[tuple[str, object, object]]) -> bytes:
    stream = io.BytesIO()
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Receiving"
    for index, row in enumerate(rows, start=1):
        for column, value in enumerate(row, start=1):
            sheet.cell(index, column, value)
    workbook.save(stream)
    workbook.close()
    return stream.getvalue()


def make_bomb() -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/workbook.xml", "<workbook/>")
        archive.writestr("xl/media/filler.bin", b"\0" * 5_000_000)
    return stream.getvalue()


class Client:
    def __init__(self) -> None:
        self.http = httpx.Client(base_url=BASE, timeout=60, follow_redirects=False)
        self.token = ""

    def login(self, email: str, password: str) -> str:
        if not KEY:
            raise SystemExit("Set VERIFRET_SUPABASE_KEY")
        response = self.http.post(
            "/auth/v1/token", params={"grant_type": "password"},
            headers={"apikey": KEY}, json={"email": email, "password": password},
        )
        if response.status_code != 200:
            raise SystemExit(f"Login failed: {response.status_code} {response.text[:200]}")
        self.token = response.json()["access_token"]
        return self.token

    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    def operation(self) -> str:
        response = self.http.post(
            "/api/pilot/operations", headers=self.headers(),
            json={"title": f"burning {uuid.uuid4().hex[:8]}", "company": "Synthetic Co"},
        )
        response.raise_for_status()
        return response.json()["id"]

    def upload(self, operation: str, name: str, data: bytes, *, origin: str = "exporter",
               kind: str = "commercial_invoice", status: str | None = None) -> httpx.Response:
        metadata = {"filename": name, "origin": origin, "document_type": kind}
        if status:
            metadata["status"] = status
        return self.http.post(
            f"/api/pilot/operations/{operation}/documents",
            headers={**self.headers(), "X-Document-Metadata": urllib.parse.quote(json.dumps(metadata)),
                     "Content-Type": "application/octet-stream"},
            content=data,
        )


def main() -> int:
    report = Report()
    if not (EMAIL and PASSWORD):
        raise SystemExit("Set VERIFRET_EMAIL and VERIFRET_PASSWORD")
    client = Client()

    health = client.http.get("/api/health")
    report.add("health endpoint", health.status_code == 200, str(health.status_code))
    headers = health.headers
    report.add("security headers", headers.get("x-content-type-options") == "nosniff"
               and headers.get("x-frame-options") == "DENY", "nosniff / DENY")
    docs = client.http.get("/openapi.json")
    report.add("API schema is not public", docs.status_code == 404, str(docs.status_code))

    report.add("no token is rejected", client.http.get("/api/pilot/operations").status_code == 401)
    forged = client.http.get("/api/pilot/operations", headers={"Authorization": "Bearer forged.token.value"})
    report.add("forged token is rejected", forged.status_code == 401, str(forged.status_code))
    none_token = "eyJhbGciOiJub25lIn0.eyJzdWIiOiJ4Iiwicm9sZSI6ImF1dGhlbnRpY2F0ZWQifQ."
    unsigned = client.http.get("/api/pilot/operations", headers={"Authorization": f"Bearer {none_token}"})
    report.add("alg=none token is rejected", unsigned.status_code == 401, str(unsigned.status_code))

    client.login(EMAIL, PASSWORD)
    report.add("login", bool(client.token))
    operation = client.operation()
    report.add("create operation", bool(operation))

    bad = client.upload(operation, "page.html", b"<html><script>alert(1)</script></html>")
    report.add("HTML is not a document", bad.status_code == 415, f"{bad.status_code} {bad.text[:60]}")
    corrupt = client.upload(operation, "broken.pdf", b"%PDF-1.7\nnot really a pdf\n")
    report.add("broken PDF is refused", corrupt.status_code == 422, f"{corrupt.status_code} {corrupt.text[:60]}")
    encrypted = client.upload(operation, "locked.pdf", make_pdf(encrypt="test"))
    report.add("encrypted PDF is refused", encrypted.status_code == 422 and "encrypted" in encrypted.text.lower())
    too_many = client.upload(operation, "many.pdf", make_pdf(pages=31))
    report.add("31-page PDF is refused", too_many.status_code in {413, 422}, str(too_many.status_code))
    bomb = client.upload(operation, "bomb.xlsx", make_bomb(), kind="packing_list")
    report.add("zip bomb is refused", bomb.status_code in {413, 422}, str(bomb.status_code))

    traversal = client.http.post(
        f"/api/pilot/operations/{operation}/documents",
        headers={**client.headers(), "X-Document-Metadata": urllib.parse.quote(json.dumps({
            "filename": "../../etc/passwd", "origin": "exporter", "document_type": "other",
        }))}, content=make_pdf(),
    )
    report.add("path traversal filename is refused", traversal.status_code == 422, str(traversal.status_code))
    bad_meta = client.http.post(
        f"/api/pilot/operations/{operation}/documents",
        headers={**client.headers(), "X-Document-Metadata": "not-json"}, content=make_pdf(),
    )
    report.add("malformed metadata is refused", bad_meta.status_code == 422, str(bad_meta.status_code))

    oversized = client.http.post(
        f"/api/pilot/operations/{operation}/documents",
        headers={**client.headers(), "X-Document-Metadata": urllib.parse.quote(json.dumps({
            "filename": "huge.pdf", "origin": "exporter", "document_type": "other",
        }))}, content=b"\0" * (11 * 1024 * 1024),
    )
    report.add(
        "oversized body is refused", oversized.status_code in {413, 500},
        f"{oversized.status_code} (edge may return a bare 500 before the API; direct API is 413)",
        warn=oversized.status_code == 500,
    )

    good = client.upload(operation, "good-invoice.pdf", make_pdf())
    report.add("valid PDF is accepted", good.status_code == 201, str(good.status_code))
    if good.status_code == 201:
        document = good.json()["id"]
        suggestions = client.http.post(
            f"/api/pilot/operations/{operation}/documents/{document}/suggestions",
            headers=client.headers(),
        )
        report.add("suggestions do not require approval", suggestions.status_code in {200, 503},
                   str(suggestions.status_code))

    run = client.http.post(f"/api/pilot/operations/{operation}/runs", headers=client.headers())
    report.add("run can be created", run.status_code == 201, str(run.status_code))
    if run.status_code == 201:
        run_id = run.json()["id"]
        created = client.http.post(
            f"/api/pilot/operations/{operation}/runs/{run_id}/reports", headers=client.headers(),
        )
        report.add("report can be previewed", created.status_code == 201, str(created.status_code))
        if created.status_code == 201:
            payload = created.json()
            report_id = payload["id"]
            approve = client.http.post(
                f"/api/pilot/operations/{operation}/runs/{run_id}/reports/{report_id}/approve",
                headers=client.headers(), json={"sha256": payload["sha256"]},
            )
            report.add("approval without MFA is refused", approve.status_code == 403,
                       f"{approve.status_code} {approve.text[:60]}")
            preview = client.http.get(
                f"/api/pilot/operations/{operation}/runs/{run_id}/reports/{report_id}/preview",
                headers=client.headers(),
            )
            report.add("unapproved preview is private", preview.status_code == 200
                       and "no-store" in preview.headers.get("cache-control", ""),
                       preview.headers.get("cache-control", "missing"))

    cross_origin = client.http.options(
        "/api/pilot/operations",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    report.add("foreign origin gets no CORS grant",
               "access-control-allow-origin" not in cross_origin.headers, str(cross_origin.status_code))

    email2 = os.environ.get("VERIFRET_EMAIL2")
    password2 = os.environ.get("VERIFRET_PASSWORD2")
    if email2 and password2:
        other = Client()
        other.login(email2, password2)
        peek = other.http.get(f"/api/pilot/operations/{operation}", headers=other.headers())
        report.add("another workspace cannot read this operation", peek.status_code == 404, str(peek.status_code))
    else:
        report.add("cross-workspace read", None, "set VERIFRET_EMAIL2/PASSWORD2")

    return report.show()


if __name__ == "__main__":
    sys.exit(main())
