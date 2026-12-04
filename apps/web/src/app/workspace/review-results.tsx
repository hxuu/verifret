"use client"

import { Fragment, useEffect, useState, type ReactNode } from "react"
import { motion } from "motion/react"
import { Bot, Check, EyeOff, Loader2, RefreshCw, ShieldCheck, Sparkles } from "lucide-react"
import { cn } from "@/lib/utils"
import { api } from "./client"
import { FindingValidation } from "./finding-validation"
import { ui } from "./ui"
import { VerificationReport } from "./verification-report"
import { FindingAcknowledgment, type Acknowledgment } from "./finding-acknowledgment"
import {
  fields, findingStatuses, reviewClasses, reviewStatuses, sourceLabel,
  type Finding, type RunSummary, type Source, type VerificationRun,
} from "./review-client"

type ExtractedFact = {
  field: string; value: string; unit: string | null; quote: string; page: number | null; sheet: string | null
  cell: string | null; confidence: number
  status: "recorded" | "unchanged" | "kept_reviewer" | "rejected_before" | "conflict"; alternatives: string[]
}
type DocumentOutcome = {
  document_id: string; filename: string; backend: string | null; redacted: number; withheld: number
  facts: ExtractedFact[]; error: string | null
}
type AutoReview = { run: VerificationRun; documents: DocumentOutcome[]; pipeline: string[] }

const STEPS: [string, string][] = [
  ["censor", "Censor sensitive terms"], ["read", "AI reads every document"], ["ground", "Check each value against its quote"],
  ["guard", "Withhold anything sensitive"], ["record", "Record the readings"], ["check", "Compare all documents"],
  ["ask", "Ask you about mismatches"],
]
const FACT_STATUS: Record<ExtractedFact["status"], string> = {
  recorded: "Recorded", unchanged: "Unchanged", kept_reviewer: "Your reading kept", rejected_before: "You rejected this before",
  conflict: "Stated twice",
}

