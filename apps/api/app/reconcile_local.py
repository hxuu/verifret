"""Inspect designated source locations and check confirmed evidence on the private host."""

import argparse
import json
import sys
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter

from .rules.reconciliation import FieldRef, Observation, RulePlan, StrictShape, evaluate


class PdfAnchor(StrictShape):
    format: Literal["pdf"]
    ref: FieldRef
    file: Path
    page: Annotated[int, Field(strict=True, ge=1, le=300)]
    box: tuple[float, float, float, float]


class SpreadsheetAnchor(StrictShape):
    format: Literal["xlsx"]
    ref: FieldRef
    file: Path
    sheet: Annotated[str, Field(min_length=1, max_length=31)]
    cell: Annotated[str, Field(pattern=r"^[A-Z]{1,3}[1-9][0-9]{0,6}$")]


Source = Annotated[PdfAnchor | SpreadsheetAnchor, Field(discriminator="format")]
SOURCE_LIST = TypeAdapter(Annotated[tuple[Source, ...], Field(max_length=32)])
OBSERVATIONS = TypeAdapter(Annotated[tuple[Observation, ...], Field(max_length=32)])


def _inspect(source: Source) -> dict:
    suffix = f".{source.format}"
    if source.file.suffix.lower() != suffix or source.file.stat().st_size > 25 * 1024 * 1024:
        raise ValueError("Source must use the declared extension and be at most 25 MiB")
    if isinstance(source, PdfAnchor):
        import pdfplumber

        with pdfplumber.open(source.file) as document:
            if len(document.pages) > 300 or source.page > len(document.pages):
                raise ValueError("Page is unavailable or document exceeds 300 pages")
            page = document.pages[source.page - 1]
            value = page.crop(source.box).extract_text()
        location = f"page {source.page}, box {source.box}"
    else:
        from openpyxl import load_workbook

        book = load_workbook(source.file, read_only=True, data_only=False, keep_links=False)
        try:
            cell = book[source.sheet][source.cell]
            value = None if cell.data_type in {"f", "e"} else cell.value
        finally:
            book.close()
        location = f"{source.sheet}!{source.cell}"
    return {
        "ref": source.ref.model_dump(),
        "candidate": None if value is None else str(value)[:500],
        "evidence": f"{source.file.name} · {location}",
        "confirmed": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect", help="Read candidate values at reviewer-selected locations")
    inspect.add_argument("sources", type=Path)
    run = commands.add_parser("run", help="Run a reviewed plan on confirmed observations")
    run.add_argument("plan", type=Path)
    run.add_argument("observations", type=Path)
    args = parser.parse_args()
    if args.command == "inspect":
        results = [_inspect(source) for source in SOURCE_LIST.validate_json(args.sources.read_bytes())]
    else:
        plan = RulePlan.model_validate_json(args.plan.read_bytes())
        observations = OBSERVATIONS.validate_json(args.observations.read_bytes())
        results = [finding.model_dump(mode="json") for finding in evaluate(plan, observations)]
    json.dump(results, sys.stdout, ensure_ascii=False, indent=2)
    print()


if __name__ == "__main__":
    main()
