"use client"

import { useEffect, useRef, useState } from "react"
import { api, apiBlob, browserAuth } from "./client"
import { ReportMfa } from "./report-mfa"
import { reviewClasses } from "./review-client"

type Report = {
  id: string
  run_id: string
  sha256: string
  created_at: string
  approval: { reviewer_id: string; approved_at: string } | null
}

export function VerificationReport({ token, path }: { token: string; path: string }) {
  const [reports, setReports] = useState<Report[]>([])
  const [selected, setSelected] = useState<Report>()
  const [preview, setPreview] = useState<Blob>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [needsMfa, setNeedsMfa] = useState(false)
  const frame = useRef<HTMLIFrameElement>(null)

  useEffect(() => {
    if (!preview || !frame.current) return
    const url = URL.createObjectURL(preview)
    frame.current.src = url
    return () => URL.revokeObjectURL(url)
  }, [preview])

  useEffect(() => {
    const controller = new AbortController()
    void api<Report[]>(token, path, { signal: controller.signal }).then(setReports).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [token, path])

  function retain(report: Report) {
    setReports((current) => [report, ...current.filter(({ id }) => id !== report.id)])
    setSelected(report)
  }

  async function openReport(existing?: Report) {
    setBusy(true)
    setError("")
    try {
      const report = existing ?? await api<Report>(token, path, { method: "POST" })
      const file = await apiBlob(token, `${path}/${report.id}/preview`)
      const hash = await crypto.subtle.digest("SHA-256", await file.arrayBuffer())
      const hex = Array.from(new Uint8Array(hash), (byte) => byte.toString(16).padStart(2, "0")).join("")
      if (hex !== report.sha256) throw new Error("The report preview could not be verified.")
      if (!report.approval) {
        const auth = browserAuth()
        if (!auth) throw new Error("Workspace sign-in is unavailable.")
        const { data, error } = await auth.auth.mfa.getAuthenticatorAssuranceLevel()
        if (error) throw new Error("Could not verify your session assurance. Try opening the report again.")
        setNeedsMfa(data.currentLevel !== "aal2")
      }
      setPreview(file)
      retain(report)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function approve() {
    if (!selected) return
    setBusy(true)
    setError("")
    try {
      const auth = browserAuth()
      const current = await auth?.auth.getSession()
      const accessToken = current?.data.session?.access_token
      if (!accessToken) throw new Error("Sign in again to approve this report.")
      retain(await api<Report>(accessToken, `${path}/${selected.id}/approve`, {
        method: "POST", body: JSON.stringify({ sha256: selected.sha256 }),
      }))
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function download() {
    if (!selected?.approval) return
    setBusy(true)
    setError("")
    try {
      const pdf = await apiBlob(token, `${path}/${selected.id}/download`)
      const href = URL.createObjectURL(pdf)
      const link = document.createElement("a")
      link.href = href
      link.download = "verifret-verification-report.pdf"
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(href), 1000)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return <section aria-label="Verification report" className="grid gap-3 border-t border-border pt-4">
    <div className="flex flex-wrap items-end gap-3">
      <button type="button" className={reviewClasses.button} disabled={busy} onClick={() => void openReport()}>
        Preview verification report
      </button>
      {reports.length > 0 && <label className="grid gap-1">
        Saved report
        <select aria-label="Saved report" className={reviewClasses.input} value={selected?.id ?? ""} disabled={busy}
          onChange={(event) => {
            const report = reports.find(({ id }) => id === event.target.value)
            if (report) void openReport(report)
          }}>
          <option value="" disabled>Select a saved report</option>
          {reports.map(({ id, created_at, approval }) => (
            <option value={id} key={id}>{new Date(created_at).toLocaleString()} · {approval ? "Approved" : "Awaiting approval"}</option>
          ))}
        </select>
      </label>}
    </div>
    {error && <p role="alert" className="text-ic-red">{error}</p>}
    {preview && selected && <>
      <iframe title="Verification report PDF preview" ref={frame}
        className="h-[65vh] w-full rounded-[var(--radius)] border border-border" />
      {selected.approval ? <div className="grid gap-2">
        <p role="status">Approved {new Date(selected.approval.approved_at).toLocaleString()}</p>
        <button type="button" className={reviewClasses.button} disabled={busy} onClick={() => void download()}>
          Download approved PDF
        </button>
      </div> : needsMfa ? <ReportMfa onVerified={() => setNeedsMfa(false)} /> : <button type="button" className={reviewClasses.button} disabled={busy} onClick={() => void approve()}>
        Approve report
      </button>}
    </>}
  </section>
}
