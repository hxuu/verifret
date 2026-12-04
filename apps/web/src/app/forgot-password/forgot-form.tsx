"use client"

import { useState, type FormEvent } from "react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { Loader2, MailCheck } from "lucide-react"
import { AuthShell, Field, FormAlert, fieldClass, primaryButton } from "@/components/auth/auth-shell"
import { authErrorMessage } from "@/components/auth/auth-provider"
import { browserAuth } from "@/app/workspace/client"

export function ForgotForm() {
  const params = useSearchParams()
  const [email, setEmail] = useState(params.get("email") ?? "")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [sent, setSent] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const auth = browserAuth()
    if (!auth) return setError("Password reset is not configured on this deployment.")
    setBusy(true)
    setError("")
    const { error } = await auth.auth.resetPasswordForEmail(email.trim().toLowerCase(), {
      redirectTo: `${window.location.origin}/auth/callback`,
    })
    setBusy(false)
    // Never reveal whether an account exists; only surface rate limits and outages.
    if (error && (error.status === 429 || (error.status ?? 500) >= 500)) return setError(authErrorMessage(error))
    setSent(true)
  }

  return (
    <AuthShell eyebrow="Password reset" title={sent ? "Check your inbox." : "Forgot your password?"} stamp={sent ? "averifier" : "conforme"}
      intro={sent ? <>If an account exists for <strong className="text-ic-ink">{email}</strong>, a reset link is on its way.</> : "Enter your email and we will send you a secure link to choose a new password."}
      footer={<Link href="/login" className="font-semibold text-ic-violet underline-offset-4 hover:underline">← Back to sign in</Link>}>
      {sent ? (
        <div className="grid gap-4 text-sm text-ic-muted">
          <MailCheck className="size-10 text-ic-blue" aria-hidden />
          <p>Open the link on this device. It works once and expires after a short time.</p>
          <button type="button" className="h-10 rounded-[var(--radius)] border border-ic-ink/25 font-semibold text-ic-ink hover:bg-ic-violet-wash" onClick={() => setSent(false)}>Use another email</button>
        </div>
      ) : (
        <form onSubmit={submit} className="grid gap-4">
          {error && <FormAlert>{error}</FormAlert>}
          <Field label="Email">
            <input name="email" type="email" autoComplete="email" required autoFocus value={email}
              onChange={(event) => setEmail(event.target.value)} className={fieldClass} placeholder="you@company.dz" />
          </Field>
          <button type="submit" className={primaryButton} disabled={busy}>
            {busy && <Loader2 className="size-4 animate-spin" />}{busy ? "Sending…" : "Send reset link"}
          </button>
        </form>
      )}
    </AuthShell>
  )
}
