"use client"

import { useEffect, useState, type FormEvent } from "react"
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { ArrowRight, Loader2, MailCheck } from "lucide-react"
import { AuthShell, Field, FormAlert, fieldClass, primaryButton } from "@/components/auth/auth-shell"
import { MIN_PASSWORD, PasswordField } from "@/components/auth/password-field"
import { authErrorMessage, safeNext, useAuth } from "@/components/auth/auth-provider"
import { browserAuth } from "@/app/workspace/client"

export function SignupForm() {
  const router = useRouter()
  const params = useSearchParams()
  const next = safeNext(params.get("next"))
  const { status } = useAuth()
  const [form, setForm] = useState({ full_name: "", company: "", email: "", password: "", confirm: "" })
  const [accepted, setAccepted] = useState(false)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const [sentTo, setSentTo] = useState("")

  useEffect(() => {
    if (status === "signed-in" && !sentTo) router.replace(next)
  }, [next, router, sentTo, status])

  const set = (key: keyof typeof form) => (value: string) => setForm((current) => ({ ...current, [key]: value }))
  const mismatch = form.confirm.length > 0 && form.confirm !== form.password

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const auth = browserAuth()
    if (!auth) return
    if (form.full_name.trim().length < 2) return setError("Enter your full name.")
    if (form.password.length < MIN_PASSWORD) return setError(`Use at least ${MIN_PASSWORD} characters for your password.`)
    if (form.password !== form.confirm) return setError("The two passwords do not match.")
    if (!accepted) return setError("Confirm that you will only upload synthetic documents.")
    setBusy(true)
    setError("")
    const email = form.email.trim().toLowerCase()
    const { data, error } = await auth.auth.signUp({
      email,
      password: form.password,
      options: {
        data: { full_name: form.full_name.trim(), company: form.company.trim() },
        emailRedirectTo: `${window.location.origin}/auth/callback?next=${encodeURIComponent(next)}`,
      },
    })
    setBusy(false)
    if (error) return setError(authErrorMessage(error))
    // Supabase hides existing accounts when confirmations are on: no identities means the email is taken.
    if (data.user && data.user.identities?.length === 0) {
      return setError("An account with this email already exists. Sign in or reset your password.")
    }
    if (data.session) {
      router.replace(next)
      return
    }
    setSentTo(email)
  }

  if (sentTo) {
    return (
      <AuthShell eyebrow="Almost there" title="Check your inbox." stamp="averifier"
        intro={<>We sent a confirmation link to <strong className="text-ic-ink">{sentTo}</strong>. Open it on this device to activate your workspace.</>}
        footer={<>Wrong address? <button type="button" className="font-semibold text-ic-violet underline-offset-4 hover:underline" onClick={() => setSentTo("")}>Start again</button></>}>
        <div className="grid gap-4 text-sm text-ic-muted">
          <MailCheck className="size-10 text-ic-blue" aria-hidden />
          <p>The link expires after a while. If nothing arrives within a few minutes, check your spam folder or resend it.</p>
          <ResendButton email={sentTo} />
          <Link href={`/login?email=${encodeURIComponent(sentTo)}`} className={primaryButton}>Go to sign in</Link>
        </div>
      </AuthShell>
    )
  }

  return (
    <AuthShell eyebrow="Create your account" title="Your own verification desk in a minute."
      intro="Every account gets a private workspace. Your files are isolated from every other reviewer."
      footer={<>Already have an account? <Link href="/login" className="font-semibold text-ic-violet underline-offset-4 hover:underline">Sign in</Link></>}>
      <form onSubmit={submit} className="grid gap-4">
        {status === "unconfigured" && <FormAlert>Sign-up is not configured on this deployment.</FormAlert>}
        {error && <FormAlert>{error}</FormAlert>}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Full name">
            <input name="full_name" autoComplete="name" required maxLength={120} value={form.full_name}
              onChange={(event) => set("full_name")(event.target.value)} className={fieldClass} placeholder="Amina Belkacem" />
          </Field>
          <Field label="Company" hint="Optional">
            <input name="company" autoComplete="organization" maxLength={160} value={form.company}
              onChange={(event) => set("company")(event.target.value)} className={fieldClass} placeholder="SARL Atlas" />
          </Field>
        </div>
        <Field label="Email">
          <input name="email" type="email" autoComplete="email" required maxLength={320} value={form.email}
            onChange={(event) => set("email")(event.target.value)} className={fieldClass} placeholder="you@company.dz" />
        </Field>
        <PasswordField autoComplete="new-password" value={form.password} onChange={set("password")} meter />
        <PasswordField name="confirm" label="Confirm password" autoComplete="new-password" value={form.confirm} onChange={set("confirm")}
          hint={mismatch ? <span className="text-ic-red">Does not match</span> : form.confirm && <span className="text-ic-blue-text">Matches</span>} />
        <label className="flex items-start gap-2.5 text-sm text-ic-muted">
          <input type="checkbox" checked={accepted} onChange={(event) => setAccepted(event.target.checked)}
            className="mt-0.5 size-4 accent-[var(--ic-violet)]" />
          <span>I will only upload synthetic documents during the pilot.</span>
        </label>
        <button type="submit" className={primaryButton} disabled={busy || status === "unconfigured"}>
          {busy ? <Loader2 className="size-4 animate-spin" /> : null}
          {busy ? "Creating your workspace…" : "Create account"}
          {!busy && <ArrowRight className="size-4" />}
        </button>
      </form>
    </AuthShell>
  )
}

function ResendButton({ email }: { email: string }) {
  const [state, setState] = useState<"idle" | "busy" | "sent" | string>("idle")
  return (
    <div className="grid gap-2">
      <button type="button" disabled={state === "busy" || state === "sent"}
        className="h-10 rounded-[var(--radius)] border border-ic-ink/25 font-semibold text-ic-ink hover:bg-ic-violet-wash disabled:opacity-60"
        onClick={async () => {
          setState("busy")
          const { error } = await browserAuth()!.auth.resend({
            type: "signup", email, options: { emailRedirectTo: `${window.location.origin}/auth/callback` },
          })
          setState(error ? authErrorMessage(error) : "sent")
        }}>
        {state === "sent" ? "Link sent again" : state === "busy" ? "Sending…" : "Resend the link"}
      </button>
      {state !== "idle" && state !== "busy" && state !== "sent" && <FormAlert>{state}</FormAlert>}
    </div>
  )
}
