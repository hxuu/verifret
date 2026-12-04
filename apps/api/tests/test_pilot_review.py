import io
import json
from urllib.parse import quote
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.pilot import storage
from app.pilot.auth import PilotSession, get_pilot_session
from app.pilot.models import PilotBase


@pytest.fixture
def reviewer(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
        execution_options={"schema_translate_map": {"verification": None}},
    )
    PilotBase.metadata.create_all(engine)
    app = create_app()
    workspace, reviewer_id = str(uuid4()), str(uuid4())
    objects = {}

    def session():
        with Session(engine, expire_on_commit=False) as db, db.begin():
            yield PilotSession(reviewer_id, workspace, "aal1", db, "test-token")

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
    with TestClient(app) as client:
        operation = client.post("/api/pilot/operations", json={
            "title": "Synthetic sea-import operation", "company": "Test Company",
        }).json()
        yield client, f"/api/pilot/operations/{operation['id']}"
    engine.dispose()


def workbook(*values):
    book = Workbook()
    book.active.title = "Totals"
    for value in values:
        book.active.append([value])
    result = io.BytesIO()
    book.save(result)
    book.close()
    return result.getvalue()


def upload(client, operation, data, origin, filename, **metadata):
    response = client.post(f"{operation}/documents", content=data, headers={
        "X-Document-Metadata": quote(json.dumps({
            "filename": filename, "origin": origin, "document_type": "commercial_invoice", **metadata,
        })),
        "Content-Type": "application/octet-stream",
    })
    assert response.status_code == 201, response.text
    return response.json()


def field(client, operation, document, name, cell, value, *, unit="kg", scope="shipment", status="confirmed"):
    response = client.post(f"{operation}/documents/{document['id']}/fields", json={
        "field": name, "source": {"format": "xlsx", "sheet": "Totals", "cell": cell},
        "value": value, "unit": unit, "scope": scope, "status": status,
    })
    assert response.status_code == 201, response.text
    return response.json()


def run_findings(client, operation):
    response = client.post(f"{operation}/runs")
    assert response.status_code == 201, response.text
    return {finding["key"]: finding for finding in response.json()["findings"]}


def test_one_to_many_matches_on_the_inclusive_boundary_and_preserves_every_source(reviewer):
    client, operation = reviewer
    exporter = upload(client, operation, workbook("1,005"), "exporter", "exporter.xlsx")
    importer = upload(client, operation, workbook("900", "100000"), "importer", "receiving.xlsx")
    gross = field(client, operation, exporter, "gross_weight", "A1", "1,005", unit="t")
    net = field(client, operation, importer, "net_weight", "A1", "900")
    packaging = field(client, operation, importer, "packaging_weight", "A2", "100000", unit="g")

    finding = run_findings(client, operation)["gross_matches_net_packaging"]
    assert finding["status"] == "pass"
    assert [item["field_revision_id"] for item in finding["evidence"]] == [gross["id"], net["id"], packaging["id"]]
    assert [(item["source"]["cell"], item["entered_unit"], item["normalized"]) for item in finding["evidence"]] == [
        ("A1", "t", "1005"), ("A1", "kg", "900"), ("A2", "g", "100"),
    ]


def pdf(*lines):
    commands = "\n".join(f"BT /F1 12 Tf 20 {180 - i * 28} Td ({line}) Tj ET" for i, line in enumerate(lines))
    stream = commands.encode("cp1252")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 320 200] "
         b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream",
    ]
    result = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(result))
        result.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref_offset = len(result)
    result.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        result.extend(f"{offset:010} 00000 n \n".encode())
    result.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode())
    return bytes(result)


def equation(client, operation, document, key, source, expression, inputs, declared):
    response = client.post(f"{operation}/documents/{document['id']}/equations", json={
        "key": key, "source": source, "expression": expression, "operation": "sum",
        "inputs": inputs, "declared": declared, "status": "confirmed",
    })
    assert response.status_code == 201, response.text
    return response.json()


def target(document, name, scope="shipment"):
    return {"kind": "field", "series_id": document["series_id"], "field": name, "scope": scope}


