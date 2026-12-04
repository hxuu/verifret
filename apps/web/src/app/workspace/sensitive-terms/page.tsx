"use client"

import { useEffect, useMemo, useState, type FormEvent } from "react"
import { AnimatePresence, motion } from "motion/react"
import { Check, EyeOff, Loader2, Pencil, Plus, Search, ShieldCheck, Trash2, Wand2, X } from "lucide-react"
import { toast } from "sonner"
import { cn } from "@/lib/utils"
import { api, type RedactionTerm } from "../client"
import { Confirm, Empty, PageHeader, Panel, ui } from "../ui"
import { useWorkspace } from "../workspace"

const MAX_TERMS = 200

function split(raw: string) {
  const seen = new Set<string>()
  return raw.split(/[\n,;]+/).map((item) => item.replace(/\s+/g, " ").trim()).filter((item) => {
    const key = item.toLowerCase()
    if (item.length < 2 || item.length > 120 || seen.has(key)) return false
    seen.add(key)
    return true
  })
}

export default function SensitiveTermsPage() {
  const { token } = useWorkspace()
  const [terms, setTerms] = useState<RedactionTerm[]>()
  const [draft, setDraft] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [query, setQuery] = useState("")
  const [editing, setEditing] = useState<{ id: string; value: string } | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    void api<RedactionTerm[]>(token, "/redactions", { signal: controller.signal })
      .then(setTerms)
      .catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [token])

  const pending = useMemo(() => {
    const existing = new Set((terms ?? []).map((item) => item.term.toLowerCase()))
    return split(draft).map((term) => ({ term, duplicate: existing.has(term.toLowerCase()) }))
  }, [draft, terms])
  const fresh = pending.filter((item) => !item.duplicate)

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!fresh.length) return setError(pending.length ? "Those terms are already on the list." : "Type at least one term of two characters or more.")
    if ((terms?.length ?? 0) + fresh.length > MAX_TERMS) return setError(`A workspace can keep at most ${MAX_TERMS} terms.`)
    setBusy(true)
    setError("")
    try {
      const added = await api<RedactionTerm[]>(token, "/redactions", {
        method: "POST", body: JSON.stringify({ terms: fresh.map((item) => item.term) }),
      })
      setTerms((current) => [...(current ?? []), ...added].sort((a, b) => a.term.localeCompare(b.term)))
      setDraft("")
      toast.success(`${added.length} term${added.length === 1 ? "" : "s"} added`)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function saveEdit() {
    if (!editing) return
    const value = editing.value.replace(/\s+/g, " ").trim()
    if (value.length < 2) return toast.error("A term needs at least two characters.")
    try {
      const updated = await api<RedactionTerm>(token, `/redactions/${editing.id}`, { method: "PUT", body: JSON.stringify({ term: value }) })
      setTerms((current) => current?.map((item) => item.id === updated.id ? updated : item))
      setEditing(null)
      toast.success("Term updated")
    } catch (failure) {
      toast.error((failure as Error).message)
    }
  }

  async function remove(term: RedactionTerm) {
    try {
      await api(token, `/redactions/${term.id}`, { method: "DELETE" })
      setTerms((current) => current?.filter((item) => item.id !== term.id))
      toast.success(`“${term.term}” removed`)
    } catch (failure) {
      toast.error((failure as Error).message)
    }
  }

  async function clearAll() {
    try {
      await api(token, "/redactions", { method: "DELETE" })
      setTerms([])
      toast.success("All terms removed")
    } catch (failure) {
      toast.error((failure as Error).message)
    }
  }

  const visible = (terms ?? []).filter((item) => item.term.toLowerCase().includes(query.trim().toLowerCase()))

  return (
    <>
      <PageHeader eyebrow="Privacy" title="Sensitive terms"
        intro={<>Names, references and numbers the AI reader must never see. They are replaced with [REDACTED] before any document text is sent, and any AI answer that contains one is withheld. Disguised spellings are caught too: case, accents, look-alike letters, invisible characters, spaced or dotted letters (A.t.l.a.s) and digit swaps (4tl4s). A long number inside a term (RC, NIF, account) is also hidden on its own. Add short forms separately: “Atlas” is not covered by “Atlas Équipement”. Your stored files are not changed.</>} />

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="grid min-w-0 grid-cols-1 gap-6">
          <Panel title="Add terms" description="One per line, or separated by commas. Matching ignores case and extra spaces.">
            <form onSubmit={add} className="grid gap-3">
              <textarea value={draft} onChange={(event) => setDraft(event.target.value)} rows={4}
                aria-label="Terms to add" placeholder={"SARL Atlas Équipement\nBanque Extérieure d'Algérie, RC 16/00-1234567"}
                className={cn(ui.input, "h-auto py-2.5 leading-relaxed")} />
              {pending.length > 0 && (
                <div className="flex flex-wrap gap-1.5" aria-live="polite">
                  {pending.map((item) => (
                    <span key={item.term} className={cn("rounded-full border px-2.5 py-0.5 text-xs",
                      item.duplicate ? "border-border text-ic-muted line-through" : "border-ic-violet/40 bg-ic-violet-wash text-ic-ink")}>{item.term}</span>
                  ))}
                </div>
              )}
              {error && <p role="alert" className="text-sm text-ic-red">{error}</p>}
              <button type="submit" className={cn(ui.primary, "justify-self-start")} disabled={busy || !fresh.length}>
                {busy ? <Loader2 className="size-4 animate-spin" /> : <Plus className="size-4" />}
                {fresh.length > 1 ? `Add ${fresh.length} terms` : "Add term"}
              </button>
            </form>
          </Panel>
          <RedactionPreview token={token} count={terms?.length ?? 0} />
        </div>

        <Panel title={`Your list${terms ? ` · ${terms.length}` : ""}`} delay={0.1}
          actions={(terms?.length ?? 0) > 0 && (
            <Confirm trigger={<><Trash2 className="size-3.5" />Clear all</>} title="Remove every sensitive term?" confirmLabel="Remove all"
              description="The AI reader will receive document text without any redaction until you add terms again."
              onConfirm={clearAll} triggerClassName={cn(ui.ghost, "text-ic-red hover:bg-ic-red-wash hover:text-ic-red")} />
          )}>
          {(terms?.length ?? 0) > 6 && (
            <div className="relative mb-3">
              <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-ic-muted" />
              <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} aria-label="Search terms"
                placeholder="Search terms" className={cn(ui.input, "pl-9")} />
            </div>
          )}
          {terms === undefined ? (
            <p role="status" className="flex items-center gap-2 py-6 text-sm text-ic-muted"><Loader2 className="size-4 animate-spin" />Loading…</p>
          ) : terms.length === 0 ? (
            <Empty icon={<EyeOff className="size-5" />} title="Nothing is hidden yet">
              Add company names, bank names, registration numbers or anything else that must stay private.
            </Empty>
          ) : (
            <ul className="grid grid-cols-1 gap-1.5">
              <AnimatePresence initial={false}>
                {visible.map((item) => (
                  <motion.li key={item.id} layout initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 12, height: 0 }}
                    transition={{ duration: 0.18 }} className="flex items-center gap-2 rounded-[var(--radius)] border border-border bg-white px-3 py-1.5">
                    <EyeOff className="size-3.5 shrink-0 text-ic-violet" aria-hidden />
                    {editing?.id === item.id ? (
                      <form className="flex flex-1 items-center gap-1" onSubmit={(event) => { event.preventDefault(); void saveEdit() }}>
                        <input autoFocus value={editing.value} maxLength={120} aria-label={`Edit ${item.term}`}
                          onChange={(event) => setEditing({ id: item.id, value: event.target.value })}
                          onKeyDown={(event) => { if (event.key === "Escape") setEditing(null) }} className={cn(ui.input, "h-8")} />
                        <button type="submit" className={ui.ghost} aria-label="Save"><Check className="size-4" /></button>
                        <button type="button" className={ui.ghost} aria-label="Cancel" onClick={() => setEditing(null)}><X className="size-4" /></button>
                      </form>
                    ) : (
                      <>
                        <span className="min-w-0 flex-1 truncate text-sm font-medium">{item.term}</span>
                        <button type="button" className={ui.ghost} aria-label={`Edit ${item.term}`}
                          onClick={() => setEditing({ id: item.id, value: item.term })}><Pencil className="size-3.5" /></button>
                        <button type="button" className={cn(ui.ghost, "hover:text-ic-red")} aria-label={`Remove ${item.term}`}
                          onClick={() => void remove(item)}><Trash2 className="size-3.5" /></button>
                      </>
                    )}
                  </motion.li>
                ))}
              </AnimatePresence>
              {visible.length === 0 && <p className="py-4 text-center text-sm text-ic-muted">No term matches “{query}”.</p>}
            </ul>
          )}
        </Panel>
      </div>
    </>
  )
}

