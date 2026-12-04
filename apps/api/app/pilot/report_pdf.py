"""Render the document and evidence versions recorded by an immutable run."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from .acknowledgments import AcknowledgmentView
from .review_routes import RunView
from .review_types import EquationTarget, ImageSource, PDFSource, Target, WorkbookSource

pdfmetrics.registerFont(TTFont("ReportSans", "Vera.ttf"))
pdfmetrics.registerFont(TTFont("ReportSansBold", "VeraBd.ttf"))

_STYLES = getSampleStyleSheet()
for name, font in (
    ("Title", "ReportSansBold"), ("Heading2", "ReportSansBold"), ("BodyText", "ReportSans"),
):
    _STYLES[name].fontName = font
_STYLES["Heading2"].textColor = colors.HexColor("#4c3484")
_SMALL = ParagraphStyle(
    "Evidence", parent=_STYLES["BodyText"], fontSize=8.5, leading=12, leftIndent=10,
)
_STATUSES = {"pass": "Pass", "fail": "Fail", "needs_input": "Needs input"}


def _safe_text(value: str) -> str:
    return escape("".join(character if character >= " " else " " for character in value))


def _source_text(source: PDFSource | ImageSource | WorkbookSource | None) -> str:
    if source is None:
        return "Document"
    if isinstance(source, WorkbookSource):
        return f"Cell {source.sheet}!{source.cell}"
    prefix = f"PDF page {source.page}" if isinstance(source, PDFSource) else "Image"
    return f"{prefix}, region ({', '.join(f'{value:g}' for value in source.box)})"


def _target_text(target: Target) -> str:
    if isinstance(target, EquationTarget):
        return f"document series {target.series_id}, equation {target.key}"
    return f"document series {target.series_id}, field {target.field}, scope {target.scope}"


def render_report(
    run: RunView, title: str, company: str, acknowledgments: tuple[AcknowledgmentView, ...],
) -> bytes:
    result = BytesIO()
    document = SimpleDocTemplate(
        result, pagesize=A4, title="Verifret verification report", author="Verifret",
    )
    story = []

    def add(value: str, style="BodyText"):
        paragraph_style = _SMALL if style == "Evidence" else _STYLES[style]
        story.append(Paragraph(_safe_text(value), paragraph_style))

    add("Verification report", "Title")
    add("Synthetic pilot. Findings document the review status for this run.")
    add(f"{title} · {company}")
    add(f"Run {run.id} · {run.created_at.isoformat()} · Reviewer {run.reviewer_id}", "Evidence")
    add("Findings", "Heading2")

    acknowledgment_by_key = {item.finding_key: item for item in acknowledgments}
    for finding in run.findings:
        designation = " · Shipment blocker" if finding.blocking else ""
        add(f"{finding.title} · {_STATUSES[finding.status]}{designation}")
        add(f"{finding.rule_id} · Version {finding.rule_version}", "Evidence")
        add(finding.message, "Evidence")
        for label, value in finding.details.items():
            add(f"{label.replace('_', ' ').capitalize()} · {value}", "Evidence")
        for missing in finding.missing:
            add(f"Input needed · {missing}", "Evidence")
        if acknowledgment := acknowledgment_by_key.get(finding.key):
            add(f"Acknowledgment · {acknowledgment.reason}", "Evidence")
            add(f"Reviewer {acknowledgment.reviewer_id} · {acknowledgment.created_at.isoformat()}", "Evidence")
        for evidence in finding.evidence:
            add(f"{evidence.origin.capitalize()} · {evidence.filename} · v{evidence.document_version}"
                f" · {_source_text(evidence.source)}", "Evidence")
            if evidence.field_revision_id:
                add(f"{evidence.field} · Field revision {evidence.field_revision_id}", "Evidence")
            if evidence.equation_revision_id:
                add(f"{evidence.equation_expression} · Equation revision {evidence.equation_revision_id}", "Evidence")
        story.append(Spacer(1, 5))

    add("Document versions", "Heading2")
    documents = {item.id: item for item in run.snapshot.documents}
    for item in documents.values():
        add(f"{item.origin.capitalize()} · {item.filename} · v{item.version} · {item.document_type}"
            + (f" · {item.status}" if item.status else ""))
        add(f"Document {item.id} · Series {item.series_id} · SHA-256 {item.digest}", "Evidence")

    if run.snapshot.fields:
        add("Field revisions", "Heading2")
    for field in run.snapshot.fields:
        source_doc = documents[field.document_id]
        add(f"{field.field} · {source_doc.filename} · v{source_doc.version} · Revision {field.revision}")
        add(f"{_source_text(field.source)} · Scope {field.scope} · {field.status}", "Evidence")
        add(f"Field revision {field.id} · Reviewer {field.reviewer_id} · {field.created_at.isoformat()}", "Evidence")
        if field.original_reading is not None:
            add(f"Original reading · {field.original_reading}", "Evidence")
        if field.entered_value is not None:
            add(f"Reviewed value · {field.entered_value} {field.entered_unit or ''}", "Evidence")
        if field.normalized is not None:
            unit = " kg" if field.field.endswith("_weight") else ""
            add(f"Normalized value · {field.normalized}{unit}", "Evidence")

    if run.snapshot.equations:
        add("Equation revisions and references", "Heading2")
    for equation in run.snapshot.equations:
        source_doc = documents[equation.document_id]
        add(f"{equation.key} · {source_doc.filename} · v{source_doc.version} · Revision {equation.revision}")
        add(f"{_source_text(equation.source)} · {equation.status}", "Evidence")
        add(f"{equation.expression} · Equation revision {equation.id}", "Evidence")
        add(f"Reviewer {equation.reviewer_id} · {equation.created_at.isoformat()}", "Evidence")
        if equation.original_reading is not None:
            add(f"Original reading · {equation.original_reading}", "Evidence")
        add(f"Arithmetic · {equation.operation}", "Evidence")
        for index, target in enumerate(equation.inputs, start=1):
            add(f"Input {index} · {_target_text(target)}", "Evidence")
        add(f"Declared result · {_target_text(equation.declared)}", "Evidence")

    def page_number(canvas, template):
        canvas.setFont("ReportSans", 8)
        canvas.setFillColor(colors.HexColor("#524961"))
        canvas.drawString(template.leftMargin, 35, "Verifret · Synthetic pilot")
        canvas.drawRightString(A4[0] - template.rightMargin, 35, str(template.page))

    document.build(story, onFirstPage=page_number, onLaterPages=page_number)
    return result.getvalue()
