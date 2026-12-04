"use client"

import { useEffect, useRef, useState, type FormEvent, type PointerEvent } from "react"
import { api, apiBlob, type IntakeDocument, type Operation } from "./client"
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

export function OperationDocuments({ token, operation }: { token: string; operation: Operation }) {
  const [documents, setDocuments] = useState<IntakeDocument[]>([])
  const [selected, setSelected] = useState("")
  const [error, setError] = useState("")
  const [replacement, setReplacement] = useState<IntakeDocument | null>(null)
  const operationPath = `/operations/${operation.id}`
  const path = `${operationPath}/documents`
  const [source, setSource] = useState<Source | null>(null)
  const [snapshot, setSnapshot] = useState<Snapshot>()
  const [inputChange, setInputChange] = useState(0)
  const preview = useRef<HTMLElement>(null)

  useEffect(() => {
    const controller = new AbortController()
    void api<IntakeDocument[]>(token, path, { signal: controller.signal })
      .then(setDocuments)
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
  }

  function selectDocument(document: IntakeDocument, location?: Source) {
    setSelected(document.id)
    setSource(location ?? pageSource(document))
  }

  function showEvidence(documentId: string, location: Source) {
    const item = documents.find((entry) => entry.id === documentId)
    if (!item) return
    selectDocument(item, location)
    requestAnimationFrame(() => preview.current?.scrollIntoView({ block: "start" }))
  }

  function uploaded(document: IntakeDocument) {
    setDocuments((current) => [document, ...current])
    selectDocument(document)
    setReplacement(null)
    revised()
  }

  const document = documents.find((item) => item.id === selected)
  const isCurrent = document && !documents.some((item) => item.series_id === document.series_id && item.version > document.version)
  return (
    <section className="grid gap-4">
      <h2 className="text-2xl font-bold">{operation.title} <span className="text-base font-normal text-ic-muted">{operation.company}</span></h2>
      {error && <p role="alert" className="text-ic-red">{error}</p>}
      <div className="grid items-start gap-4 md:grid-cols-2">
        <UploadForm key={replacement?.id ?? "new"} token={token} path={path}
          replacement={replacement} onUploaded={uploaded} onCancel={() => setReplacement(null)} />
        <section className={panelClass} aria-label="Operation documents">
          {(["exporter", "importer"] as const).map((origin) => (
            <div key={origin} className="grid gap-2">
              <h3 className="font-bold capitalize">{origin} documents</h3>
              {documents.filter((item) => item.origin === origin).map((item) => (
                <button type="button" key={item.id} aria-pressed={selected === item.id}
                  onClick={() => selectDocument(item)}
                  className="overflow-hidden break-words rounded-lg border border-border px-3 py-2 text-left aria-pressed:border-ic-violet aria-pressed:bg-ic-violet-wash">
                  <span className="block font-semibold">{item.filename}</span>
                  <span className="text-sm text-ic-muted">
                    {documentTitle(item)} · {item.status ? `${item.status} · ` : ""}v{item.version}
                  </span>
                </button>
              ))}
              {!documents.some((item) => item.origin === origin) && <p className="text-sm text-ic-muted">No documents uploaded.</p>}
            </div>
          ))}
        </section>
      </div>
      {document && (
        <section ref={preview} className={panelClass}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="break-all font-bold">Preview · {document.filename} · v{document.version}</h3>
            {isCurrent && !replacement && <button type="button" className="underline"
              onClick={() => setReplacement(document)}>Replace document</button>}
          </div>
          <div key={document.id} className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
            <DocumentPreview token={token} path={path} document={document} source={source} onSource={setSource} />
            <DocumentObservations token={token} operationPath={operationPath} document={document}
              source={source} onSource={setSource} snapshot={snapshot} readOnly={!isCurrent} onSaved={revised} />
          </div>
        </section>
      )}
      <VerificationResults token={token} operationPath={operationPath} onEvidence={showEvidence} />
    </section>
  )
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
  const [documentType, setDocumentType] = useState(replacement?.document_type ?? "domiciliation")

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    const file = data.get("file")
    if (!(file instanceof File) || !file.size) return
    if (file.size > 10 * 1024 * 1024) {
      setError("Files must be 10 MB or smaller.")
      return
    }
    setBusy(true)
    setError("")
    try {
      const metadata = {
        filename: file.name,
        origin: replacement?.origin ?? data.get("origin"),
        document_type: documentType,
        status: data.get("status") || null,
        replaces: replacement?.id,
      }
      const uploaded = await api<IntakeDocument>(token, path, {
        method: "POST",
        body: file,
        headers: {
          "Content-Type": "application/octet-stream",
          "X-Document-Metadata": encodeURIComponent(JSON.stringify(metadata)),
        },
      })
      form.reset()
      setDocumentType("domiciliation")
      onUploaded(uploaded)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className={panelClass} onSubmit={upload}>
      <h3 className="font-bold">{replacement ? `Replace ${replacement.filename}` : "Upload a document"}</h3>
      <label className="grid gap-1">Origin
        <select name="origin" defaultValue={replacement?.origin ?? "exporter"} disabled={!!replacement} className={inputClass}>
          <option value="exporter">Exporter</option>
          <option value="importer">Importer</option>
        </select>
      </label>
      <label className="grid gap-1">Document type
        <select name="document_type" value={documentType} disabled={!!replacement} className={inputClass}
          onChange={(event) => setDocumentType(event.target.value)}>
          {Object.entries(documentTypes).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
      </label>
      <label className="grid gap-1">Status
        <select name="status" defaultValue={replacement?.status ?? ""} required={documentType === "bill_of_lading"} className={inputClass}>
          <option value="">Not applicable</option>
          <option value="draft">Draft</option>
          <option value="final">Final</option>
        </select>
      </label>
      <label className="grid gap-1">Document file
        <input name="file" type="file" required accept=".pdf,.xlsx,.jpg,.jpeg,.png" className={inputClass} />
      </label>
      {error && <p role="alert" className="text-ic-red">{error}</p>}
      <div className="flex flex-wrap items-center gap-4">
        <button type="submit" className={buttonClass} disabled={busy}>{busy ? "Processing…" : "Upload document"}</button>
        {replacement && <button type="button" onClick={onCancel} className="underline">Cancel replacement</button>}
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
