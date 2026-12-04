"use client"

import { useCallback, useEffect, useRef, useState, type FormEvent, type PointerEvent } from "react"
import { useDropzone, type FileRejection } from "react-dropzone"
import {
  Archive, ArchiveRestore, Download, FileSpreadsheet, FileText, ImageIcon, Loader2, RefreshCcw, UploadCloud, X,
} from "lucide-react"
import { toast } from "sonner"
import { Switch } from "@/components/ui/switch"
import { cn } from "@/lib/utils"
import { api, apiBlob, type IntakeDocument, type Operation } from "./client"
import { Confirm, Empty, Panel, ui } from "./ui"
import { DocumentObservations } from "./observations"
import { pageSource, reviewClasses, type Box, type Snapshot, type Source } from "./review-client"
import { VerificationResults } from "./review-results"

export const { panel: panelClass, input: inputClass, button: buttonClass } = reviewClasses

export const documentTypes = {
  domiciliation: "Domiciliation",
  bill_of_lading: "Bill of lading",
  commercial_invoice: "Commercial invoice",
  packing_list: "Packing list",
  other: "Other",
} as const

function documentTitle(document: IntakeDocument) {
  return documentTypes[document.document_type as keyof typeof documentTypes] ?? document.document_type
}

export function OperationDocuments({ token, operation, onChanged }: {
  token: string; operation: Operation; onChanged?: () => void
}) {
  const [documents, setDocuments] = useState<IntakeDocument[]>([])
  const [loaded, setLoaded] = useState(false)
  const [selected, setSelected] = useState("")
  const [error, setError] = useState("")
  const [replacement, setReplacement] = useState<IntakeDocument | null>(null)
  const [showArchived, setShowArchived] = useState(false)
  const operationPath = `/operations/${operation.id}`
  const path = `${operationPath}/documents`
  const [source, setSource] = useState<Source | null>(null)
  const [snapshot, setSnapshot] = useState<Snapshot>()
  const [inputChange, setInputChange] = useState(0)
  const preview = useRef<HTMLElement>(null)
  const archivedFile = !!operation.archived_at

  useEffect(() => {
    const controller = new AbortController()
    void api<IntakeDocument[]>(token, path, { signal: controller.signal })
      .then((next) => { setDocuments(next); setLoaded(true) })
      .catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [path, token])

  useEffect(() => {
    const controller = new AbortController()
    void api<Snapshot>(token, `${operationPath}/inputs`, { signal: controller.signal })
      .then(setSnapshot)
      .catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [inputChange, operationPath, token])

  function revised() {
    setInputChange((previous) => previous + 1)
    onChanged?.()
  }

  function selectDocument(document: IntakeDocument, location?: Source) {
    setSelected(document.id)
    setSource(location ?? pageSource(document))
  }

  function showEvidence(documentId: string, location: Source) {
    const item = documents.find((entry) => entry.id === documentId)
    if (!item) return
    selectDocument(item, location)
    requestAnimationFrame(() => preview.current?.scrollIntoView({ block: "start", behavior: "smooth" }))
  }

  function uploaded(document: IntakeDocument) {
    setDocuments((current) => [document, ...current])
    selectDocument(document)
    setReplacement(null)
    revised()
    toast.success(`${document.filename} uploaded`, { description: `${documentTitle(document)} · v${document.version}` })
  }

  async function setArchived(document: IntakeDocument, archived: boolean) {
    try {
      const versions = await api<IntakeDocument[]>(token, `${path}/${document.id}/${archived ? "archive" : "restore"}`, { method: "POST" })
      const byId = new Map(versions.map((item) => [item.id, item]))
      setDocuments((current) => current.map((item) => byId.get(item.id) ?? item))
      if (archived && versions.some((item) => item.id === selected) && !showArchived) setSelected("")
      if (replacement && versions.some((item) => item.id === replacement.id)) setReplacement(null)
      revised()
      toast.success(archived ? "Document withdrawn" : "Document restored")
    } catch (failure) {
      toast.error((failure as Error).message)
    }
  }

  async function download(document: IntakeDocument) {
    try {
      const blob = await apiBlob(token, `${path}/${document.id}/original`)
      const url = URL.createObjectURL(blob)
      const link = window.document.createElement("a")
      link.href = url
      link.download = document.filename
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (failure) {
      toast.error((failure as Error).message)
    }
  }

  const visible = documents.filter((item) => showArchived || !item.archived_at)
  const document = documents.find((item) => item.id === selected)
  const isCurrent = document && !document.archived_at
    && !documents.some((item) => item.series_id === document.series_id && item.version > document.version)
  const archivedCount = documents.filter((item) => item.archived_at).length

  return (
    <section className="grid min-w-0 grid-cols-1 gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="font-wide text-xs font-bold tracking-[.16em] text-ic-blue-text uppercase">Shipment file</p>
          <h2 className="font-semi text-2xl font-bold">{operation.title}</h2>
          <p className="text-sm text-ic-muted">{operation.company}</p>
        </div>
      </div>
      {error && <p role="alert" className="rounded-[var(--radius)] border border-ic-red/30 bg-ic-red-wash px-4 py-3 text-sm text-ic-red">{error}</p>}
      <div className="grid grid-cols-1 items-start gap-6 2xl:grid-cols-2">
        {archivedFile ? (
          <Panel title="Uploads are paused" description="Restore the shipment file to add or replace documents.">
            <Empty icon={<Archive className="size-5" />} title="Archived file">Everything here stays readable.</Empty>
          </Panel>
        ) : (
          <UploadForm key={replacement?.id ?? "new"} token={token} path={path}
            replacement={replacement} onUploaded={uploaded} onCancel={() => setReplacement(null)} />
        )}
        <Panel title="Documents" delay={0.1} description={`${documents.length - archivedCount} active${archivedCount ? ` · ${archivedCount} withdrawn` : ""}`}
          actions={archivedCount > 0 && <label className="flex items-center gap-2 text-xs font-medium text-ic-muted">Withdrawn<Switch checked={showArchived} onCheckedChange={setShowArchived} /></label>}>
          <section aria-label="Operation documents" className="grid gap-5">
            {!loaded && !error && <p role="status" className="flex items-center gap-2 text-sm text-ic-muted"><Loader2 className="size-4 animate-spin" />Loading documents…</p>}
            {(["exporter", "importer"] as const).map((origin) => (
              <div key={origin} className="grid gap-2">
                <h3 className="text-xs font-bold tracking-wide text-ic-muted uppercase">{origin === "exporter" ? "Supplier (exporter)" : "Importer"} documents</h3>
                {visible.filter((item) => item.origin === origin).map((item) => (
                  <div key={item.id} className={cn("group flex items-stretch rounded-[var(--radius)] border transition",
                    selected === item.id ? "border-ic-violet bg-ic-violet-wash" : "border-border bg-white hover:border-ic-ink/30",
                    item.archived_at && "opacity-60")}>
                    <button type="button" aria-pressed={selected === item.id} onClick={() => selectDocument(item)}
                      className="flex min-w-0 flex-1 items-center gap-3 px-3 py-2.5 text-left">
                      <FormatIcon format={item.format} />
                      <span className="min-w-0">
                        <span className="block truncate font-semibold">{item.filename}</span>
                        <span className="text-sm text-ic-muted">
                          {documentTitle(item)} · {item.status ? `${item.status} · ` : ""}v{item.version}
                          {item.archived_at && " · withdrawn"}
                        </span>
                      </span>
                    </button>
                    <div className="flex items-center gap-0.5 pr-1.5">
                      <button type="button" className={ui.ghost} aria-label={`Download ${item.filename}`} title="Download original"
                        onClick={() => void download(item)}><Download className="size-3.5" /></button>
                      {!archivedFile && (item.archived_at ? (
                        <button type="button" className={ui.ghost} aria-label={`Restore ${item.filename}`} title="Restore"
                          onClick={() => void setArchived(item, false)}><ArchiveRestore className="size-3.5" /></button>
                      ) : (
                        <Confirm trigger={<Archive className="size-3.5" />} ariaLabel={`Withdraw ${item.filename}`} tone="primary"
                          title={`Withdraw ${item.filename}?`} confirmLabel="Withdraw"
                          description="Every version of this document leaves the current checks. Past runs and signed reports keep their snapshot, and you can restore it."
                          onConfirm={() => setArchived(item, true)} />
                      ))}
                    </div>
                  </div>
                ))}
                {loaded && !visible.some((item) => item.origin === origin) && <p className="text-sm text-ic-muted">No documents uploaded.</p>}
              </div>
            ))}
          </section>
        </Panel>
      </div>
      <VerificationResults token={token} operationPath={operationPath} onEvidence={showEvidence} onChanged={revised} />
      {document && (
        <section ref={preview} className={cn(ui.card, "grid scroll-mt-20 gap-4 p-5 sm:p-6")}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semi break-all text-lg font-bold">Preview · {document.filename} · v{document.version}</h3>
            <div className="flex flex-wrap gap-2">
              <button type="button" className={ui.secondary} onClick={() => void download(document)}><Download className="size-4" />Original</button>
              {isCurrent && !replacement && !archivedFile && <button type="button" className={ui.secondary}
                onClick={() => setReplacement(document)}><RefreshCcw className="size-4" />Replace document</button>}
            </div>
          </div>
          <div key={document.id} className="grid grid-cols-1 gap-6 2xl:grid-cols-2">
            <DocumentPreview token={token} path={path} document={document} source={source} onSource={setSource} />
            <DocumentObservations token={token} operationPath={operationPath} document={document}
              source={source} onSource={setSource} snapshot={snapshot} readOnly={!isCurrent || archivedFile} onSaved={revised} />
          </div>
        </section>
      )}
    </section>
  )
}

function FormatIcon({ format }: { format: IntakeDocument["format"] }) {
  const Icon = format === "xlsx" ? FileSpreadsheet : format === "pdf" ? FileText : ImageIcon
  return <span className={cn("grid size-9 shrink-0 place-items-center rounded-md",
    format === "xlsx" ? "bg-ic-tint text-ic-blue-text" : format === "pdf" ? "bg-ic-red-wash text-ic-red" : "bg-ic-ochre-wash text-ic-ochre-text")}>
    <Icon className="size-4" /></span>
}

const ACCEPT = {
  "application/pdf": [".pdf"],
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"],
  "image/jpeg": [".jpg", ".jpeg"],
  "image/png": [".png"],
}
const MAX_BYTES = 10 * 1024 * 1024

function guessType(name: string): keyof typeof documentTypes {
  const lower = name.toLowerCase()
  if (/(packing|colisage)/.test(lower)) return "packing_list"
  if (/(invoice|facture)/.test(lower)) return "commercial_invoice"
  if (/(lading|connaissement|\bbl\b|b\/l)/.test(lower)) return "bill_of_lading"
  if (/domicil/.test(lower)) return "domiciliation"
  return "other"
}

function UploadForm({ token, path, replacement, onUploaded, onCancel }: {
  token: string
  path: string
  replacement: IntakeDocument | null
  onUploaded: (document: IntakeDocument) => void
  onCancel: () => void
}) {
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const [file, setFile] = useState<File | null>(null)
  const [documentType, setDocumentType] = useState(replacement?.document_type ?? "domiciliation")
  const [typeTouched, setTypeTouched] = useState(false)

  const onDrop = useCallback((accepted: File[], rejected: FileRejection[]) => {
    setError("")
    if (rejected.length) {
      const code = rejected[0].errors[0]?.code
      setError(code === "file-too-large" ? "Files must be 10 MB or smaller."
        : code === "file-invalid-type" ? "Use a PDF, XLSX, JPEG or PNG file." : "Drop one file at a time.")
      return
    }
    const next = accepted[0]
    if (!next) return
    setFile(next)
    if (!replacement && !typeTouched) setDocumentType(guessType(next.name))
  }, [replacement, typeTouched])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop, accept: ACCEPT, maxSize: MAX_BYTES, multiple: false, noClick: false,
  })

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    const chosen = file
    if (!chosen || !chosen.size) return setError("Choose a file to upload.")
    if (chosen.size > MAX_BYTES) return setError("Files must be 10 MB or smaller.")
    if (documentType === "bill_of_lading" && !data.get("status")) return setError("Choose draft or final for a bill of lading.")
    setBusy(true)
    setError("")
    try {
      const metadata = {
        filename: chosen.name,
        origin: replacement?.origin ?? data.get("origin"),
        document_type: documentType,
        status: data.get("status") || null,
        replaces: replacement?.id,
      }
      const uploaded = await api<IntakeDocument>(token, path, {
        method: "POST",
        body: chosen,
        headers: {
          "Content-Type": "application/octet-stream",
          "X-Document-Metadata": encodeURIComponent(JSON.stringify(metadata)),
        },
      })
      form.reset()
      setFile(null)
      setTypeTouched(false)
      setDocumentType("domiciliation")
      onUploaded(uploaded)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className={cn(ui.card, "grid gap-4 p-5 sm:p-6")} onSubmit={upload}>
      <div>
        <h3 className="font-semi text-lg font-bold">{replacement ? `Replace ${replacement.filename}` : "Upload a document"}</h3>
        <p className="text-sm text-ic-muted">{replacement ? "The new file becomes the next version. Evidence on older versions stays in the history." : "PDF, XLSX, JPEG or PNG, up to 10 MB."}</p>
      </div>
      <div {...getRootProps({
        className: cn("relative grid cursor-pointer place-items-center gap-2 rounded-[var(--radius)] border-2 border-dashed px-4 py-7 text-center transition",
          isDragActive ? "scale-[1.01] border-ic-violet bg-ic-violet-wash" : file ? "border-ic-blue/50 bg-ic-tint" : "border-ic-ink/20 bg-ic-paper hover:border-ic-violet/60"),
      })}>
        <input {...getInputProps({ name: "file", "aria-label": "Document file" })} />
        <UploadCloud className={cn("size-8 transition", isDragActive ? "text-ic-violet" : "text-ic-muted")} aria-hidden />
        {file ? (
          <p className="text-sm"><span className="font-semibold">{file.name}</span> <span className="text-ic-muted">· {(file.size / 1024).toFixed(0)} KB</span></p>
        ) : (
          <p className="text-sm text-ic-muted"><span className="font-semibold text-ic-ink">Drop a file here</span> or click to browse</p>
        )}
        {file && <button type="button" className={cn(ui.ghost, "absolute top-2 right-2")} aria-label="Remove file"
          onClick={(event) => { event.stopPropagation(); setFile(null) }}><X className="size-4" /></button>}
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="grid gap-1.5 text-sm font-medium">Origin
          <select name="origin" defaultValue={replacement?.origin ?? "exporter"} disabled={!!replacement} className={ui.input}>
            <option value="exporter">Exporter</option>
            <option value="importer">Importer</option>
          </select>
        </label>
        <label className="grid gap-1.5 text-sm font-medium">Document type
          <select name="document_type" value={documentType} disabled={!!replacement} className={ui.input}
            onChange={(event) => { setTypeTouched(true); setDocumentType(event.target.value) }}>
            {Object.entries(documentTypes).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select>
        </label>
        <label className="grid gap-1.5 text-sm font-medium">Status
          <select name="status" defaultValue={replacement?.status ?? ""} required={documentType === "bill_of_lading"} className={ui.input}>
            <option value="">Not applicable</option>
            <option value="draft">Draft</option>
            <option value="final">Final</option>
          </select>
        </label>
      </div>
      {error && <p role="alert" className="text-sm text-ic-red">{error}</p>}
      <div className="flex flex-wrap items-center gap-3">
        <button type="submit" className={ui.primary} disabled={busy || !file}>
          {busy ? <Loader2 className="size-4 animate-spin" /> : <UploadCloud className="size-4" />}{busy ? "Processing…" : "Upload document"}
        </button>
        {replacement && <button type="button" onClick={onCancel} className={ui.secondary}>Cancel replacement</button>}
      </div>
    </form>
  )
}

export function DocumentPreview({ token, path, document, source, onSource }: {
  token: string; path: string; document: IntakeDocument
  source: Source | null; onSource: (source: Source) => void
}) {
  const [image, setImage] = useState<{ path: string; url: string }>()
  const [failure, setFailure] = useState<{ path: string; message: string }>()
  const pointerStart = useRef<[number, number] | null>(null)
  const page = source?.format === "pdf" ? source.page : 1
  const pages = document.preview.pdf?.pages
  const previewPath = `${path}/${document.id}/preview?page=${page}`

  useEffect(() => {
    if (document.format === "xlsx") return
    let stopped = false
    let url = ""
    void apiBlob(token, previewPath).then((blob) => {
      if (stopped) return
      url = URL.createObjectURL(blob)
      setImage({ path: previewPath, url })
    }).catch((error: Error) => {
      if (!stopped) setFailure({ path: previewPath, message: error.message })
    })
    return () => {
      stopped = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [document.format, previewPath, token])

  if (document.preview.xlsx) {
    return (<div className="grid max-h-[65vh] gap-4 overflow-auto">
      {document.preview.xlsx.sheets.map((sheet) => (
        <details key={sheet.name} open={document.preview.xlsx?.sheets.length === 1 ||
          (source?.format === "xlsx" && source.sheet === sheet.name)}>
          <summary className="cursor-pointer font-semibold">{sheet.name}</summary>
          <table className="mt-2 w-full text-left text-sm">
            <thead><tr><th className="p-2">Cell</th><th className="p-2">Value</th></tr></thead>
            <tbody>{sheet.cells.map((cell) => {
              const current = source?.format === "xlsx" && source.sheet === sheet.name && source.cell === cell.cell
              return <tr key={cell.cell} className={`border-t border-border ${current ? "bg-ic-violet-wash" : ""}`}>
                <th scope="row" className="p-2 font-mono font-normal">
                  <button type="button" className="underline" aria-label={`Select ${cell.cell}`} aria-pressed={current}
                    onClick={() => onSource({ format: "xlsx", sheet: sheet.name, cell: cell.cell })}>{cell.cell}</button>
                </th>
                <td className="break-all p-2">{cell.value ?? (cell.state === "formula" ? "Formula value unavailable" : "Unavailable")}</td>
              </tr>
            })}</tbody>
          </table>
        </details>
      ))}
    </div>)
  }

  const pdfPage = pages?.find((item) => item.page === page)
  const size = pdfPage ?? document.preview.image
  const box = source?.format === "pdf" || source?.format === "image" ? source.box : null
  const imageUrl = image?.path === previewPath ? image.url : ""
  const error = failure?.path === previewPath ? failure.message : ""

  function pointerPosition(event: PointerEvent<HTMLDivElement>): [number, number] {
    const bounds = event.currentTarget.getBoundingClientRect()
    const relative = (position: number, limit: number) => Math.max(0, Math.min(1, position / limit))
    return [
      Number((relative(event.clientX - bounds.left, bounds.width) * (size?.width ?? 0)).toFixed(2)),
      Number((relative(event.clientY - bounds.top, bounds.height) * (size?.height ?? 0)).toFixed(2)),
    ]
  }

  function finishSelection(event: PointerEvent<HTMLDivElement>) {
    const start = pointerStart.current
    pointerStart.current = null
    if (!start || !size) return
    const end = pointerPosition(event)
    const selected: Box = [Math.min(start[0], end[0]), Math.min(start[1], end[1]),
      Math.min(size.width, Math.max(start[0], end[0])), Math.min(size.height, Math.max(start[1], end[1]))]
    if (selected[0] >= selected[2] || selected[1] >= selected[3]) return
    onSource(pdfPage ? { format: "pdf", page, box: selected } : { format: "image", box: selected })
  }

  return (
    <div className="grid content-start gap-3">
      {pages && <label className="flex items-center gap-2">Page
        <select aria-label="Page" value={page} className={inputClass} onChange={(event) => {
          const nextSource = pageSource(document, Number(event.target.value))
          if (nextSource) onSource(nextSource)
        }}>
          {pages.map((item) => <option key={item.page} value={item.page}>{item.page}</option>)}
        </select>
      </label>}
      {error && <p role="alert" className="text-ic-red">{error}</p>}
      {!imageUrl && !error && <p role="status">Loading safe preview…</p>}
      {imageUrl && size && <>
        <p className="text-sm text-ic-muted">Drag on the preview to select a source region.</p>
        <div className="relative w-fit max-w-full cursor-crosshair touch-none select-none ring-1 ring-border"
          onPointerDown={(event) => {
            pointerStart.current = pointerPosition(event)
            event.currentTarget.setPointerCapture(event.pointerId)
          }}
          onPointerUp={finishSelection}
          onPointerCancel={() => { pointerStart.current = null }}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={imageUrl} alt={pages ? `Preview page ${page}` : "Document preview"} draggable={false}
            className="block max-h-[70vh] max-w-full object-contain" />
          {box && <span aria-hidden="true" className="pointer-events-none absolute border-2 border-ic-violet"
            style={{ left: `${box[0] / size.width * 100}%`, top: `${box[1] / size.height * 100}%`,
              width: `${(box[2] - box[0]) / size.width * 100}%`, height: `${(box[3] - box[1]) / size.height * 100}%` }} />}
        </div>
      </>}
      {pdfPage?.text && <details>
        <summary className="cursor-pointer font-semibold">Native page text</summary>
        <pre className="max-h-80 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-background p-3 text-sm">{pdfPage.text}</pre>
        {pdfPage.text_truncated && <p>Text preview shortened. Use the page image for other locations.</p>}
      </details>}
      {pdfPage && !pdfPage.text && <p className="text-sm text-ic-muted">No native text on this page. Use the page image for visual review.</p>}
    </div>
  )
}
