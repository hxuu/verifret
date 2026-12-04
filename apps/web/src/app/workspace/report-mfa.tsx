"use client"

import { useEffect, useState, type FormEvent } from "react"
import { browserAuth } from "./client"
import { reviewClasses } from "./review-client"

type Factor = { id: string; secret?: string }

export function ReportMfa({ onVerified }: { onVerified: () => void }) {
  const [factor, setFactor] = useState<Factor>()
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  useEffect(() => {
    const auth = browserAuth()
    if (!auth) return
    let active = true
    void auth.auth.mfa.listFactors().then(({ data, error }) => {
      if (!active) return
      setLoading(false)
      if (error) {
        setError("Could not check your authenticator. Try reopening this report.")
        return
      }
      const enrolled = data.totp[0]
      if (enrolled) setFactor({ id: enrolled.id })
    })
    return () => { active = false }
  }, [])

  async function enroll() {
    const auth = browserAuth()
    if (!auth) return
    setError("")
    setBusy(true)
    try {
      const { data, error } = await auth.auth.mfa.enroll({ factorType: "totp", issuer: "Verifret" })
      if (error) throw error
      setFactor({ id: data.id, secret: data.totp.secret })
    } catch {
      setError("Could not set up an authenticator. Try again.")
    } finally {
      setBusy(false)
    }
  }

  async function verify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const auth = browserAuth()
    if (!auth || !factor) return
    const code = String(new FormData(event.currentTarget).get("code")).trim()
    setError("")
    setBusy(true)
    try {
      const { error } = await auth.auth.mfa.challengeAndVerify({ factorId: factor.id, code })
      if (error) throw error
      onVerified()
    } catch {
      setError("Could not verify the code. Enter a current code from your authenticator.")
    } finally {
      setBusy(false)
    }
  }

  return <div className="grid gap-3 rounded-[var(--radius)] border border-border p-3">
    {loading && <p role="status">Checking your authenticator…</p>}
    {error && <p role="alert" className="text-ic-red">{error}</p>}
    {!factor && !loading && <div>
      <p className="mb-2 text-sm">Set up an authenticator to approve verification reports.</p>
      <button type="button" disabled={busy} className={reviewClasses.button} onClick={() => void enroll()}>
        Set up MFA
      </button>
    </div>}
    {factor && <form onSubmit={verify} className="grid max-w-md gap-2">
      {factor.secret && <div className="grid gap-1 text-sm">
        <p>Add a time-based entry for Verifret in your authenticator app with this setup key.</p>
        <code aria-label="Authenticator setup key" className="break-all rounded bg-background p-2">{factor.secret}</code>
      </div>}
      <label className="grid gap-1">Authenticator code
        <input name="code" className={reviewClasses.input} inputMode="numeric" autoComplete="one-time-code"
          pattern="[0-9]{6}" maxLength={6} required />
      </label>
      <button type="submit" disabled={busy} className={reviewClasses.button}>Verify MFA</button>
    </form>}
  </div>
}
