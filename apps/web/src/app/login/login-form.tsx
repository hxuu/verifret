"use client"

import { useEffect, useState, type FormEvent } from "react"
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { ArrowRight, Loader2 } from "lucide-react"
import { AuthShell, Field, FormAlert, fieldClass, primaryButton } from "@/components/auth/auth-shell"
import { PasswordField } from "@/components/auth/password-field"
import { authErrorMessage, safeNext, useAuth } from "@/components/auth/auth-provider"
import { browserAuth } from "@/app/workspace/client"

export function LoginForm() {
  const router = useRouter()
  const params = useSearchParams()
  const next = safeNext(params.get("next"))
  const { status } = useAuth()
  const [email, setEmail] = useState(params.get("email") ?? "")
  const [password, setPassword] = useState("")
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const notice = params.get("notice")

  useEffect(() => {
    if (status === "signed-in") router.replace(next)
  }, [next, router, status])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const auth = browserAuth()
    if (!auth) return
    setBusy(true)
    setError("")
    const { error } = await auth.auth.signInWithPassword({ email: email.trim().toLowerCase(), password })
    if (error) {
      setError(authErrorMessage(error))
      setBusy(false)
      return
    }
    router.replace(next)
  }

  return (
    <AuthShell eyebrow="Sign in" title="Welcome back."
      intro="Open your shipment files, confirm the evidence, and sign the verification report."
      footer={<>New to Verifret? <Link href={`/signup${next !== "/workspace" ? `?next=${encodeURIComponent(next)}` : ""}`} className="font-semibold text-ic-violet underline-offset-4 hover:underline">Create an account</Link></>}>
      <form onSubmit={submit} className="grid gap-4" noValidate={false}>
        {status === "unconfigured" && <FormAlert>Sign-in is not configured. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY.</FormAlert>}
        {notice === "signed-out" && <FormAlert tone="info">You are signed out.</FormAlert>}
        {notice === "password-updated" && <FormAlert tone="success">Password updated. Sign in with your new password.</FormAlert>}
        {notice === "session-expired" && <FormAlert tone="info">Your session ended. Sign in again to continue.</FormAlert>}
        {error && <FormAlert>{error}</FormAlert>}
        <Field label="Email">
          <input name="email" type="email" autoComplete="email" required autoFocus value={email}
            onChange={(event) => setEmail(event.target.value)} className={fieldClass} placeholder="you@company.dz" />
        </Field>
        <PasswordField autoComplete="current-password" value={password} onChange={setPassword}
          hint={<Link href={`/forgot-password${email ? `?email=${encodeURIComponent(email)}` : ""}`} className="text-ic-violet underline-offset-4 hover:underline">Forgot password?</Link>} />
        <button type="submit" className={primaryButton} disabled={busy || status === "unconfigured"}>
          {busy ? <Loader2 className="size-4 animate-spin" /> : null}
          {busy ? "Signing in…" : "Sign in"}
          {!busy && <ArrowRight className="size-4" />}
        </button>
      </form>
    </AuthShell>
  )
}
