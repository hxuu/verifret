"use client"

import { useEffect, useState, type FormEvent } from "react"
import { api, apiBlob, type IntakeDocument, type Operation } from "./client"

export const panelClass = "grid gap-3 rounded-xl border border-border bg-card p-4 sm:p-6"
export const inputClass = "min-w-0 rounded-lg border border-border bg-background px-3 py-2"
export const buttonClass = "justify-self-start rounded-lg bg-ic-violet px-4 py-2 font-semibold text-white disabled:opacity-60"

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
  const path = `/operations/${operation.id}/documents`

  useEffect(() => {
    const controller = new AbortController()
    void api<IntakeDocument[]>(token, path, { signal: controller.signal })
      .then(setDocuments)
      .catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [path, token])

  function uploaded(document: IntakeDocument) {
    setDocuments((current) => [document, ...current])
    setSelected(document.id)
    setReplacement(null)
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
                  onClick={() => setSelected(item.id)}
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
        <section className={panelClass}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-bold">Preview · {document.filename} · v{document.version}</h3>
            {isCurrent && !replacement && <button type="button" className="underline"
              onClick={() => setReplacement(document)}>Replace document</button>}
          </div>
          <DocumentPreview key={document.id} token={token} path={path} document={document} />
        </section>
      )}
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

export function DocumentPreview({ token, path, document }: { token: string; path: string; document: IntakeDocument }) {
  const [page, setPage] = useState(1)
  const [image, setImage] = useState("")
  const [error, setError] = useState("")
  const pages = document.preview.pdf?.pages
  const previewPath = `${path}/${document.id}/preview?page=${page}`

  useEffect(() => {
    if (document.format === "xlsx") return
    let stopped = false
    let url = ""
    void apiBlob(token, previewPath).then((blob) => {
      if (stopped) return
      url = URL.createObjectURL(blob)
      setImage(url)
    }).catch((failure: Error) => { if (!stopped) setError(failure.message) })
    return () => {
      stopped = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [document.format, previewPath, token])

  if (document.preview.xlsx) {
    return (<div className="grid gap-4">
      {document.preview.xlsx.sheets.map((sheet) => (
        <details key={sheet.name} open={document.preview.xlsx?.sheets.length === 1}>
          <summary className="cursor-pointer font-semibold">{sheet.name}</summary>
          <table className="mt-2 w-full text-left text-sm">
            <thead><tr><th className="p-2">Cell</th><th className="p-2">Value</th></tr></thead>
            <tbody>{sheet.cells.map((cell) => (
              <tr key={cell.cell} className="border-t border-border">
                <th scope="row" className="p-2 font-mono font-normal">{cell.cell}</th>
                <td className="break-all p-2">{cell.value ?? (cell.state === "formula" ? "Formula value unavailable" : "Unavailable")}</td>
              </tr>
            ))}</tbody>
          </table>
        </details>
      ))}
    </div>)
  }

  const source = pages?.find((item) => item.page === page)
  return (
    <div className="grid gap-3">
      {pages && <label className="flex items-center gap-2">Page
        <select value={page} className={inputClass} onChange={(event) => {
          setImage("")
          setError("")
          setPage(Number(event.target.value))
        }}>
          {pages.map((item) => <option key={item.page} value={item.page}>{item.page}</option>)}
        </select>
      </label>}
      {error && <p role="alert" className="text-ic-red">{error}</p>}
      {!image && !error && <p role="status">Loading safe preview…</p>}
      {image && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={image} alt={pages ? `Preview page ${page}` : "Document preview"} className="max-h-[70vh] max-w-full justify-self-start border border-border object-contain" />
      )}
      {source?.text && <details>
        <summary className="cursor-pointer font-semibold">Native page text</summary>
        <pre className="max-h-80 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-background p-3 text-sm">{source.text}</pre>
        {source.text_truncated && <p>Text preview shortened. Use the page image for other locations.</p>}
      </details>}
      {source && !source.text && <p className="text-sm text-ic-muted">No native text on this page. Use the page image for visual review.</p>}
    </div>
  )
}
