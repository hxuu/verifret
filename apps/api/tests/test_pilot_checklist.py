import io
import json
from urllib.parse import quote

from PIL import Image, ImageDraw

from tests.test_pilot_review import reviewer, run_findings


def packing_list_image():
    image = Image.new("RGB", (300, 160), "white")
    draw = ImageDraw.Draw(image)
    draw.text((18, 16), "Company stamp", fill="black")
    draw.ellipse((22, 49, 101, 126), outline="black", width=4)
    draw.text((164, 16), "Signature / facsimile", fill="black")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def upload_packing_list(client, operation, status):
    response = client.post(f"{operation}/documents", content=packing_list_image(), headers={
        "X-Document-Metadata": quote(json.dumps({
            "filename": "synthetic-packing.png", "origin": "exporter",
            "document_type": "packing_list", "status": status,
        })),
        "Content-Type": "application/octet-stream",
    })
    assert response.status_code == 201
    return response.json()


def identify_mark(client, operation, document, field, value, box):
    response = client.post(f"{operation}/documents/{document['id']}/fields", json={
        "field": field, "source": {"format": "image", "box": box},
        "value": value, "status": "confirmed",
    })
    assert response.status_code == 201
    return response.json()


def test_final_packing_list_requires_visual_assessment_of_each_mark(reviewer):
    client, operation = reviewer
    document = upload_packing_list(client, operation, "final")
    key = f"checklist:{document['id']}"

    printed_labels = run_findings(client, operation)
    assert printed_labels[f"{key}:stamp_present"]["status"] == "needs_input"
    assert printed_labels[f"{key}:signature_present"]["status"] == "needs_input"
    assert printed_labels[f"{key}:gross_weight"]["status"] == "needs_input"

    stamp = identify_mark(client, operation, document, "stamp_present", "present", [12, 37, 122, 145])
    signature = identify_mark(client, operation, document, "signature_present", "absent", [155, 34, 285, 142])
    findings = run_findings(client, operation)
    assert findings[f"{key}:stamp_present"]["status"] == "pass"
    assert findings[f"{key}:signature_present"]["status"] == "fail"
    assert findings[f"{key}:stamp_present"]["evidence"][0]["field_revision_id"] == stamp["id"]
    assert findings[f"{key}:signature_present"]["evidence"][0]["field_revision_id"] == signature["id"]
    assert findings[f"{key}:signature_present"]["blocking"] is False


def test_reviewer_acknowledges_an_open_finding_without_changing_its_outcome(reviewer):
    client, operation = reviewer
    document = upload_packing_list(client, operation, "final")
    identify_mark(client, operation, document, "signature_present", "absent", [155, 34, 285, 142])
    run = client.post(f"{operation}/runs").json()
    finding_key = f"checklist:{document['id']}:signature_present"
    path = f"{operation}/runs/{run['id']}"
    reason = "Continue review while waiting for the signed copy."
    data = {"finding_key": finding_key, "reason": reason}
    result = client.post(f"{path}/acknowledgments", json=data)
    assert result.status_code == 201
    acknowledgment = result.json()
    assert acknowledgment["reason"] == reason
    assert acknowledgment["reviewer_id"] == run["reviewer_id"]
    assert acknowledgment["created_at"]
    assert client.get(f"{path}/acknowledgments").json() == [acknowledgment]
    assert client.get(path).json() == run
    assert next(item for item in run["findings"] if item["key"] == finding_key)["status"] == "fail"

    retry = client.post(f"{path}/acknowledgments", json=data)
    assert retry.status_code == 200
    assert retry.json() == acknowledgment
    assert client.post(f"{path}/acknowledgments", json={**data, "reason": "Different reason"}).status_code == 409
    assert client.post(f"{path}/acknowledgments", json={**data, "finding_key": "missing-finding"}).status_code == 404
    assert client.post(f"{path}/acknowledgments", json={**data, "reason": "  "}).status_code == 422

    later = client.post(f"{operation}/runs").json()
    assert later["id"] != run["id"]
    assert client.get(f"{operation}/runs/{later['id']}/acknowledgments").json() == []


def test_draft_packing_list_checks_weights_without_requiring_marks(reviewer):
    client, operation = reviewer
    document = upload_packing_list(client, operation, "draft")
    gross_box = [8, 79, 109, 143]
    net_box = [152, 82, 285, 145]
    gross = identify_mark(client, operation, document, "stamp_present", "unclear", gross_box)
    assert gross["normalized"] == "unclear"

    for name, value, box in (("gross_weight", "1", gross_box), ("net_weight", "2", net_box)):
        response = client.post(f"{operation}/documents/{document['id']}/fields", json={
            "field": name, "source": {"format": "image", "box": box},
            "value": value, "unit": "kg", "status": "confirmed",
        })
        assert response.status_code == 201

    findings = run_findings(client, operation)
    key = f"checklist:{document['id']}"
    assert f"{key}:stamp_present" not in findings
    assert f"{key}:signature_present" not in findings
    assert findings[f"{key}:gross_below_net"]["status"] == "fail"
    assert len(findings[f"{key}:gross_below_net"]["evidence"]) == 2


def test_text_in_a_workbook_cell_cannot_be_confirmed_as_visual_mark_evidence(reviewer):
    from tests.test_pilot_review import upload, workbook

    client, operation = reviewer
    document = upload(
        client, operation, workbook("Signature"), "exporter", "synthetic-invoice.xlsx", status="final",
    )
    response = client.post(f"{operation}/documents/{document['id']}/fields", json={
        "field": "signature_present",
        "source": {"format": "xlsx", "sheet": "Totals", "cell": "A1"},
        "value": "present", "status": "confirmed",
    })
    assert response.status_code == 422
    findings = run_findings(client, operation)
    assert findings[f"checklist:{document['id']}:signature_present"]["status"] == "needs_input"
