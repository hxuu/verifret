"""Bounded parser entry point invoked in an unprivileged network namespace."""

import io
import json
import math
import resource
import sys
import warnings
import zipfile
from datetime import date, datetime, time

import openpyxl
import pypdfium2 as pdf
from openpyxl.utils import get_column_letter
from PIL import Image, ImageOps
from pypdfium2.raw import FPDF_ERR_PASSWORD, FPDF_GetSecurityHandlerRevision

MAX_PAGES = 30
MAX_SHEETS = 20
MAX_ROWS = 2000
MAX_COLUMNS = 120
MAX_CELLS = 5000
MAX_TEXT = 12000
MAX_CELL_LENGTH = 1024
MAX_IMAGE_PIXELS = 16_000_000
RASTER_SIDE = 1400


class DocumentIssue(ValueError):
    pass


def decode_pdf(data: bytes):
    try:
        handle = pdf.PdfDocument(data)
    except pdf.PdfiumError as exc:
        if exc.err_code == FPDF_ERR_PASSWORD:
            raise DocumentIssue("encrypted") from None
        raise
    if FPDF_GetSecurityHandlerRevision(handle) >= 0:
        handle.close()
        raise DocumentIssue("encrypted")
    if not 1 <= len(handle) <= MAX_PAGES:
        handle.close()
        raise DocumentIssue("limits")
    return handle


def pdf_sources(data: bytes) -> dict:
    pages = []
    with decode_pdf(data) as doc:
        for index in range(len(doc)):
            page = doc[index]
            text_page = page.get_textpage()
            try:
                width, height = page.get_size()
                if not all(math.isfinite(n) and 0 < n <= 14400 for n in (width, height)):
                    raise DocumentIssue("limits")
                text = text_page.get_text_bounded()
                pages.append({
                    "page": index + 1, "text": text[:MAX_TEXT], "text_truncated": len(text) > MAX_TEXT,
                    "width": width, "height": height,
                })
            finally:
                text_page.close()
                page.close()
    return {"format": "pdf", "pdf": {"pages": pages}}


def cell_reading(cell) -> dict:
    if cell.data_type == "f":
        return {"state": "formula", "kind": "formula", "value": None}
    if cell.data_type == "e":
        return {"state": "unavailable", "kind": "error", "value": None}
    value = cell.value
    if isinstance(value, (date, datetime, time)):
        value = value.isoformat()
    value = str(value)
    if len(value) > MAX_CELL_LENGTH:
        return {"state": "unavailable", "kind": cell.data_type, "value": None}
    return {"state": "readable", "kind": cell.data_type, "value": value}


def workbook_sources(data: bytes) -> dict:
    stream = io.BytesIO(data)
    with zipfile.ZipFile(stream) as archive:
        entries = archive.infolist()
        if "xl/workbook.xml" not in archive.namelist():
            raise DocumentIssue("unsupported")
        if len(entries) > 1000 or sum(entry.file_size for entry in entries) > 30 * 1024 * 1024:
            raise DocumentIssue("limits")
        if any(entry.flag_bits & 1 for entry in entries):
            raise DocumentIssue("encrypted")
    stream.seek(0)
    workbook = openpyxl.load_workbook(stream, read_only=True, data_only=False, keep_links=False)
    sheets = []
    cell_count = 0
    try:
        if len(workbook.worksheets) > MAX_SHEETS:
            raise DocumentIssue("limits")
        for sheet in workbook.worksheets:
            cells = []
            sheet.reset_dimensions()
            # Include one extra row and column so exceeding the limit is reported.
            for row_number, row in enumerate(sheet.iter_rows(max_row=MAX_ROWS + 1), start=1):
                for column_number, cell in enumerate(row, start=1):
                    if cell.value is None:
                        continue
                    cell_count += 1
                    if row_number > MAX_ROWS or column_number > MAX_COLUMNS or cell_count > MAX_CELLS:
                        raise DocumentIssue("limits")
                    cells.append({"cell": f"{get_column_letter(column_number)}{row_number}", **cell_reading(cell)})
            sheets.append({"name": sheet.title, "cells": cells})
    finally:
        workbook.close()
    return {"format": "xlsx", "xlsx": {"sheets": sheets}}


def decode_image(data: bytes) -> Image.Image:
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    warnings.simplefilter("error", Image.DecompressionBombWarning)
    with Image.open(io.BytesIO(data), formats=["JPEG", "PNG"]) as image:
        if getattr(image, "n_frames", 1) != 1:
            raise DocumentIssue("unsupported")
        image.load()
        return ImageOps.exif_transpose(image)


def inspect(data: bytes) -> dict:
    if data.startswith(b"%PDF-"):
        return pdf_sources(data)
    if data.startswith(b"PK\x03\x04"):
        return workbook_sources(data)
    if data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        if "EncryptedPackage".encode("utf-16-le") in data:
            raise DocumentIssue("encrypted")
        raise DocumentIssue("unsupported")
    if data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
        with decode_image(data) as image:
            return {
                "format": "png" if data.startswith(b"\x89PNG") else "jpeg",
                "image": {"width": image.width, "height": image.height},
            }
    raise DocumentIssue("unsupported")


def raster(data: bytes, page_number: int) -> bytes:
    if data.startswith(b"%PDF-"):
        with decode_pdf(data) as doc:
            page = doc[page_number - 1]
            try:
                bitmap = page.render(scale=min(2, RASTER_SIDE / max(page.get_size())))
                try:
                    result = bitmap.to_pil().convert("RGB")
                finally:
                    bitmap.close()
            finally:
                page.close()
    else:
        with decode_image(data) as image:
            image.thumbnail((RASTER_SIDE, RASTER_SIDE))
            result = image.convert("RGB")
    clean = Image.new("RGB", result.size, "white")
    clean.paste(result)
    stream = io.BytesIO()
    clean.save(stream, "PNG")
    return stream.getvalue()


def read_box(data: bytes, page_number: int, box: tuple[float, float, float, float]) -> dict:
    with decode_pdf(data) as document:
        page = document[page_number - 1]
        text_page = page.get_textpage()
        try:
            left, top, right, bottom = box
            height = page.get_height()
            value = text_page.get_text_bounded(left, height - bottom, right, height - top)
            return {"reading": value.strip()[:MAX_CELL_LENGTH] or None}
        finally:
            text_page.close()
            page.close()


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    data = sys.stdin.buffer.read(10 * 1024 * 1024 + 1)
    try:
        if sys.argv[1] == "inspect":
            result = json.dumps(inspect(data), ensure_ascii=True).encode("ascii")
        elif sys.argv[1] == "read_box":
            box = tuple(map(float, sys.argv[3:7]))
            result = json.dumps(read_box(data, int(sys.argv[2]), box)).encode("ascii")
        else:
            result = raster(data, int(sys.argv[2]))
    except DocumentIssue as exc:
        result = json.dumps({"error": str(exc)}).encode("ascii")
    except (Image.DecompressionBombError, Image.DecompressionBombWarning, MemoryError):
        result = b'{"error":"limits"}'
    except Exception:
        result = b'{"error":"unreadable"}'
    sys.stdout.buffer.write(result)


if __name__ == "__main__":
    main()
