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

export const reviewClasses = {
  panel: "grid gap-3 rounded-xl border border-border bg-card p-4 sm:p-6",
  input: "min-w-0 rounded-lg border border-border bg-background px-3 py-2",
  button: "justify-self-start rounded-lg bg-ic-violet px-4 py-2 font-semibold text-white disabled:opacity-60",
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
