"""Known expected inputs for the chained cross-document equation journey."""


def field_target(document, field, scope="shipment"):
    return {"kind": "field", "series_id": document["series_id"], "field": field, "scope": scope}


def book_cell(cell):
    return {"format": "xlsx", "sheet": "Receiving totals", "cell": cell}


def pdf_region(box):
    return {"format": "pdf", "page": 1, "box": box}


def workbook_fields(second_component):
    return (
        ("net_weight", "B3", str(500 + second_component), "shipment"),
        ("component_weight", "B4", "500", "A"),
        ("component_weight", "B5", str(second_component), "B"),
        ("packaging_weight", "B6", "40", "shipment"),
    )


def net_equation(worksheet):
    return {
        "key": "net-definition",
        "source": book_cell("B2"),
        "expression": "Net = component A + component B",
        "operation": "sum",
        "inputs": [
            field_target(worksheet, "component_weight", "A"),
            field_target(worksheet, "component_weight", "B"),
        ],
        "declared": field_target(worksheet, "net_weight"),
        "status": "confirmed",
    }


def gross_equation(invoice, worksheet):
    return {
        "key": "gross-definition",
        "source": pdf_region([38, 133, 300, 154]),
        "expression": "Poids brut = poids net + poids emballage",
        "operation": "sum",
        "inputs": [
            {"kind": "equation", "series_id": worksheet["series_id"], "key": "net-definition"},
            field_target(worksheet, "packaging_weight"),
        ],
        "declared": field_target(invoice, "gross_weight"),
        "status": "confirmed",
    }


def assert_gross_chain(run, invoice, worksheet, status):
    key = f"equation:{invoice['series_id']}:gross-definition"
    result = next(finding for finding in run["findings"] if finding["key"] == key)
    assert result["status"] == status
    source_cells = {
        evidence["source"]["cell"] for evidence in result["evidence"]
        if evidence.get("source") and evidence["source"]["format"] == "xlsx"
    }
    assert source_cells == {"B2", "B3", "B4", "B5", "B6"}
    equations = {
        evidence["equation_key"] for evidence in result["evidence"] if evidence["equation_revision_id"]
    }
    assert equations == {"gross-definition", "net-definition"}
    assert {
        evidence["document_version"] for evidence in result["evidence"]
        if evidence["document_id"] == worksheet["id"]
    } == {worksheet["version"]}
    return result
