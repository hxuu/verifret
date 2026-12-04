"use client"

import { Fragment, useEffect, useState, type ReactNode } from "react"
import { api } from "./client"
import { VerificationReport } from "./verification-report"
import { FindingAcknowledgment, type Acknowledgment } from "./finding-acknowledgment"
import {
  fields, findingStatuses, reviewClasses, reviewStatuses, sourceLabel,
  type Finding, type RunSummary, type Source, type VerificationRun,
} from "./review-client"

export function VerificationResults({ token, operationPath, onEvidence }: {
  token: string
  operationPath: string
  onEvidence: (documentId: string, source: Source) => void
}) {
  const [runs, setRuns] = useState<RunSummary[]>([])
  const [run, setRun] = useState<VerificationRun>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const runsPath = `${operationPath}/runs`

  useEffect(() => {
    const controller = new AbortController()
    void api<RunSummary[]>(token, runsPath, { signal: controller.signal }).then(setRuns).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [runsPath, token])

  async function showRun(id?: string) {
    setBusy(true)
    setError("")
    try {
      const result = await api<VerificationRun>(token, id ? `${runsPath}/${id}` : runsPath, {
        method: id ? "GET" : "POST",
      })
      setRun(result)
      if (!id) setRuns((history) => [result, ...history])
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className={reviewClasses.panel} aria-label="Verification results">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-lg font-bold">Verification results</h3>
        <button type="button" className={reviewClasses.button} disabled={busy} onClick={() => void showRun()}>
          Run verification
        </button>
      </div>
      {runs.length > 0 && <label className="grid max-w-sm gap-1">
        Saved run
        <select aria-label="Saved run" className={reviewClasses.input} value={run?.id ?? ""} disabled={busy} onChange={(event) => {
          if (event.target.value) void showRun(event.target.value)
        }}>
          <option value="" disabled>Select a run</option>
          {runs.map(({ id, created_at }) => <option value={id} key={id}>{new Date(created_at).toLocaleString()}</option>)}
        </select>
      </label>}
      {error && <p role="alert" className="text-ic-red">{error}</p>}
      {run && <Fragment key={run.id}>
        <RunFindings token={token} run={run} path={`${runsPath}/${run.id}/acknowledgments`} onEvidence={onEvidence} />
        <VerificationReport token={token} path={`${runsPath}/${run.id}/reports`} />
      </Fragment>}
    </section>
  )
}

function RunFindings({ token, run, path, onEvidence }: {
  token: string
  run: VerificationRun
  path: string
  onEvidence: (documentId: string, source: Source) => void
}) {
  const [acknowledgments, setAcknowledgments] = useState<Acknowledgment[]>()
  const [error, setError] = useState("")

  useEffect(() => {
    const controller = new AbortController()
    void api<Acknowledgment[]>(token, path, { signal: controller.signal }).then(setAcknowledgments).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [path, token])

  return <>
    {error && <p role="alert" className="text-ic-red">{error}</p>}
    <ul className="grid gap-3">
      {run.findings.map((finding) => (
        <li key={finding.key}>
          <FindingCard finding={finding} onEvidence={onEvidence}>
            {finding.status !== "pass" && acknowledgments && (
              <FindingAcknowledgment token={token} path={path} findingKey={finding.key}
                recorded={acknowledgments.find((item) => item.finding_key === finding.key)}
                onRecorded={(item) => setAcknowledgments((current) => [
                  ...(current ?? []).filter((existing) => existing.id !== item.id), item,
                ])} />
            )}
          </FindingCard>
        </li>
      ))}
    </ul>
  </>
}

export function FindingCard({ finding, onEvidence, children }: {
  finding: Finding
  onEvidence: (documentId: string, source: Source) => void
  children?: ReactNode
}) {
  const statusClass = finding.status === "pass" ? "text-emerald-800" :
    finding.status === "fail" ? "text-ic-red" : "text-amber-800"
  return (
    <article className="grid gap-2 rounded-[var(--radius)] border border-border p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="font-bold">{finding.title}</h4>
        <span className={`font-semibold ${statusClass}`}>{findingStatuses[finding.status]}</span>
      </div>
      <p>{finding.message}</p>
      <p className="text-sm text-ic-muted">{finding.rule_id} · {finding.rule_version}</p>
      {finding.missing.length > 0 && <ul className="list-disc space-y-1 pl-5 text-sm">
        {finding.missing.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}
      </ul>}
      {finding.details.declared_kg !== undefined && <p className="text-sm">
        Exporter {finding.details.declared_kg} kg · Importer {finding.details.expected_kg} kg
      </p>}
      {finding.details.calculated !== undefined && <p className="text-sm">
        Calculated {finding.details.calculated} {finding.details.unit} · Declared {finding.details.declared} {finding.details.unit}
      </p>}
      {finding.evidence.length > 0 && <ul className="grid gap-2 sm:grid-cols-2">
        {finding.evidence.map((item, index) => {
          const source = item.source
          return <li key={`${item.field_revision_id ?? item.equation_revision_id ?? item.document_id}-${index}`}
            className="grid content-start gap-1 rounded-[var(--radius)] bg-background p-3 text-sm">
            <span className="font-semibold capitalize">{item.origin} · {item.filename} · v{item.document_version}</span>
            <span>{item.equation_expression ?? (item.field && fields[item.field])}</span>
            {item.status && <span>{reviewStatuses[item.status]}</span>}
            {item.entered_value !== null && <span>{item.entered_value} {item.entered_unit}</span>}
            {item.normalized !== null && item.entered_unit && <span>
              Normalized {item.normalized} {item.field?.endsWith("_weight") ? "kg" : item.entered_unit}
            </span>}
            {source && <button type="button" onClick={() => onEvidence(item.document_id, source)} className="justify-self-start underline">
              {sourceLabel(source)}
            </button>}
          </li>
        })}
      </ul>}
      {children}
    </article>
  )
}
