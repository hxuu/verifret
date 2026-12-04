import pytest

from tests.test_pilot_review import field, reviewer, run_findings, upload, workbook


@pytest.mark.parametrize("issue_date", ["2026-11-09", "2026-11-10"])
def test_draft_issue_date_on_or_before_domiciliation_blocks_shipment(reviewer, issue_date):
    client, operation = reviewer
    bank = upload(client, operation, workbook("2026-11-10"), "importer", "bank.xlsx",
                  document_type="domiciliation")
    draft = upload(client, operation, workbook(issue_date), "exporter", "draft.xlsx",
                   document_type="bill_of_lading", status="draft")
    bank_date = field(client, operation, bank, "domiciliation_date", "A1", "2026-11-10", unit=None)
    transport_date = field(client, operation, draft, "transport_issue_date", "A1", issue_date, unit=None)

    finding = run_findings(client, operation)["chronology_lock"]

    assert finding["status"] == "fail"
    assert finding["blocking"] is True
    assert "synthetic" in finding["rule_version"]
    assert {item["field_revision_id"] for item in finding["evidence"]} == {
        bank_date["id"], transport_date["id"],
    }


def test_replacing_a_draft_rechecks_both_applicable_dates_and_preserves_the_blocker(reviewer):
    client, operation = reviewer
    bank = upload(client, operation, workbook("2026-11-10"), "importer", "bank.xlsx",
                  document_type="domiciliation")
    field(client, operation, bank, "domiciliation_date", "A1", "2026-11-10", unit=None)
    draft = upload(client, operation, workbook("2026-11-11", "2026-11-10"), "exporter", "draft.xlsx",
                   document_type="bill_of_lading", status="draft")
    field(client, operation, draft, "transport_issue_date", "A1", "2026-11-11", unit=None)
    bad_date = field(client, operation, draft, "on_board_date", "A2", "2026-11-10", unit=None)

    first = client.post(f"{operation}/runs").json()
    blocker = next(item for item in first["findings"] if item["key"] == "chronology_lock")
    assert blocker["status"] == "fail"
    assert blocker["blocking"] is True
    assert any(item["document_version"] == 1 and item["field_revision_id"] == bad_date["id"]
               for item in blocker["evidence"])

    replacement = upload(client, operation, workbook("2026-11-12"), "exporter", "corrected.xlsx",
                         document_type="bill_of_lading", status="draft", replaces=draft["id"])
    assert run_findings(client, operation)["chronology_lock"]["status"] == "needs_input"

    revised_date = field(client, operation, replacement, "on_board_date", "A1", "2026-11-12", unit=None)
    current = run_findings(client, operation)["chronology_lock"]
    assert current["status"] == "pass"
    assert current["blocking"] is False
    draft_evidence = [item for item in current["evidence"] if item["series_id"] == draft["series_id"]]
    assert [(item["document_version"], item["field_revision_id"]) for item in draft_evidence] == [
        (2, revised_date["id"]),
    ]
    assert client.get(f"{operation}/runs/{first['id']}").json() == first


def test_final_and_unconfirmed_dates_cannot_supply_the_chronology_lock(reviewer):
    client, operation = reviewer
    bank = upload(client, operation, workbook("2026-11-10"), "importer", "bank.xlsx",
                  document_type="domiciliation")
    draft = upload(client, operation, workbook("2026-11-12"), "exporter", "draft.xlsx",
                   document_type="bill_of_lading", status="draft")
    final = upload(client, operation, workbook("2026-11-12"), "exporter", "final.xlsx",
                   document_type="bill_of_lading", status="final")
    bank_date = field(client, operation, bank, "domiciliation_date", "A1", "2026-11-10", unit=None,
                      status="unconfirmed")
    draft_date = field(client, operation, draft, "on_board_date", "A1", "2026-11-12", unit=None,
                       status="unconfirmed")
    field(client, operation, final, "on_board_date", "A1", "2026-11-12", unit=None)

    finding = run_findings(client, operation)["chronology_lock"]
    assert finding["status"] == "needs_input"
    assert {item["field_revision_id"] for item in finding["evidence"]} == {bank_date["id"], draft_date["id"]}
    assert finding["missing"] == [
        "Domiciliation date (unconfirmed)", "draft.xlsx, on-board date (unconfirmed)",
    ]
