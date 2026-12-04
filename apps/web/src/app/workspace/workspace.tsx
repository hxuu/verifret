"use client"

import Link from "next/link"
import { useEffect, useRef, useState, type FormEvent } from "react"
import type { Session, SupabaseClient } from "@supabase/supabase-js"
import { api, authConfigured, browserAuth, type Operation } from "./client"
import { OperationDocuments, buttonClass, inputClass, panelClass } from "./documents"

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
      ) : session ? <Operations key={session.user.id} token={session.access_token} /> : null}
    </main>
  )
}

function Operations({ token }: { token: string }) {
  const [operations, setOperations] = useState<Operation[]>([])
  const [selected, setSelected] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    void api<Operation[]>(token, "/operations", { signal: controller.signal })
      .then(setOperations)
      .catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [token])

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

  const operation = operations.find((item) => item.id === selected)
  return (
    <>
      {error && <p role="alert" className="text-ic-red">{error}</p>}
      <div className="grid items-start gap-4 md:grid-cols-2">
        <form className={panelClass} onSubmit={create}>
          <h2 className="font-bold">New sea-import operation</h2>
          <label className="grid gap-1">Operation name<input name="title" required maxLength={160} className={inputClass} /></label>
          <label className="grid gap-1">Company<input name="company" required maxLength={160} className={inputClass} /></label>
          <button type="submit" className={buttonClass} disabled={busy}>Create operation</button>
        </form>
        <section className={panelClass} aria-label="Private operations">
          <h2 className="font-bold">Your operations</h2>
          {operations.length === 0 && <p className="text-ic-muted">Create an operation to begin document review.</p>}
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
