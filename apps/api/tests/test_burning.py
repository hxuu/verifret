"""Adversarial checks for the parser, numeric normalisation, and grounding."""

import io
import zipfile
from decimal import Decimal

import pytest
from PIL import Image
from reportlab.pdfgen import canvas

from app.guard import SlidingWindow
from app.pilot import document_worker
from app.pilot.evidence_text import readings
from app.pilot.llm import _ground
from app.pilot.review_types import normalize_value


def pdf_bytes(pages: int = 1, encrypt: str | None = None) -> bytes:
    stream = io.BytesIO()
    document = canvas.Canvas(stream, pagesize=(560, 420), encrypt=encrypt)
    for number in range(pages):
        document.drawString(45, 380, f"SYNTHETIC PAGE {number + 1}")
        document.showPage()
    document.save()
    return stream.getvalue()


def test_pdf_page_limit_is_enforced():
    with pytest.raises(document_worker.DocumentIssue) as issue:
        document_worker.inspect(pdf_bytes(pages=31))
    assert str(issue.value) == "limits"


def test_encrypted_pdf_is_refused():
    with pytest.raises(document_worker.DocumentIssue) as issue:
        document_worker.inspect(pdf_bytes(encrypt="test"))
    assert str(issue.value) == "encrypted"


def test_zip_expansion_ratio_is_refused():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/workbook.xml", "<workbook/>")
        archive.writestr("xl/media/filler.bin", b"\0" * 5_000_000)
    with pytest.raises(document_worker.DocumentIssue) as issue:
        document_worker.inspect(stream.getvalue())
    assert str(issue.value) == "limits"


def test_image_decompression_bomb_is_refused():
    stream = io.BytesIO()
    Image.new("L", (5000, 5000), 255).save(stream, "PNG")
    with pytest.raises(document_worker.DocumentIssue) as issue:
        document_worker.inspect(stream.getvalue())
    assert str(issue.value) == "limits"


def test_active_markup_is_not_a_document():
    for payload in (b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"<html><script>alert(1)</script></html>"):
        with pytest.raises(document_worker.DocumentIssue) as issue:
            document_worker.inspect(payload)
        assert str(issue.value) == "unsupported"


def test_a_pdf_prefix_does_not_bypass_decoding():
    with pytest.raises(document_worker.DocumentIssue):
        document_worker.inspect(b"%PDF-1.7\nthis is not a real pdf\n")


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity", "1e9", "0x10"])
def test_non_finite_and_overflowing_weights_are_refused(value):
    with pytest.raises(ValueError):
        normalize_value("gross_weight", value, "kg")


def test_huge_weight_is_refused():
    with pytest.raises(ValueError):
        normalize_value("gross_weight", "9999999999999999", "t")


def test_thousands_separators_do_not_confuse_values():
    assert readings("1,000") == {Decimal("1.000"), Decimal("1000")}  # ambiguous: both readings, never a guess
    assert readings("1.000,50") == {Decimal("1000.50")}
    assert readings("0,5") == {Decimal("0.5")}
    assert readings("1 040") == {Decimal("1040")}


def test_hallucinated_value_is_dropped_even_with_a_real_quote():
    preview = {"pdf": {"pages": [{"page": 1, "text": "Gross shipment weight 1000 kg"}]}}
    texts = {1: "Gross shipment weight 1000 kg"}
    proposal = {
        "field": "gross_weight", "value": "9999", "unit": "kg", "quote": "1000 kg",
        "page": 1, "sheet": None, "cell": None, "confidence": 0.9,
    }
    assert _ground(proposal, preview, None, texts, []) is None


def test_quote_must_exist_in_the_document():
    preview = {"pdf": {"pages": [{"page": 1, "text": "Gross shipment weight 1000 kg"}]}}
    texts = {1: "Gross shipment weight 1000 kg"}
    proposal = {
        "field": "gross_weight", "value": "1000", "unit": "kg", "quote": "5000 kg",
        "page": 1, "sheet": None, "cell": None, "confidence": 0.9,
    }
    assert _ground(proposal, preview, None, texts, []) is None


def test_a_wrong_page_falls_back_to_the_page_that_holds_the_quote():
    preview = {"pdf": {"pages": [{"page": 1, "text": "Gross shipment weight 1000 kg"}]}}
    texts = {1: "Gross shipment weight 1000 kg"}
    proposal = {
        "field": "gross_weight", "value": "1000", "unit": "kg", "quote": "1000 kg",
        "page": 2, "sheet": None, "cell": None, "confidence": 0.9,
    }
    suggestion = _ground(proposal, preview, None, texts, [])
    assert suggestion is not None
    assert suggestion.page == 1


def test_grounded_proposal_survives_without_a_region():
    preview = {"pdf": {"pages": [{"page": 1, "text": "Gross shipment weight 1000 kg"}]}}
    texts = {1: "Gross shipment weight 1000 kg"}
    proposal = {
        "field": "gross_weight", "value": "1000", "unit": "kg", "quote": "1000 kg",
        "page": 1, "sheet": None, "cell": None, "confidence": 0.8,
    }
    suggestion = _ground(proposal, preview, None, texts, [])
    assert suggestion is not None
    assert suggestion.value == "1000"
    assert suggestion.needs_region is True
    assert suggestion.source is None


def test_workbook_cell_must_exist():
    preview = {"xlsx": {"sheets": [{"name": "Receiving", "cells": [
        {"cell": "B4", "state": "readable", "value": "1000"},
    ]}]}}
    proposal = {
        "field": "gross_weight", "value": "1000", "unit": "kg", "quote": "1000",
        "page": None, "sheet": "Receiving", "cell": "B99", "confidence": 0.9,
    }
    assert _ground(proposal, preview, None, {}, []) is None


def test_window_refuses_the_request_after_the_limit():
    window = SlidingWindow()
    assert window.allow("k", 2, 60)
    assert window.allow("k", 2, 60)
    assert not window.allow("k", 2, 60)
    assert window.allow("other", 2, 60)
