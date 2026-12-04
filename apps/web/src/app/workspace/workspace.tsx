"use client"

import Link from "next/link"
import { useEffect, useRef, useState, type FormEvent } from "react"
import type { Session, SupabaseClient } from "@supabase/supabase-js"
import { api, authConfigured, browserAuth, probe, type IntakeDocument, type Operation } from "./client"
import { OperationDocuments, buttonClass, documentTypes, inputClass, panelClass } from "./documents"
import { ExtractionSettings } from "./provider-settings"
import { PilotLab } from "./test-lab"
import type { Snapshot } from "./review-client"

function acceptInvitation(auth: SupabaseClient, url: URL): Promise<boolean> | undefined {
  const fragment = new URLSearchParams(url.hash.slice(1))
  if (fragment.get("type") !== "invite" && url.searchParams.get("type") !== "invite") return

  const tokenHash = url.searchParams.get("token_hash")
  const accessToken = fragment.get("access_token")
  const refreshToken = fragment.get("refresh_token")
  if (tokenHash) {
    return auth.auth.verifyOtp({ token_hash: tokenHash, type: "invite" })
      .then(({ data, error }) => !error && !!data.session, () => false)
  }
  if (accessToken && refreshToken) {
    return auth.auth.setSession({ access_token: accessToken, refresh_token: refreshToken })
      .then(({ data, error }) => !error && !!data.session, () => false)
  }
  return Promise.resolve(false)
}

