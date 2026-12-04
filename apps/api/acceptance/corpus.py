"""Generate the 30 known-outcome synthetic sea-import operations for the pilot."""
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from openpyxl import Workbook
from PIL import Image, ImageDraw


@dataclass(frozen=True)
class Source:
    document: str
    field: str
    value: str
    unit: str | None
    location: dict


@dataclass(frozen=True)
class Case:
    name: str
    family: int
    held_out: bool
    documents: dict[str, Path]
    sources: list[Source]
    expected: dict[str, str]


LABELS = {
    "fr": {
        "gross_weight": "Poids brut",
        "net_weight": "Poids net",
        "packaging_weight": "Poids emballage",
        "domiciliation_date": "Date de domiciliation",
        "transport_issue_date": "Date d'émission",
    },
    "en": {
        "gross_weight": "Gross shipment weight",
        "net_weight": "Net shipment weight",
        "packaging_weight": "Packaging weight",
        "domiciliation_date": "Domiciliation date",
        "transport_issue_date": "Issue date",
    },
}


def native_pdf(path, key, title, values, family, language):
    with pymupdf.open() as pdf:
        if family in {2, 4}:
            cover = pdf.new_page(width=520, height=390)
            cover.insert_text((50, 55), "VERIFRET | SYNTHETIC ACCEPTANCE SAMPLE")
        page = pdf.new_page(width=520, height=390)
        page.insert_text((40, 45), title, fontsize=15)
        page.insert_text((40, 66), f"SEA IMPORT / TEST ONLY / F{family}", fontsize=10)
        sources = []
        for index, (field, value, unit) in enumerate(values):
            x = 55 if family % 2 == 0 else 85
            y = 112 + index * (34 + 5 * family)
            label = LABELS[language][field]
            page.insert_text((x, y), label, fontsize=11)
            column = 250 if family < 3 else 330
            page.insert_text((column, y), " ".join(filter(None, [value, unit])), fontsize=11)
            sources.append(Source(key, field, value, unit, {
                "page": page.number + 1, "box": [column - 2, y - 14, column + 100, y + 4],
            }))
        pdf.save(path)
    return sources


def spreadsheet(path, key, values, family, language):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = ["Intake", "Control", "Totals", "Réception", "Bilan", "Vérification"][family]
    sheet.cell(1, 1, "VERIFRET | SYNTHETIC ACCEPTANCE SAMPLE")
    if family in {2, 5}:
        cover = workbook.create_sheet("Cover", 0)
        cover["B2"] = "Synthetic operation"
    sources = []
    for index, (field, value, unit) in enumerate(values):
        row = 4 + family + index * (1 + family % 2)
        column = 3 + family
        sheet.cell(row, column - 1, LABELS[language][field])
        cell = sheet.cell(row, column, value)
        sheet.cell(row, column + 1, unit)
        sources.append(Source(key, field, value, unit, {"sheet": sheet.title, "cell": cell.coordinate}))
    workbook.save(path)
    workbook.close()
    return sources


def visual(path, with_signature):
    canvas = Image.new("RGB", (760, 420), "#fffefa")
    draw = ImageDraw.Draw(canvas)
    draw.text((50, 38), "SYNTHETIC PACKING LIST", fill="#12324a", font_size=24)
    draw.text((70, 125), "Company stamp", fill="#12324a", font_size=18)
    draw.ellipse((82, 183, 252, 339), outline="#105789", width=5)
    draw.text((117, 247), "TEST ONLY", fill="#105789", font_size=19)
    draw.text((450, 125), "Signature / facsimile", fill="#12324a", font_size=18)
    if with_signature:
        draw.line([(466, 261), (489, 225), (506, 287), (536, 235), (566, 285), (620, 258)], fill="#12324a", width=4)
    canvas.save(path)