def test_chained_equation_preserves_pdf_and_workbook_sources_when_a_document_changes(reviewer):
    client, operation = reviewer
    exporter = upload(
        client, operation, pdf("Poids brut déclaré: 1040 kg", "Poids brut = poids net + emballage"),
        "exporter", "facture-commerciale.pdf",
    )
    gross_source = {"format": "pdf", "page": 1, "box": [14, 5, 300, 26]}
    gross = client.post(f"{operation}/documents/{exporter['id']}/fields", json={
        "field": "gross_weight", "source": gross_source, "value": "1040", "unit": "kg", "status": "confirmed",
    })
    assert gross.status_code == 201, gross.text
    assert gross.json()["original_reading"] == "Poids brut déclaré: 1040 kg"

    def confirm_workbook(data, **metadata):
        document = upload(client, operation, workbook(*data), "importer", "receiving.xlsx", **metadata)
        component_a = field(client, operation, document, "component_weight", "A1", data[0], scope="part-a")
        component_b = field(client, operation, document, "component_weight", "A2", data[1], scope="part-b")
        field(client, operation, document, "packaging_weight", "A3", data[2])
        field(client, operation, document, "net_weight", "A4", data[3])
        definition = equation(
            client, operation, document, "net-definition", {"format": "xlsx", "sheet": "Totals", "cell": "A5"},
            "Net = A + B", [target(document, "component_weight", "part-a"),
            target(document, "component_weight", "part-b")], target(document, "net_weight"),
        )
        return document, component_a, component_b, definition

    importer, _, component_b, net_equation = confirm_workbook(["500", "460", "40", "960", "Net = A + B"])
    gross_equation = equation(
        client, operation, exporter, "gross-definition", {"format": "pdf", "page": 1, "box": [10, 30, 320, 60]},
        "Poids brut = poids net + emballage",
        [{"kind": "equation", "series_id": importer["series_id"], "key": "net-definition"},
         target(importer, "packaging_weight")],
        target(exporter, "gross_weight"),
    )
    key = f"equation:{exporter['series_id']}:gross-definition"
    first_run = client.post(f"{operation}/runs").json()
    finding = next(item for item in first_run["findings"] if item["key"] == key)
    assert finding["status"] == "fail"
    assert finding["details"]["calculated"] == "1000"
    assert {item["equation_revision_id"] for item in finding["evidence"] if item["equation_revision_id"]} == {
        gross_equation["id"], net_equation["id"],
    }
    assert any(item["field_revision_id"] == component_b["id"] for item in finding["evidence"])

    replacement, _, new_component, _ = confirm_workbook(["500", "500", "40", "1000", "Net = A + B"], replaces=importer["id"])
    corrected = run_findings(client, operation)[key]
    assert corrected["status"] == "pass"
    assert any(item["field_revision_id"] == new_component["id"] and item["document_id"] == replacement["id"]
               for item in corrected["evidence"])
    assert client.get(f"{operation}/runs/{first_run['id']}").json() == first_run


def test_workbook_formula_is_unavailable_and_a_correction_retains_the_original_reading(reviewer):
    client, operation = reviewer
    exporter = upload(client, operation, workbook("1000"), "exporter", "invoice.xlsx")
    importer = upload(client, operation, workbook("900", "=SUM(A1)"), "importer", "receiving.xlsx")
    candidate = field(client, operation, exporter, "gross_weight", "A1", "1000", status="unconfirmed")
    field(client, operation, importer, "net_weight", "A1", "900")
    formula = field(client, operation, importer, "packaging_weight", "A2", "100")
    assert formula["status"] == "unavailable"
    assert formula["normalized"] is None
    flags = run_findings(client, operation)["gross_matches_net_packaging"]["missing"]
    assert flags == ["exporter gross weight (unconfirmed)", "importer packaging weight (unavailable)"]

    response = client.put(f"{operation}/fields/{candidate['observation_id']}", json={
        "field": "gross_weight", "scope": "shipment", "source": candidate["source"],
        "status": "confirmed", "value": "995", "unit": "kg",
    })
    assert response.status_code == 200, response.text
    assert response.json()["original_reading"] == "1000"
    assert response.json()["normalized"] == "995"
    history = client.get(f"{operation}/fields/{candidate['observation_id']}/history").json()
    assert [item["id"] for item in history] == [response.json()["id"], candidate["id"]]