export function VerificationResults({ token, operationPath, onEvidence, onChanged }: {
  token: string
  operationPath: string
  onEvidence: (documentId: string, source: Source) => void
  onChanged?: () => void
}) {
  const [runs, setRuns] = useState<RunSummary[]>([])
  const [run, setRun] = useState<VerificationRun>()
  const [review, setReview] = useState<AutoReview>()
  const [busy, setBusy] = useState<"" | "auto" | "run">("")
  const [step, setStep] = useState(-1)
  const [error, setError] = useState("")
  const runsPath = `${operationPath}/runs`

  useEffect(() => {
    const controller = new AbortController()
    void api<RunSummary[]>(token, runsPath, { signal: controller.signal }).then(setRuns).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [runsPath, token])

  useEffect(() => {
    if (busy !== "auto") return
    const timer = window.setInterval(() => setStep((current) => Math.min(current + 1, STEPS.length - 2)), 900)
    return () => window.clearInterval(timer)
  }, [busy])

  async function automatic() {
    setBusy("auto")
    setStep(0)
    setError("")
    try {
      const result = await api<AutoReview>(token, `${operationPath}/auto-review`, { method: "POST" })
      setReview(result)
      setRun(result.run)
      setRuns((history) => [result.run, ...history])
      setStep(STEPS.length)
      onChanged?.()
    } catch (failure) {
      setError((failure as Error).message)
      setStep(-1)
    } finally {
      setBusy("")
    }
  }

  async function showRun(id?: string) {
    setBusy("run")
    setError("")
    try {
      const result = await api<VerificationRun>(token, id ? `${runsPath}/${id}` : runsPath, {
        method: id ? "GET" : "POST",
      })
      setRun(result)
      if (!id) { setRuns((history) => [result, ...history]); setReview(undefined) }
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy("")
    }
  }

  const open = run?.findings.filter((item) => item.status === "fail").length ?? 0
  return (
    <section className={reviewClasses.panel} aria-label="Verification results">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="font-semi text-lg font-bold">Automatic review</h3>
          <p className="max-w-xl text-sm text-ic-muted">The AI reads every document of this procedure, checks each value against the document,
            and compares all documents with each other. You only answer when something does not match.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={reviewClasses.button} disabled={!!busy} onClick={() => void automatic()}>
            {busy === "auto" ? <Loader2 className="size-4 animate-spin" /> : <Sparkles className="size-4" />}Run automatic review
          </button>
          <button type="button" className={ui.secondary} disabled={!!busy} onClick={() => void showRun()}>
            {busy === "run" ? <Loader2 className="size-4 animate-spin" /> : <RefreshCw className="size-4" />}Re-check without reading
          </button>
        </div>
      </div>

      {step >= 0 && (
        <ol className="grid gap-2 sm:grid-cols-7" aria-label="Review steps">
          {STEPS.map(([key, label], index) => {
            const done = step > index || step === STEPS.length
            const active = step === index && busy === "auto"
            return (
              <motion.li key={key} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.05 }}
                className={cn("flex items-center gap-2 rounded-[var(--radius)] border px-2.5 py-2 text-xs font-medium sm:flex-col sm:items-start",
                  done ? "border-ic-blue/40 bg-ic-tint text-ic-blue-text" : active ? "border-ic-violet bg-ic-violet-wash text-ic-ink" : "border-border text-ic-muted")}>
                {done ? <Check className="size-3.5" /> : active ? <Loader2 className="size-3.5 animate-spin" /> : <span className="size-3.5 text-center">{index + 1}</span>}
                {label}
              </motion.li>
            )
          })}
        </ol>
      )}

      {review && <ReviewOutcome review={review} />}

      {runs.length > 0 && <label className="grid max-w-sm gap-1 text-sm font-medium">
        Saved run
        <select aria-label="Saved run" className={reviewClasses.input} value={run?.id ?? ""} disabled={!!busy} onChange={(event) => {
          if (event.target.value) void showRun(event.target.value)
        }}>
          <option value="" disabled>Select a run</option>
          {runs.map(({ id, created_at }) => <option value={id} key={id}>{new Date(created_at).toLocaleString()}</option>)}
        </select>
      </label>}
      {error && <p role="alert" className="text-ic-red">{error}</p>}
      {run && <Fragment key={run.id}>
        <p className="text-sm font-semibold">{open === 0 ? "No mismatch to validate." : `${open} finding${open === 1 ? " needs" : "s need"} your validation.`}</p>
        <RunFindings token={token} run={run} path={`${runsPath}/${run.id}`} onEvidence={onEvidence} onChanged={onChanged} />
        <VerificationReport token={token} path={`${runsPath}/${run.id}/reports`} />
      </Fragment>}
    </section>
  )
}

function ReviewOutcome({ review }: { review: AutoReview }) {
  const redacted = review.documents.reduce((sum, item) => sum + item.redacted, 0)
  const withheld = review.documents.reduce((sum, item) => sum + item.withheld, 0)
  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap gap-2 text-xs">
        <span className="flex items-center gap-1 rounded-full bg-ic-ink px-2.5 py-1 font-semibold text-white"><EyeOff className="size-3.5" />{redacted} sensitive term{redacted === 1 ? "" : "s"} censored before reading</span>
        {withheld > 0 && <span className="flex items-center gap-1 rounded-full bg-ic-violet px-2.5 py-1 font-semibold text-white"><ShieldCheck className="size-3.5" />{withheld} AI answer{withheld === 1 ? "" : "s"} withheld</span>}
      </div>
      <div className="grid gap-2 md:grid-cols-2">
        {review.documents.map((item) => (
          <div key={item.document_id} className="grid content-start gap-1.5 rounded-[var(--radius)] border border-border bg-white p-3 text-sm">
            <p className="font-semibold break-all">{item.filename}</p>
            {item.error ? <p className="text-ic-red">{item.error}</p> : item.facts.length === 0
              ? <p className="text-ic-muted">No value could be proven from this document.</p>
              : <ul className="grid gap-1">
                {item.facts.map((fact, index) => (
                  <li key={`${fact.field}-${index}`} className="flex flex-wrap items-baseline justify-between gap-2">
                    <span>{fields[fact.field as keyof typeof fields] ?? fact.field} · <strong>{fact.value} {fact.unit ?? ""}</strong>
                      {fact.alternatives.length > 0 && <span className="text-ic-red"> (also {fact.alternatives.join(", ")})</span>}</span>
                    <span className={cn("text-xs", fact.status === "recorded" ? "text-ic-blue-text" : fact.status === "conflict" ? "text-ic-red" : "text-ic-muted")}>
                      {FACT_STATUS[fact.status]}
                    </span>
                  </li>
                ))}
              </ul>}
          </div>
        ))}
      </div>
    </div>
  )
}