def generate(root: Path):
    for index in range(30):
        family, scenario = divmod(index, 5)
        name = f"SIM-{index + 1:02}"
        target = root / name
        target.mkdir(parents=True, exist_ok=True)
        documents = {
            "invoice": target / f"ED-{index * 13 + 71}.pdf",
            "worksheet": target / f"verification-{index * 19 + 8}.xlsx",
            "domiciliation": target / f"bank-{index + 310}.pdf",
            "draft": target / f"sea-{index + 411}.pdf",
            "corrected_draft": target / f"sea-{index + 411}-revised.pdf",
            "visual": target / ("packing.png" if family % 2 else "packing.jpg"),
        }
        net = 900 + 20 * family
        gross = net + (111 if scenario == 1 else 100)
        correct_gross = net + 100
        french_layout = family in {0, 2, 4}
        issue_date = {0: "2026-10-10", 1: "2026-10-11", 2: "2026-10-09", 3: "2026-10-13"}.get(scenario)
        expected = {
            "gross": "fail" if scenario == 1 else "pass",
            "net": "pass",
            "sum": ("fail" if scenario == 1 else "needs_input" if scenario == 4 else "pass"),
            "chronology": ("fail" if scenario in {0, 2} else "needs_input" if scenario == 4 else "pass"),
            "signature": "pass" if scenario == 3 else "fail",
        }
        exporter = [
            ("gross_weight", f"{gross * 1000}", "g") if family % 2 == 0 else ("gross_weight", str(gross), "kg"),
            ("net_weight", str(net), "kg"),
        ]
        importer = [("gross_weight", str(correct_gross), "kg"), ("net_weight", str(net), "kg")]
        if scenario != 4:
            importer.append(("packaging_weight", "0.1", "t"))
        sources = native_pdf(
            documents["invoice"], "invoice", "FACTURE COMMERCIALE" if french_layout else "COMMERCIAL INVOICE",
            exporter, family, "fr" if french_layout else "en",
        )
        sources += spreadsheet(documents["worksheet"], "worksheet", importer, family, "en" if french_layout else "fr")
        sources += native_pdf(documents["domiciliation"], "domiciliation", "DOMICILIATION", [
            ("domiciliation_date", "2026-10-10", None),
        ], family, "fr")
        sources += native_pdf(documents["draft"], "draft", "DRAFT BILL OF LADING", [
            ("transport_issue_date", issue_date, None),
        ] if issue_date else [], family, "en")
        sources += native_pdf(documents["corrected_draft"], "corrected_draft", "REVISED DRAFT BILL OF LADING", [
            ("transport_issue_date", "2026-10-14", None),
        ], family, "en")
        visual(documents["visual"], scenario == 3)
        yield Case(name, family, family in {4, 5}, documents, sources, expected)


def equation_documents(root: Path) -> dict[str, Path]:
    """One cross-document mismatch that is resolved by a new workbook version."""
    root.mkdir(parents=True, exist_ok=True)
    documents = {
        "invoice": root / "rapport-brut.pdf",
        "worksheet": root / "receiving.xlsx",
        "replacement": root / "receiving-v2.xlsx",
    }
    with pymupdf.open() as packet:
        page = packet.new_page(width=520, height=390)
        page.insert_text((40, 60), "FACTURE COMMERCIALE / TEST ONLY", fontsize=14)
        page.insert_text((40, 110), "Poids brut déclaré: 1040 kg")
        page.insert_text((40, 150), "Poids brut = poids net + poids emballage")
        packet.save(documents["invoice"])
    for key, second_component in (("worksheet", 460), ("replacement", 500)):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Receiving totals"
        sheet.append(["SYNTHETIC TEST / SEA IMPORT"])
        sheet.append(["Net weight definition", "Net = component A + component B"])
        sheet.append(["Net declared", 500 + second_component, "kg"])
        sheet.append(["Component A", 500, "kg"])
        sheet.append(["Component B", second_component, "kg"])
        sheet.append(["Packaging", 40, "kg"])
        sheet.append(["Unavailable worksheet formula", "=SUM(B4:B5)"])
        workbook.save(documents[key])
        workbook.close()
    return documents