def test_weight_checks_handle_zero_scope_and_independent_totals(reviewer):
    client, operation = reviewer
    exporter = upload(client, operation, workbook("0", "100"), "exporter", "invoice.xlsx")
    importer = upload(client, operation, workbook("0", "100", "0"), "importer", "receiving.xlsx")
    zero = field(client, operation, exporter, "gross_weight", "A1", "0")
    field(client, operation, exporter, "net_weight", "A2", "100")
    field(client, operation, importer, "gross_weight", "A1", "0")
    field(client, operation, importer, "net_weight", "A2", "100", scope="carton-1")
    first = run_findings(client, operation)
    assert first["gross_weight"]["status"] == "pass"
    assert first["net_weight"]["status"] == "needs_input"
    assert first["net_weight"]["missing"] == ["importer net weight (incomparable scope)"]
    assert "importer packaging weight (missing)" in first["gross_matches_net_packaging"]["missing"]

    field(client, operation, importer, "packaging_weight", "A3", "0")
    response = client.put(f"{operation}/fields/{zero['observation_id']}", json={
        "field": "gross_weight", "source": zero["source"], "status": "confirmed", "value": "0.00001", "unit": "kg",
    })
    assert response.status_code == 200
    assert run_findings(client, operation)["gross_weight"]["status"] == "fail"


def test_competing_values_remain_visible_until_explicitly_excluded(reviewer):
    client, operation = reviewer
    exporter = upload(client, operation, workbook("1000", "1040"), "exporter", "invoice.xlsx")
    importer = upload(client, operation, workbook("900", "100"), "importer", "receiving.xlsx")
    field(client, operation, exporter, "gross_weight", "A1", "1000")
    competing = field(client, operation, exporter, "gross_weight", "A2", "1040")
    field(client, operation, importer, "net_weight", "A1", "900")
    field(client, operation, importer, "packaging_weight", "A2", "100")
    issue = run_findings(client, operation)["gross_matches_net_packaging"]
    assert issue["status"] == "needs_input"
    assert issue["missing"] == ["exporter gross weight (competing observations)"]
    assert len(issue["evidence"]) == 4
    response = client.put(f"{operation}/fields/{competing['observation_id']}", json={
        "field": "gross_weight", "scope": "shipment", "source": competing["source"], "status": "excluded",
    })
    assert response.status_code == 200
    assert run_findings(client, operation)["gross_matches_net_packaging"]["status"] == "pass"


def test_private_run_uses_the_reviewed_plan_and_pins_its_version(reviewer, tmp_path, monkeypatch):
    from app.config import settings

    client, operation = reviewer
    pack = tmp_path / "reviewed.json"
    pack.write_text(json.dumps({
        "id": "reviewed-fixture", "version": "2.0.0", "classification": "synthetic",
        "review": {"reviewer": "Synthetic pilot maintainer", "confirmed_on": "2026-12-01"},
        "checks": [{
            "key": "reviewed-weight", "title": "Reviewed one-to-many weight",
            "check": {
                "op": "weight_matches_sum", "tolerance_bps": 10,
                "total": {"side": "exporter", "field": "gross_weight"},
                "parts": [
                    {"side": "importer", "field": "net_weight"},
                    {"side": "importer", "field": "packaging_weight"},
                ],
            },
        }],
    }))
    monkeypatch.setattr(settings, "reviewed_rule_pack_path", pack, raising=False)
    exporter = upload(client, operation, workbook("1005"), "exporter", "invoice.xlsx")
    importer = upload(client, operation, workbook("900", "100"), "importer", "receiving.xlsx")
    field(client, operation, exporter, "gross_weight", "A1", "1005")
    field(client, operation, importer, "net_weight", "A1", "900")
    field(client, operation, importer, "packaging_weight", "A2", "100")

    finding = run_findings(client, operation)["pack:reviewed-fixture:reviewed-weight"]
    assert finding["status"] == "fail"
    assert finding["rule_version"] == "2.0.0-synthetic"
    assert finding["message"] == "The weights differ by more than 0.1%."
    assert len(finding["evidence"]) == 3