function RedactionPreview({ token, count }: { token: string; count: number }) {
  const [text, setText] = useState("")
  const [result, setResult] = useState<{ text: string; replacements: number }>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  async function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!text.trim()) return
    setBusy(true)
    setError("")
    try {
      setResult(await api(token, "/redactions/preview", { method: "POST", body: JSON.stringify({ text: text.slice(0, 4000) }) }))
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Panel title="Test it" description="Paste a line from a document to see exactly what the AI reader would receive." delay={0.15}>
      <form onSubmit={run} className="grid gap-3">
        <textarea value={text} onChange={(event) => setText(event.target.value)} rows={3} maxLength={4000}
          aria-label="Sample text" placeholder="Shipper: SARL Atlas Équipement, gross weight 1 040 kg"
          className={cn(ui.input, "h-auto py-2.5")} />
        <button type="submit" className={cn(ui.secondary, "justify-self-start")} disabled={busy || !text.trim() || count === 0}>
          {busy ? <Loader2 className="size-4 animate-spin" /> : <Wand2 className="size-4" />}Preview redaction
        </button>
        {count === 0 && <p className="text-xs text-ic-muted">Add at least one term first.</p>}
        {error && <p role="alert" className="text-sm text-ic-red">{error}</p>}
        <AnimatePresence>
          {result && (
            <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
              className="grid gap-2 rounded-[var(--radius)] bg-ic-ink p-4 text-sm text-white">
              <p className="flex items-center gap-2 text-xs font-semibold tracking-wide text-ic-blue-light uppercase">
                <ShieldCheck className="size-3.5" />{result.replacements} replacement{result.replacements === 1 ? "" : "s"}
              </p>
              <p className="font-mono leading-relaxed break-words whitespace-pre-wrap">
                {result.text.split("[REDACTED]").flatMap((part, index) => index === 0 ? [part]
                  : [<mark key={index} className="rounded bg-ic-violet px-1 text-white">[REDACTED]</mark>, part])}
              </p>
            </motion.div>
          )}
        </AnimatePresence>
      </form>
    </Panel>
  )
}
