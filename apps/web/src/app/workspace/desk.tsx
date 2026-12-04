"use client"

import { useEffect, useMemo, useState, type FormEvent } from "react"
import {
  Archive, ArchiveRestore, Boxes, FilePlus2, FolderOpen, Loader2, PackageOpen, Pencil, Search, Sparkles,
} from "lucide-react"
import { toast } from "sonner"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Switch } from "@/components/ui/switch"
import { ShimmerButton } from "@/components/ui/shimmer-button"
import { cn } from "@/lib/utils"
import { api, probe, type IntakeDocument, type Operation } from "./client"
import { OperationDocuments } from "./documents"
import type { Snapshot } from "./review-client"
import { Confirm, Empty, PageHeader, Panel, Stat, ui } from "./ui"
import { useWorkspace } from "./workspace"

const SAMPLE_FILES = [
  ["good-invoice.pdf", "exporter", "commercial_invoice"],
  ["french-invoice.pdf", "exporter", "commercial_invoice"],
  ["good-packing-list.xlsx", "importer", "packing_list"],
  ["scanned-packing-list.pdf", "importer", "packing_list"],
] as const

export function Desk() {
  const { token, account } = useWorkspace()
  const [operations, setOperations] = useState<Operation[]>()
  const [selected, setSelected] = useState("")
  const [documents, setDocuments] = useState<IntakeDocument[]>([])
  const [snapshot, setSnapshot] = useState<Snapshot>()
  const [error, setError] = useState("")
  const [creating, setCreating] = useState(false)
  const [loadingSample, setLoadingSample] = useState(false)
  const [query, setQuery] = useState("")
  const [showArchived, setShowArchived] = useState(false)
  const [editing, setEditing] = useState<Operation | null>(null)
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    void api<Operation[]>(token, "/operations", { signal: controller.signal })
      .then(setOperations)
      .catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [token])

  useEffect(() => {
    if (!selected) return
    const controller = new AbortController()
    void Promise.all([
      api<IntakeDocument[]>(token, `/operations/${selected}/documents`, { signal: controller.signal }),
      api<Snapshot>(token, `/operations/${selected}/inputs`, { signal: controller.signal }),
    ]).then(([nextDocuments, nextSnapshot]) => {
      setDocuments(nextDocuments)
      setSnapshot(nextSnapshot)
    }).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [selected, token, refresh])

  function replace(operation: Operation) {
    setOperations((current) => current?.map((item) => item.id === operation.id ? operation : item))
  }

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    setError("")
    setCreating(true)
    try {
      const operation = await api<Operation>(token, "/operations", {
        method: "POST", body: JSON.stringify({ title: data.get("title"), company: data.get("company") }),
      })
      setOperations((current) => [operation, ...(current ?? [])])
      setSelected(operation.id)
      form.reset()
      toast.success("Shipment file created")
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setCreating(false)
    }
  }

  async function loadSample() {
    setError("")
    setLoadingSample(true)
    try {
      const operation = await api<Operation>(token, "/operations", {
        method: "POST",
        body: JSON.stringify({ title: "Synthetic shipment · Casablanca → Marseille", company: "Synthetic Trading Company" }),
      })
      setOperations((current) => [operation, ...(current ?? [])])
      for (const [name, origin, documentType] of SAMPLE_FILES) {
        const response = await fetch(`/samples/${name}`, { cache: "no-store" })
        if (!response.ok) throw new Error(`The sample ${name} is missing.`)
        const uploaded = await probe(`/operations/${operation.id}/documents`, {
          method: "POST",
          body: await response.blob(),
          headers: {
            "Content-Type": "application/octet-stream",
            "X-Document-Metadata": encodeURIComponent(JSON.stringify({ filename: name, origin, document_type: documentType })),
          },
        }, token)
        if (uploaded.status !== 201) throw new Error(`${name} was not accepted: ${uploaded.text.slice(0, 120)}`)
      }
      setSelected(operation.id)
      toast.success("Sample shipment ready", { description: "Four synthetic documents were uploaded." })
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setLoadingSample(false)
    }
  }

  async function setArchived(operation: Operation, archived: boolean) {
    try {
      const next = await api<Operation>(token, `/operations/${operation.id}/${archived ? "archive" : "restore"}`, { method: "POST" })
      replace(next)
      if (archived && selected === operation.id && !showArchived) setSelected("")
      toast.success(archived ? "Shipment file archived" : "Shipment file restored")
    } catch (failure) {
      toast.error((failure as Error).message)
    }
  }

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return (operations ?? []).filter((item) => (showArchived || !item.archived_at)
      && (!needle || `${item.title} ${item.company}`.toLowerCase().includes(needle)))
  }, [operations, query, showArchived])

  const operation = operations?.find((item) => item.id === selected)
  const live = operation ? documents.filter((item) => item.operation_id === operation.id && !item.archived_at) : []
  const evidence = operation ? new Set((snapshot?.fields ?? []).map((item) => item.observation_id)).size : 0
  const archivedCount = (operations ?? []).filter((item) => item.archived_at).length
  const nextStep = !operation
    ? "Create a shipment file, or load the synthetic sample to look around."
    : operation.archived_at ? "This file is archived. Restore it to keep working."
      : live.length === 0 ? "Upload the commercial invoice and packing list."
        : evidence === 0 ? "Open a document, click Suggest fields, then confirm the values you can see."
          : "Review the import checks below, then preview and sign the report."

  return (
    <>
      <PageHeader eyebrow="Import desk" title={`Hello${account.full_name ? `, ${account.full_name.split(" ")[0]}` : ""}.`}
        intro="Keep supplier papers, your evidence, and the final checks together, one shipment file at a time."
        actions={
          <ShimmerButton type="button" onClick={() => void loadSample()} disabled={loadingSample || creating}
            background="var(--ic-ink)" shimmerColor="#B8A8EC" borderRadius="var(--radius)" className="h-10 px-4 text-sm font-semibold">
            {loadingSample ? <Loader2 className="mr-2 size-4 animate-spin" /> : <Sparkles className="mr-2 size-4" />}
            {loadingSample ? "Building sample…" : "Load sample shipment"}
          </ShimmerButton>
        } />

      {error && <div role="alert" className="mb-6 rounded-[var(--radius)] border border-ic-red/30 bg-ic-red-wash px-4 py-3 text-sm text-ic-red">{error}</div>}

      <div className="mb-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Shipment files" value={(operations ?? []).length - archivedCount} note={archivedCount ? `${archivedCount} archived` : "Active"} tone="ink" />
        <Stat label="Documents" value={live.length} note={operation ? `${live.filter((d) => d.origin === "exporter").length} supplier · ${live.filter((d) => d.origin === "importer").length} importer` : "Select a file"} tone="violet" delay={0.05} />
        <Stat label="Evidence captured" value={evidence} note="Confirmed fields with a source" tone="blue" delay={0.1} />
        <div className={cn(ui.card, "p-4")}>
          <p className="text-xs font-semibold tracking-wide text-ic-muted uppercase">Next step</p>
          <p className="mt-1.5 text-sm leading-snug">{nextStep}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,340px)_minmax(0,1fr)]">
        <div className="grid min-w-0 grid-cols-1 gap-6">
          <Panel title="Open a shipment file" description="One file per import operation.">
            <form className="grid gap-3" onSubmit={create}>
              <label className="grid gap-1.5 text-sm font-medium">Shipment or file name
                <input name="title" required maxLength={160} className={ui.input} placeholder="Spring collection · Casablanca → Marseille" />
              </label>
              <label className="grid gap-1.5 text-sm font-medium">Company
                <input name="company" required maxLength={160} className={ui.input} defaultValue={account.company} placeholder="Your import company" />
              </label>
              <button type="submit" className={ui.primary} disabled={creating}>
                {creating ? <Loader2 className="size-4 animate-spin" /> : <FilePlus2 className="size-4" />}Create shipment file
              </button>
            </form>
          </Panel>

          <Panel title="Your shipment files" delay={0.1}
            actions={<label className="flex items-center gap-2 text-xs font-medium text-ic-muted">Archived<Switch checked={showArchived} onCheckedChange={setShowArchived} /></label>}>
            <div className="relative mb-3">
              <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-ic-muted" />
              <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search files"
                aria-label="Search shipment files" className={cn(ui.input, "pl-9")} />
            </div>
            {operations === undefined ? (
              <p role="status" className="flex items-center gap-2 py-6 text-sm text-ic-muted"><Loader2 className="size-4 animate-spin" />Loading files…</p>
            ) : visible.length === 0 ? (
              <Empty icon={<Boxes className="size-5" />} title={query ? "No file matches" : "No shipment files yet"}>
                {query ? "Try another name or company." : "Create one or load the synthetic sample."}
              </Empty>
            ) : (
              <ul className="grid max-h-[460px] grid-cols-1 gap-2 overflow-y-auto">
                {visible.map((item) => (
                  <li key={item.id} className={cn("group flex items-stretch rounded-[var(--radius)] border transition",
                    selected === item.id ? "border-ic-violet bg-ic-violet-wash" : "border-border bg-white hover:border-ic-ink/30",
                    item.archived_at && "opacity-70")}>
                    <button type="button" aria-pressed={selected === item.id} onClick={() => setSelected(item.id)}
                      className="min-w-0 flex-1 px-3 py-2.5 text-left">
                      <span className="flex items-center gap-2 font-semibold">
                        <FolderOpen className="size-4 shrink-0 text-ic-violet" /><span className="truncate">{item.title}</span>
                      </span>
                      <span className="mt-0.5 block truncate text-sm text-ic-muted">
                        {item.company} · {new Date(item.created_at).toLocaleDateString()}
                        {item.archived_at && <span className="ml-1.5 rounded-full bg-ic-ochre-wash px-1.5 text-xs text-ic-ochre-text">Archived</span>}
                      </span>
                    </button>
                    <div className="flex items-center gap-0.5 pr-1.5 opacity-100 sm:opacity-0 sm:group-hover:opacity-100 sm:group-focus-within:opacity-100">
                      {!item.archived_at && (
                        <button type="button" className={ui.ghost} aria-label={`Rename ${item.title}`} onClick={() => setEditing(item)}><Pencil className="size-3.5" /></button>
                      )}
                      {item.archived_at ? (
                        <button type="button" className={ui.ghost} aria-label={`Restore ${item.title}`} onClick={() => void setArchived(item, false)}><ArchiveRestore className="size-3.5" /></button>
                      ) : (
                        <Confirm trigger={<Archive className="size-3.5" />} ariaLabel={`Archive ${item.title}`} tone="primary"
                          title="Archive this shipment file?" confirmLabel="Archive"
                          description="It leaves your active list and becomes read-only. Documents, evidence, runs and signed reports are kept, and you can restore it at any time."
                          onConfirm={() => setArchived(item, true)} />
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>

        <div className="min-w-0">
          {operation ? (
            <>
              {operation.archived_at && (
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius)] border border-ic-ochre/30 bg-ic-ochre-wash px-4 py-3 text-sm text-ic-ochre-text">
                  This shipment file is archived and read-only.
                  <button type="button" className={ui.secondary} onClick={() => void setArchived(operation, false)}><ArchiveRestore className="size-4" />Restore</button>
                </div>
              )}
              <OperationDocuments key={`${operation.id}-${operation.archived_at ?? ""}`} token={token} operation={operation}
                onChanged={() => setRefresh((value) => value + 1)} />
            </>
          ) : (
            <Panel delay={0.15}>
              <Empty icon={<PackageOpen className="size-5" />} title="Select a shipment file">
                Pick a file on the left to upload documents, capture evidence and run the import checks.
              </Empty>
            </Panel>
          )}
        </div>
      </div>

      <RenameDialog operation={editing} onClose={() => setEditing(null)} onSaved={(next) => { replace(next); setEditing(null) }} />
    </>
  )
}

function RenameDialog({ operation, onClose, onSaved }: {
  operation: Operation | null; onClose: () => void; onSaved: (operation: Operation) => void
}) {
  const { token } = useWorkspace()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!operation) return
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setError("")
    try {
      const next = await api<Operation>(token, `/operations/${operation.id}`, {
        method: "PUT", body: JSON.stringify({ title: data.get("title"), company: data.get("company") }),
      })
      toast.success("Shipment file updated")
      onSaved(next)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog open={!!operation} onOpenChange={(open) => { if (!open) { setError(""); onClose() } }}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Edit shipment file</DialogTitle>
          <DialogDescription>Rename the file or correct the company. Evidence and reports are unchanged.</DialogDescription>
        </DialogHeader>
        {operation && (
          <form id="rename-operation" onSubmit={save} className="grid gap-3">
            <label className="grid gap-1.5 text-sm font-medium">Shipment or file name
              <input name="title" required maxLength={160} defaultValue={operation.title} className={ui.input} />
            </label>
            <label className="grid gap-1.5 text-sm font-medium">Company
              <input name="company" required maxLength={160} defaultValue={operation.company} className={ui.input} />
            </label>
            {error && <p role="alert" className="text-sm text-ic-red">{error}</p>}
          </form>
        )}
        <DialogFooter>
          <button type="button" className={ui.secondary} onClick={onClose}>Cancel</button>
          <button type="submit" form="rename-operation" className={ui.primary} disabled={busy}>
            {busy && <Loader2 className="size-4 animate-spin" />}Save
          </button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