@pytest.mark.parametrize("documented_review", [False, True])
def test_private_run_rejects_an_operational_pack_before_processing(reviewer, tmp_path, monkeypatch, documented_review):
    from app.config import settings

    client, operation = reviewer
    pack = tmp_path / "operational.json"
    review = {"reviewer": "Synthetic pilot maintainer", "confirmed_on": "2026-12-01"}
    if documented_review:
        review.update(professional_role="Trade reviewer", official_source="https://official.example/rules")
    pack.write_text(json.dumps({
        "id": "operational-example", "version": "1.0.0", "classification": "operational",
        "review": review,
        "checks": [{
            "key": "mark", "title": "Mark",
            "check": {"op": "mark_present", "mark": {"side": "exporter", "field": "stamp_present"}},
        }],
    }))
    monkeypatch.setattr(settings, "reviewed_rule_pack_path", pack, raising=False)
    response = client.post(f"{operation}/runs")
    assert response.status_code == 503
    assert response.json()["detail"] == "The reviewed rule pack is unavailable."
    assert client.get(f"{operation}/runs").json() == []


def test_private_equations_report_circular_incompatible_and_unresolved_inputs(reviewer):
    client, operation = reviewer
    document = upload(client, operation, workbook(
        "10", "2", "1", "A = B + mass", "B = A + mass", "A = mass + money",
        "A = mass + unresolved", "A = part - mass", "A = mass + ambiguous",
        "A = external formula + mass", "='[https://example.invalid/foreign.xlsx]Totals'!A1",
    ), "exporter", "reviewed-equations.xlsx")
    field(client, operation, document, "gross_weight", "A1", "10")
    field(client, operation, document, "component_weight", "A2", "2", scope="mass")
    field(client, operation, document, "component_amount", "A3", "1", unit="EUR", scope="money")
    field(client, operation, document, "component_weight", "A3", "1", scope="ambiguous", status="ambiguous")
    external_formula = field(client, operation, document, "component_weight", "A11", "8", scope="external")
    assert external_formula["status"] == "unavailable"
    declared = target(document, "gross_weight")
    mass = target(document, "component_weight", "mass")

    def eq_ref(key):
        return {"kind": "equation", "series_id": document["series_id"], "key": key}

    def bind(key, row, text, operands):
        return equation(client, operation, document, key, {"format": "xlsx", "sheet": "Totals", "cell": row},
                        text, operands, declared)

    bind("cycle-a", "A4", "A = B + mass", [eq_ref("cycle-b"), mass])
    bind("cycle-b", "A5", "B = A + mass", [eq_ref("cycle-a"), mass])
    bind("incompatible", "A6", "A = mass + money", [mass, target(document, "component_amount", "money")])
    bind("missing", "A7", "A = mass + unresolved", [mass, target(document, "component_weight", "unresolved")])
    bind("ambiguous", "A9", "A = mass + ambiguous", [mass, target(document, "component_weight", "ambiguous")])
    bind("external", "A10", "A = external formula + mass", [target(document, "component_weight", "external"), mass])
    invalid = client.post(f"{operation}/documents/{document['id']}/equations", json={
        "key": "negative", "source": {"format": "xlsx", "sheet": "Totals", "cell": "A8"},
        "expression": "A = part - mass", "operation": "difference", "status": "confirmed",
        "inputs": [mass, declared], "declared": declared,
    })
    assert invalid.status_code == 201

    findings = {
        key.rsplit(":", 1)[1]: finding for key, finding in run_findings(client, operation).items()
        if key.startswith("equation:")
    }
    for key in ("cycle-a", "cycle-b"):
        assert findings[key]["status"] == "fail"
        assert "circular" in findings[key]["message"]
    for key, reason in {
        "incompatible": "incompatible",
        "missing": "unresolved",
        "ambiguous": "ambiguous",
        "external": "unavailable",
    }.items():
        assert findings[key]["status"] == "needs_input"
        assert reason in str([findings[key]["message"], *findings[key]["missing"]])
    assert findings["negative"]["status"] == "fail"
    assert "outside the supported range" in findings["negative"]["message"]