export function Workspace() {
  const [session, setSession] = useState<Session | null>()
  const [invite, setInvite] = useState(false)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  const invitation = useRef<Promise<boolean> | undefined>(undefined)

  useEffect(() => {
    const auth = browserAuth()
    if (!auth) return
    let active = true
    let unsubscribe: (() => void) | undefined
    const inviteRequest = invitation.current ??= acceptInvitation(auth, new URL(window.location.href))
    if (inviteRequest) window.history.replaceState(null, "", "/workspace")

    async function subscribe() {
      if (!auth) return
      if (inviteRequest) {
        const accepted = await inviteRequest
        if (!active) return
        setInvite(accepted)
        if (!accepted) setError("The invitation could not be verified.")
      }
      const { data } = auth.auth.onAuthStateChange((_event, current) => setSession(current))
      unsubscribe = () => data.subscription.unsubscribe()
    }

    void subscribe()
    return () => {
      active = false
      unsubscribe?.()
    }
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const auth = browserAuth()
    if (!auth) return
    const form = new FormData(event.currentTarget)
    const password = String(form.get("password"))
    setBusy(true)
    setError("")
    try {
      if (invite && session) {
        const { error } = await auth.auth.updateUser({ password })
        if (error) throw error
        setInvite(false)
      } else {
        const { error } = await auth.auth.signInWithPassword({
          email: String(form.get("email")).trim(),
          password,
        })
        if (error) throw error
        setInvite(false)
      }
    } catch {
      setError(invite && session ? "Choose a password that meets the security requirements." : "Sign-in failed. Check your credentials and invitation.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="mx-auto grid max-w-7xl gap-6 px-4 py-8 sm:px-8">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-4">
        <Link href="/" className="text-lg font-bold tracking-tight text-ic-violet">Verifret</Link>
        {session && !invite && (
          <button type="button" className="underline" onClick={() => {
            void browserAuth()?.auth.signOut({ scope: "local" }).then(({ error }) => {
              if (error) setError("Sign-out failed. Try again.")
            })
          }}>Sign out</button>
        )}
      </header>
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Verification workspace</h1>
        <p className="mt-2 text-ic-muted">Use synthetic documents only. PDF, XLSX, JPEG, and PNG files up to 10 MiB are supported.</p>
      </div>
      {!authConfigured && <p role="alert" className="text-ic-red">Workspace sign-in is unavailable.</p>}
      {error && <p role="alert" className="text-ic-red">{error}</p>}
      {authConfigured && session === undefined && <p role="status">Checking your session…</p>}
      {session === null || (session && invite) ? (
        <form onSubmit={submit} className={`${panelClass} max-w-md`}>
          <h2 className="font-bold">{session ? "Set your password" : "Reviewer sign-in"}</h2>
          {!session && (
            <label className="grid gap-1">Email
              <input name="email" type="email" autoComplete="email" required className={inputClass} />
            </label>
          )}
          <label className="grid gap-1">Password
            <input name="password" type="password" autoComplete={session ? "new-password" : "current-password"} required className={inputClass} />
          </label>
          <button className={buttonClass} disabled={busy}>{session ? "Set password" : "Sign in"}</button>
        </form>
      ) : session ? <WorkspaceDesk key={session.user.id} token={session.access_token} /> : null}
    </main>
  )
}

function WorkspaceDesk({ token }: { token: string }) {
  const [tab, setTab] = useState<"desk" | "lab" | "settings">("desk")
  return (
    <>
      <nav className="flex flex-wrap gap-2 border-b border-border pb-2" aria-label="Workspace sections">
        {([
          ["desk", "Shipment desk"],
          ["lab", "Test lab"],
          ["settings", "AI reader"],
        ] as const).map(([key, label]) => (
          <button key={key} type="button" aria-pressed={tab === key} onClick={() => setTab(key)}
            className="rounded-full border border-border px-4 py-2 text-sm font-semibold aria-pressed:border-ic-violet aria-pressed:bg-ic-violet-wash">
            {label}
          </button>
        ))}
      </nav>
      {tab === "desk" && <Operations token={token} />}
      {tab === "lab" && <PilotLab token={token} />}
      {tab === "settings" && <ExtractionSettings token={token} />}
    </>
  )
}

const SAMPLE_FILES = [
  ["good-invoice.pdf", "exporter", "commercial_invoice"],
  ["french-invoice.pdf", "exporter", "commercial_invoice"],
  ["good-packing-list.xlsx", "importer", "packing_list"],
  ["scanned-packing-list.pdf", "importer", "packing_list"],
] as const

function Operations({ token }: { token: string }) {
  const [operations, setOperations] = useState<Operation[]>([])
  const [selected, setSelected] = useState("")
  const [documents, setDocuments] = useState<IntakeDocument[]>([])
  const [snapshot, setSnapshot] = useState<Snapshot>()
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const [loadingSample, setLoadingSample] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    void api<Operation[]>(token, "/operations", { signal: controller.signal })
      .then(setOperations)
      .catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [token])

  useEffect(() => {
    if (!selected) { setDocuments([]); setSnapshot(undefined); return }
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
  }, [selected, token])

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    setError("")
    setBusy(true)
    try {
      const operation = await api<Operation>(token, "/operations", {
        method: "POST", body: JSON.stringify({ title: data.get("title"), company: data.get("company") }),
      })
      setOperations((current) => [operation, ...current])
      setSelected(operation.id)
      form.reset()
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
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
      for (const [name, origin, documentType] of SAMPLE_FILES) {
        const response = await fetch(`/samples/${name}`, { cache: "no-store" })
        if (!response.ok) throw new Error(`The sample ${name} is missing.`)
        const uploaded = await probe(`/operations/${operation.id}/documents`, {
          method: "POST",
          body: await response.blob(),
          headers: {
            "Content-Type": "application/octet-stream",
            "X-Document-Metadata": encodeURIComponent(JSON.stringify({
              filename: name, origin, document_type: documentType,
            })),
          },
        }, token)
        if (uploaded.status !== 201) {
          throw new Error(`${name} was not accepted: ${uploaded.text.slice(0, 120)}`)
        }
      }
      setOperations((current) => [operation, ...current])
      setSelected(operation.id)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setLoadingSample(false)
    }
  }

  const operation = operations.find((item) => item.id === selected)
  const evidence = new Set((snapshot?.fields ?? []).map((item) => item.observation_id)).size
  const exporterDocs = documents.filter((item) => item.origin === "exporter").length
  const importerDocs = documents.filter((item) => item.origin === "importer").length
  const nextStep = !operation
    ? "Create a shipment file, or load the synthetic sample to look around."
    : documents.length === 0
      ? "Upload the commercial invoice and packing list. The sample pack is one click away."
      : evidence === 0
        ? "Open a document, click Suggest fields, then confirm the values you can see."
        : "Review the import checks below, then preview and sign the report."

  return (
    <>
      {error && <p role="alert" className="text-ic-red">{error}</p>}

      <section className={`${panelClass} grid gap-3 border-ic-violet bg-ic-violet-wash`} aria-label="Import desk">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-ic-violet">Import desk</p>
            <h2 className="text-2xl font-bold">{operation ? operation.title : "A clean file for every shipment"}</h2>
            <p className="mt-1 max-w-2xl text-sm text-ic-muted">
              {operation ? operation.company : "Keep supplier papers, your evidence, and the final checks together."}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="rounded-full border border-ic-violet bg-background px-4 py-2 text-sm font-semibold"
              onClick={() => void loadSample()} disabled={loadingSample || busy}>
              {loadingSample ? "Building sample…" : "Load sample shipment"}
            </button>
            <a className="rounded-full border border-border bg-background px-4 py-2 text-sm font-semibold"
              href="/samples/README.md" target="_blank" rel="noreferrer">Sample pack</a>
          </div>
        </div>
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="rounded-lg border border-border bg-background p-3">
            <p className="text-xs uppercase tracking-wide text-ic-muted">Documents</p>
            <p className="text-2xl font-bold">{documents.length}</p>
            <p className="text-sm text-ic-muted">{exporterDocs} supplier · {importerDocs} importer</p>
          </div>
          <div className="rounded-lg border border-border bg-background p-3">
            <p className="text-xs uppercase tracking-wide text-ic-muted">Evidence captured</p>
            <p className="text-2xl font-bold">{evidence}</p>
            <p className="text-sm text-ic-muted">Confirmed fields with a source</p>
          </div>
          <div className="rounded-lg border border-border bg-background p-3">
            <p className="text-xs uppercase tracking-wide text-ic-muted">Next step</p>
            <p className="text-sm">{nextStep}</p>
          </div>
        </div>
        {documents.length > 0 && (
          <div className="flex flex-wrap gap-2 text-xs">
            {documents.slice(0, 6).map((item) => (
              <span key={item.id} className="rounded-full border border-border bg-background px-3 py-1">
                {item.filename} · {documentTypes[item.document_type as keyof typeof documentTypes] ?? item.document_type}
              </span>
            ))}
          </div>
        )}
      </section>

      <div className="grid items-start gap-4 md:grid-cols-2">
        <form className={panelClass} onSubmit={create}>
          <h2 className="font-bold">Open a shipment file</h2>
          <label className="grid gap-1">Shipment or file name<input name="title" required maxLength={160} className={inputClass}
            placeholder="Spring collection · Casablanca → Marseille" /></label>
          <label className="grid gap-1">Company<input name="company" required maxLength={160} className={inputClass}
            placeholder="Your import company" /></label>
          <button type="submit" className={buttonClass} disabled={busy}>Create shipment file</button>
        </form>
        <section className={panelClass} aria-label="Shipment files">
          <h2 className="font-bold">Your shipment files</h2>
          {operations.length === 0 && <p className="text-ic-muted">No shipment files yet. Create one or load the synthetic sample.</p>}
          {operations.map((item) => (
            <button type="button" key={item.id} aria-pressed={selected === item.id} onClick={() => setSelected(item.id)}
              className="rounded-lg border border-border px-3 py-2 text-left aria-pressed:border-ic-violet aria-pressed:bg-ic-violet-wash">
              <span className="block font-semibold">{item.title}</span>
              <span className="text-sm text-ic-muted">{item.company}</span>
            </button>
          ))}
        </section>
      </div>
      {operation && <OperationDocuments key={operation.id} token={token} operation={operation} />}
    </>
  )
}
