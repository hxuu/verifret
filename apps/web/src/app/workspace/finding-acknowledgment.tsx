"use client"

import { useState, type FormEvent } from "react"
import { api } from "./client"
import { reviewClasses } from "./review-client"

export type Acknowledgment = {
  id: string
  run_id: string
  finding_key: string
  reason: string
  reviewer_id: string
  created_at: string
}

export function FindingAcknowledgment({ token, path, findingKey, recorded, onRecorded }: {
  token: string
  path: string
  findingKey: string
  recorded?: Acknowledgment
  onRecorded: (value: Acknowledgment) => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const reason = String(new FormData(event.currentTarget).get("reason") ?? "").trim()
    if (!reason) {
      setError("Enter a reason to continue the review.")
      return
    }
    setBusy(true)
    setError("")
    try {
      const acknowledgment = await api<Acknowledgment>(token, path, {
        method: "POST", body: JSON.stringify({ finding_key: findingKey, reason }),
      })
      onRecorded(acknowledgment)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  if (recorded) return (
    <div className="grid gap-1 rounded-[var(--radius)] bg-background p-3 text-sm">
      <p className="font-semibold">Acknowledged <time dateTime={recorded.created_at}>
        {new Date(recorded.created_at).toLocaleString()}
      </time></p>
      <p className="whitespace-pre-wrap break-words">{recorded.reason}</p>
    </div>
  )

  return (
    <details className="text-sm">
      <summary className="cursor-pointer font-semibold underline">Acknowledge finding</summary>
      <form className="mt-2 grid gap-2" onSubmit={save}>
        <label className="grid max-w-xl gap-1">
          Reason
          <textarea name="reason" required maxLength={1200} rows={3} className={reviewClasses.input} />
        </label>
        {error && <p className="text-ic-red" role="alert">{error}</p>}
        <button type="submit" disabled={busy} className={reviewClasses.button}>Record acknowledgment</button>
      </form>
    </details>
  )
}