function RunFindings({ token, run, path, onEvidence, onChanged }: {
  token: string
  run: VerificationRun
  path: string
  onEvidence: (documentId: string, source: Source) => void
  onChanged?: () => void
}) {
  const [acknowledgments, setAcknowledgments] = useState<Acknowledgment[]>()
  const [error, setError] = useState("")
  const [showPassing, setShowPassing] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    void api<Acknowledgment[]>(token, `${path}/acknowledgments`, { signal: controller.signal }).then(setAcknowledgments).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [path, token])

  const order = { fail: 0, needs_input: 1, pass: 2 } as const
  const sorted = [...run.findings].sort((a, b) => order[a.status] - order[b.status])
  const passing = sorted.filter((item) => item.status === "pass").length
  const visible = showPassing ? sorted : sorted.filter((item) => item.status !== "pass")
  const record = (item: Acknowledgment) => setAcknowledgments((current) => [
    ...(current ?? []).filter((existing) => existing.id !== item.id), item,
  ])

  return <>
    {error && <p role="alert" className="text-ic-red">{error}</p>}
    <ul className="grid gap-3">
      {visible.map((finding) => (
        <li key={finding.key}>
          <FindingCard finding={finding} onEvidence={onEvidence}>
            {finding.status !== "pass" && acknowledgments && (finding.details.validation === "required"
              ? <FindingValidation token={token} path={`${path}/validations`} finding={finding}
                recorded={acknowledgments.find((item) => item.finding_key === finding.key)}
                onRecorded={(item, excluded) => { record(item); if (excluded) onChanged?.() }} />
              : <FindingAcknowledgment token={token} path={`${path}/acknowledgments`} findingKey={finding.key}
                recorded={acknowledgments.find((item) => item.finding_key === finding.key)} onRecorded={record} />)}
          </FindingCard>
        </li>
      ))}
    </ul>
    {passing > 0 && <button type="button" className={ui.ghost + " justify-self-start"} onClick={() => setShowPassing((value) => !value)}>
      {showPassing ? "Hide" : "Show"} {passing} passing check{passing === 1 ? "" : "s"}
    </button>}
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
    <article className={cn("grid gap-2 rounded-[var(--radius)] border bg-white p-4",
      finding.status === "fail" ? "border-ic-red/40 shadow-[inset_3px_0_0_var(--ic-red)]" : finding.status === "needs_input" ? "border-ic-ochre/40" : "border-border")}>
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
            <span className="flex flex-wrap items-center gap-1.5 font-semibold"><span className="capitalize">{item.origin}</span> · {item.filename} · v{item.document_version}
              {item.extracted_by === "model" && <span className="inline-flex items-center gap-1 rounded-full bg-ic-violet-wash px-1.5 text-xs text-ic-violet"><Bot className="size-3" />AI</span>}
            </span>
            {item.quote && <span className="text-ic-muted">“{item.quote}”</span>}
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
