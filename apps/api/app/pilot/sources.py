"""Read evidence only from the selected immutable document location."""

from fastapi import HTTPException

from .auth import PilotSession
from .models import PilotDocument
from .processor import read_pdf_box
from .review_types import Box, ImageSource, PDFSource, Source, WorkbookSource
from .storage import read_original


def check_box(box: Box, width: float, height: float) -> None:
    left, top, right, bottom = box
    if not (0 <= left < right <= width and 0 <= top < bottom <= height):
        raise HTTPException(422, "Select a region inside the document preview.")


def read_source(session: PilotSession, document: PilotDocument, source: Source) -> tuple[str | None, bool]:
    if isinstance(source, WorkbookSource) and document.format == "xlsx":
        sheet = next((item for item in document.preview["xlsx"]["sheets"] if item["name"] == source.sheet), None)
        if sheet is None:
            raise HTTPException(422, "Select a worksheet from the workbook preview.")
        cell = next((item for item in sheet["cells"] if item["cell"] == source.cell), None)
        return (cell["value"], cell["state"] == "readable") if cell else (None, False)
    if isinstance(source, PDFSource) and document.format == "pdf":
        page = next((item for item in document.preview["pdf"]["pages"] if item["page"] == source.page), None)
        if page is None:
            raise HTTPException(422, "Select a page from the PDF preview.")
        check_box(source.box, page["width"], page["height"])
        return read_pdf_box(read_original(session, document), source.page, source.box), True
    if isinstance(source, ImageSource) and document.format in {"png", "jpeg"}:
        check_box(source.box, document.preview["image"]["width"], document.preview["image"]["height"])
        return None, True
    raise HTTPException(422, "Select a source location that matches the document format.")
