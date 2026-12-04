import type { IntakeDocument } from "./client"

export type Box = [number, number, number, number]
export type Source =
  | { format: "pdf"; page: number; box: Box }
  | { format: "image"; box: Box }
  | { format: "xlsx"; sheet: string; cell: string }

export const fields = {
  gross_weight: "Gross weight",
  net_weight: "Net weight",
  packaging_weight: "Packaging weight",
  component_weight: "Component weight",
  domiciliation_date: "Domiciliation date",
  transport_issue_date: "Transport issue date",
  on_board_date: "On-board date",
  stamp_present: "Company stamp",
  signature_present: "Signer’s signature",
  document_reference: "Document reference",
  declared_amount: "Declared amount",
  component_amount: "Component amount",
} as const

export type FieldName = keyof typeof fields
export type ReviewStatus = "confirmed" | "unconfirmed" | "ambiguous" | "unavailable" | "excluded"
export type FindingStatus = "pass" | "fail" | "needs_input"

type Revision = {
  id: string
  observation_id: string
  revision: number
  document_id: string
  source: Source
  status: ReviewStatus
  original_reading: string | null
  reviewer_id: string
  created_at: string
}

export type FieldRevision = Revision & {
  field: FieldName
  scope: string
  entered_value: string | null
  entered_unit: string | null
  normalized: string | null
  extracted_by?: "reviewer" | "model"
  quote?: string | null
  confidence?: number | null
  alternatives?: string[]
}

export type FieldTarget = { kind: "field"; series_id: string; field: FieldName; scope: string }
export type Target = FieldTarget | { kind: "equation"; series_id: string; key: string }

export type EquationRevision = Revision & {
  key: string
  expression: string
  operation: "sum" | "difference"
  inputs: Target[]
  declared: FieldTarget
}

export type DocumentVersion = Pick<IntakeDocument,
  "id" | "series_id" | "origin" | "document_type" | "status" | "filename" | "format" | "version" | "digest">

export type Snapshot = {
  documents: DocumentVersion[]
  fields: FieldRevision[]
  equations: EquationRevision[]
}

export type Evidence = {
  document_id: string
  document_version: number
  filename: string
  origin: IntakeDocument["origin"]
  source: Source | null
  status: ReviewStatus | null
  field: FieldName | null
  scope: string | null
  original_reading: string | null
  entered_value: string | null
  entered_unit: string | null
  normalized: string | null
  field_revision_id: string | null
  equation_revision_id: string | null
  equation_expression: string | null
  equation_key: string | null
  extracted_by?: string | null
  quote?: string | null
}

export type Finding = {
  key: string
  rule_id: string
  rule_version: string
  title: string
  message: string
  blocking: boolean
  status: FindingStatus
  evidence: Evidence[]
  missing: string[]
  details: Record<string, string>
}

export type RunSummary = { id: string; operation_id: string; reviewer_id: string; created_at: string }
export type VerificationRun = RunSummary & { snapshot: Snapshot; findings: Finding[] }

export const findingStatuses: Record<FindingStatus, string> = {
  pass: "Pass", fail: "Fail", needs_input: "Needs input",
}

export const reviewStatuses: Record<ReviewStatus, string> = {
  confirmed: "Confirmed", unconfirmed: "Unconfirmed", ambiguous: "Ambiguous",
  unavailable: "Unavailable", excluded: "Excluded",
}

// Same visual language as the landing page and ./ui.tsx: paper cards, ink borders, ink buttons.
export const reviewClasses = {
  panel: "grid gap-3 rounded-[var(--radius)] border border-ic-ink/20 bg-white p-4 shadow-[10px_12px_0_-6px_var(--ic-violet-wash)] sm:p-6",
  input: "min-h-10 min-w-0 rounded-[var(--radius)] border border-input bg-white px-3 py-2 text-sm outline-none transition focus-visible:border-ic-violet focus-visible:ring-3 focus-visible:ring-ic-violet/20 disabled:opacity-60",
  button: "inline-flex h-10 items-center justify-center gap-2 justify-self-start rounded-[var(--radius)] bg-ic-ink px-4 text-sm font-semibold text-white transition hover:bg-ic-ink/85 active:translate-y-px disabled:pointer-events-none disabled:opacity-60",
}

export function pageSource(document: IntakeDocument, page = 1): Source | null {
  const pdf = document.preview.pdf?.pages.find((item) => item.page === page)
  if (pdf) return { format: "pdf", page, box: [0, 0, pdf.width, pdf.height] }
  const image = document.preview.image
  if (image) return { format: "image", box: [0, 0, image.width, image.height] }
  return null
}

export function sourceLabel(source: Source) {
  if (source.format === "xlsx") return `${source.sheet}!${source.cell}`
  const location = source.box.map((coordinate) => Number(coordinate.toFixed(1))).join(", ")
  return source.format === "pdf" ? `Page ${source.page} · [${location}]` : `Image region [${location}]`
}

export function workbookValue(document: IntakeDocument, source: Source | null) {
  if (source?.format !== "xlsx") return null
  return document.preview.xlsx?.sheets.find((sheet) => sheet.name === source.sheet)
    ?.cells.find((cell) => cell.cell === source.cell)?.value ?? null
}
