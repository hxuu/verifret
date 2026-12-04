"use client"

import { useEffect, useRef, useState, type FormEvent } from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import type { EmailOtpType } from "@supabase/supabase-js"
import { CircleCheck, Loader2 } from "lucide-react"
import { AuthShell, FormAlert, primaryButton } from "@/components/auth/auth-shell"
import { MIN_PASSWORD, PasswordField } from "@/components/auth/password-field"
import { authErrorMessage, safeNext } from "@/components/auth/auth-provider"
import { browserAuth } from "@/app/workspace/client"

type Phase =
  | { kind: "working" }
  | { kind: "set-password"; reason: "invite" | "recovery" }
  | { kind: "confirmed"; next: string }
  | { kind: "failed"; message: string }

const OTP_TYPES = new Set(["signup", "invite", "magiclink", "recovery", "email_change", "email"])

/** Handles every link Supabase Auth sends: invitations, password resets, email confirmations and email changes. */
export function AuthCallback() {
  const router = useRouter()
  const [phase, setPhase] = useState<Phase>({ kind: "working" })
  const started = useRef(false)

  useEffect(() => {
    if (started.current) return
    started.current = true
    const auth = browserAuth()
    if (!auth) {
      void Promise.resolve().then(() => setPhase({ kind: "failed", message: "Sign-in is not configured on this deployment." }))
      return
    }
    const url = new URL(window.location.href)
    const fragment = new URLSearchParams(url.hash.slice(1))
    const query = url.searchParams
    const pick = (key: string) => fragment.get(key) ?? query.get(key)
    const next = safeNext(query.get("next"))
    const type = pick("type") ?? ""
    // Strip the one-time tokens from the address bar and history right away.
    window.history.replaceState(null, "", "/auth/callback")

    const linkError = pick("error_description") ?? pick("error")

    async function establish(): Promise<string | null> {
      if (linkError) return authErrorMessage({ message: linkError, code: pick("error_code") ?? undefined })
      const code = query.get("code")
      const tokenHash = query.get("token_hash")
      const access = fragment.get("access_token")
      const refresh = fragment.get("refresh_token")
      if (code) {
        const { error } = await auth!.auth.exchangeCodeForSession(code)
        return error ? authErrorMessage(error) : null
      }
      if (tokenHash && OTP_TYPES.has(type)) {
        const { error } = await auth!.auth.verifyOtp({ token_hash: tokenHash, type: type as EmailOtpType })
        return error ? authErrorMessage(error) : null
      }
      if (access && refresh) {
        const { error } = await auth!.auth.setSession({ access_token: access, refresh_token: refresh })
        return error ? authErrorMessage(error) : null
      }
      const { data } = await auth!.auth.getSession()
      return data.session ? null : "This link is incomplete or has already been used. Request a new one."
    }

    void establish().then((failure) => {
      if (failure) return setPhase({ kind: "failed", message: failure })
      if (type === "invite" || type === "recovery") return setPhase({ kind: "set-password", reason: type })
      setPhase({ kind: "confirmed", next })
    }, () => setPhase({ kind: "failed", message: "The sign-in service cannot be reached. Try again." }))
  }, [])

  useEffect(() => {
    if (phase.kind !== "confirmed") return
    const timer = window.setTimeout(() => router.replace(phase.next), 1600)
    return () => window.clearTimeout(timer)
  }, [phase, router])

  if (phase.kind === "set-password") return <SetPassword reason={phase.reason} />

  if (phase.kind === "failed") {
    return (
      <AuthShell eyebrow="Link problem" title="This link did not work." stamp="bloque" intro={phase.message}
        footer={<Link href="/login" className="font-semibold text-ic-violet underline-offset-4 hover:underline">Back to sign in</Link>}>
        <div className="grid gap-3">
          <Link href="/forgot-password" className={primaryButton}>Send a new password link</Link>
          <Link href="/signup" className="h-11 rounded-[var(--radius)] border border-ic-ink/25 text-center leading-[2.75rem] font-semibold hover:bg-ic-violet-wash">Create an account</Link>
        </div>
      </AuthShell>
    )
  }

  if (phase.kind === "confirmed") {
    return (
      <AuthShell eyebrow="Confirmed" title="You are in." intro="Your email is confirmed. Opening your workspace…">
        <div className="flex items-center gap-3 text-ic-blue-text"><CircleCheck className="size-6" /> Redirecting</div>
      </AuthShell>
    )
  }

  return (
    <AuthShell eyebrow="One moment" title="Checking your link…" stamp="averifier">
      <div role="status" className="flex items-center gap-3 text-ic-muted"><Loader2 className="size-5 animate-spin" />Verifying securely</div>
    </AuthShell>
  )
}

function SetPassword({ reason }: { reason: "invite" | "recovery" }) {
  const router = useRouter()
  const [password, setPassword] = useState("")
  const [confirm, setConfirm] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (password.length < MIN_PASSWORD) return setError(`Use at least ${MIN_PASSWORD} characters.`)
    if (password !== confirm) return setError("The two passwords do not match.")
    setBusy(true)
    setError("")
    const { error } = await browserAuth()!.auth.updateUser({ password })
    setBusy(false)
    if (error) return setError(authErrorMessage(error))
    router.replace("/workspace")
  }

  return (
    <AuthShell eyebrow={reason === "invite" ? "Invitation accepted" : "Password reset"}
      title={reason === "invite" ? "Set your password" : "Choose a new password"}
      intro={reason === "invite" ? "You were invited to the verification pilot. Pick a password to finish creating your account." : "Pick a new password. You stay signed in on this device."}>
      <form onSubmit={submit} className="grid gap-4">
        {error && <FormAlert>{error}</FormAlert>}
        <PasswordField autoComplete="new-password" value={password} onChange={setPassword} meter />
        <PasswordField name="confirm" label="Confirm password" autoComplete="new-password" value={confirm} onChange={setConfirm}
          hint={confirm && confirm !== password ? <span className="text-ic-red">Does not match</span> : undefined} />
        <button type="submit" className={primaryButton} disabled={busy}>
          {busy && <Loader2 className="size-4 animate-spin" />}{busy ? "Saving…" : "Set password"}
        </button>
      </form>
    </AuthShell>
  )
}
