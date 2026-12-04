"use client"

import { useEffect, useState, type FormEvent } from "react"
import { api, type IntakeDocument } from "./client"
import {
  fields, reviewClasses, reviewStatuses, sourceLabel, workbookValue,
  type Box, type EquationRevision, type FieldName, type FieldRevision, type ReviewStatus, type Snapshot, type Source, type Target,
} from "./review-client"

const { button, input } = reviewClasses
type SourceControls = { source: Source | null; onSource: (source: Source) => void }
type FormProps = SourceControls & { document: IntakeDocument; token: string; operationPath: string; onSaved: () => void }
type FieldSuggestion = {
  field: FieldName
  value: string
  unit: string | null
  quote: string
  page: number | null
  sheet: string | null
  cell: string | null
  confidence: number
  source: Source | null
  needs_region: boolean
}
type SuggestionResult = {
  backend: string
  model: string | null
  cached: boolean
  fallback_reason: string | null
  redacted?: number
  suggestions: FieldSuggestion[]
}

export function DocumentObservations({
  operationPath, document, token, source, onSource, snapshot, onSaved, readOnly,
}: FormProps & { snapshot: Snapshot | undefined; readOnly: boolean }) {
  const [fieldsForDocument, setFields] = useState<FieldRevision[]>([])
  const [equations, setEquations] = useState<EquationRevision[]>([])
  const [fieldRevision, setFieldRevision] = useState<FieldRevision>()
  const [equationRevision, setEquationRevision] = useState<EquationRevision>()
  const [active, setActive] = useState<"field" | "equation">("field")
  const [history, setHistory] = useState<FieldRevision[]>([])
  const [error, setError] = useState("")
  const [suggestions, setSuggestions] = useState<FieldSuggestion[]>([])
  const [suggestMeta, setSuggestMeta] = useState("")
  const [suggestBusy, setSuggestBusy] = useState(false)
  const [prefill, setPrefill] = useState<FieldSuggestion | null>(null)
  const documentPath = `${operationPath}/documents/${document.id}`

  async function findSuggestions() {
    setSuggestBusy(true)
    setError("")
    try {
      const result = await api<SuggestionResult>(token, `${documentPath}/suggestions`, { method: "POST" })
      setSuggestions(result.suggestions)
      const source = result.backend === "stub" ? "quick reader" : `model ${result.model ?? result.backend}`
      setSuggestMeta((result.suggestions.length
        ? `${result.suggestions.length} suggestion${result.suggestions.length === 1 ? "" : "s"} from ${source}${result.cached ? " (cached)" : ""}. Check each quote before you save.`
        : `The ${source} found no grounded fields. You can still mark the page yourself.`)
        + (result.redacted ? ` ${result.redacted} sensitive term${result.redacted === 1 ? " was" : "s were"} hidden from the model.` : ""))
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setSuggestBusy(false)
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    void Promise.all([
      api<FieldRevision[]>(token, `${documentPath}/fields`, { signal: controller.signal }),
      api<EquationRevision[]>(token, `${documentPath}/equations`, { signal: controller.signal }),
    ]).then(([nextFields, nextEquations]) => {
      setFields(nextFields)
      setEquations(nextEquations)
    }).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [documentPath, token])

  function fieldSaved(revision: FieldRevision) {
    setFields((current) => [...current.filter((item) => item.observation_id !== revision.observation_id), revision])
    setFieldRevision(undefined)
    setHistory([])
    onSaved()
  }

  function equationSaved(revision: EquationRevision) {
    setEquations((current) => [...current.filter((item) => item.observation_id !== revision.observation_id), revision])
    setEquationRevision(undefined)
    onSaved()
  }

  async function showHistory(revision: FieldRevision) {
    setError("")
    try {
      setHistory(await api<FieldRevision[]>(token, `${operationPath}/fields/${revision.observation_id}/history`))
    } catch (failure) {
      setError((failure as Error).message)
    }
  }

  return <div className="grid gap-4">
    <h4 className="text-lg font-bold">Source evidence</h4>
    {error && <p role="alert" className="text-ic-red">{error}</p>}
    {!readOnly && <>
      <section className="grid gap-2 rounded-[var(--radius)] border border-border bg-background p-3" aria-label="Field suggestions">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="font-semibold">Find fields for me</p>
            <p className="text-sm text-ic-muted">A suggestion is only a guess. Check the quote, then save it as evidence.</p>
          </div>
          <button type="button" className={button} disabled={suggestBusy} onClick={() => void findSuggestions()}>
            {suggestBusy ? "Reading…" : "Suggest fields"}
          </button>
        </div>
        {suggestMeta && <p role="status" className="text-sm">{suggestMeta}</p>}
        {suggestions.length > 0 && <ul className="grid gap-2">
          {suggestions.map((item, index) => <li key={`${item.field}:${item.quote}:${index}`}
            className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border p-2 text-sm">
            <div className="grid gap-1">
              <p><strong>{fields[item.field]}</strong> · {item.value} {item.unit}</p>
              <p className="text-ic-muted">Quote: “{item.quote}”</p>
              <p className="text-ic-muted">
                {item.source ? sourceLabel(item.source) : item.page ? `Page ${item.page} · drag the quote on the preview` : "Mark the region yourself"}
                {` · ${Math.round(item.confidence * 100)}% sure`}
              </p>
            </div>
            <button type="button" className="underline" onClick={() => {
              if (item.source) onSource(item.source)
              setPrefill(item)
              setActive("field")
            }}>Use</button>
          </li>)}
        </ul>}
      </section>
      <div className="flex flex-wrap gap-2" aria-label="Evidence type">
        <button type="button" aria-pressed={active === "field"} onClick={() => setActive("field")}
          className="rounded-md border border-border px-3 py-2 aria-pressed:border-ic-violet aria-pressed:bg-ic-violet-wash">
          Field evidence
        </button>
        <button type="button" aria-pressed={active === "equation"} onClick={() => setActive("equation")}
          className="rounded-md border border-border px-3 py-2 aria-pressed:border-ic-violet aria-pressed:bg-ic-violet-wash">
          Document equation
        </button>
      </div>
      {active === "field"
        ? <FieldForm key={prefill ? `prefill:${prefill.field}:${prefill.quote}` : fieldRevision?.id ?? "new"}
          {...{ operationPath, document, token, source, onSource }}
          prefill={prefill} revision={fieldRevision}
          onSaved={(row) => { setPrefill(null); fieldSaved(row) }} onCancel={() => setFieldRevision(undefined)} />
        : <EquationForm key={equationRevision?.id ?? "new"} {...{ operationPath, document, token, source, onSource }}
          revision={equationRevision} snapshot={snapshot} onSaved={equationSaved} onCancel={() => setEquationRevision(undefined)} />}
    </>}
    {fieldsForDocument.length > 0 && <ul className="grid gap-2" aria-label="Saved field evidence">
      {fieldsForDocument.map((item) => <li key={item.id} className="grid gap-1 rounded-[var(--radius)] border border-border p-3 text-sm">
        <p className="flex flex-wrap items-center gap-2 font-semibold">{fields[item.field]} · {item.scope} · {reviewStatuses[item.status]}
          {item.extracted_by === "model" && <span className="rounded-full bg-ic-violet-wash px-2 py-0.5 text-xs text-ic-violet">Read by AI{item.confidence ? ` · ${Math.round(item.confidence * 100)}%` : ""}</span>}
        </p>
        {item.quote && <p className="text-ic-muted">“{item.quote}”</p>}
        {item.alternatives && item.alternatives.length > 0 && <p className="text-ic-red">Also stated: {item.alternatives.join(", ")}</p>}
        <p>{sourceLabel(item.source)} · Revision {item.revision}</p>
        {item.original_reading !== null && <p>Original reading · {item.original_reading}</p>}
        {item.entered_value !== null && <p>Reviewed value · {item.entered_value} {item.entered_unit}</p>}
        <div className="flex flex-wrap gap-3">
          {!readOnly && <button type="button" onClick={() => {
            onSource(item.source)
            setPrefill(null)
            setFieldRevision(item)
            setActive("field")
          }} className="underline">Revise {fields[item.field]}</button>}
          <button type="button" className="underline" onClick={() => void showHistory(item)}>Revision history</button>
        </div>
      </li>)}
    </ul>}
    {history.length > 0 && <section aria-label="Field revision history" className="grid gap-2 rounded-[var(--radius)] bg-background p-3 text-sm">
      <button type="button" className="justify-self-start underline" onClick={() => setHistory([])}>Close history</button>
      {history.map((item) => <p key={item.id}>
        Revision {item.revision} · {reviewStatuses[item.status]} · {item.entered_value} {item.entered_unit}
        {item.original_reading && ` · Original reading ${item.original_reading}`}
      </p>)}
    </section>}
    {equations.length > 0 && <ul className="grid gap-2" aria-label="Saved document equations">
      {equations.map((item) => <li key={item.id} className="grid gap-1 rounded-[var(--radius)] border border-border p-3 text-sm">
        <p className="font-semibold">{item.key} · {reviewStatuses[item.status]}</p>
        <p>{item.expression}</p>
        <p>{sourceLabel(item.source)} · Revision {item.revision}</p>
        {!readOnly && <button type="button" onClick={() => {
          onSource(item.source)
          setEquationRevision(item)
          setActive("equation")
        }} className="justify-self-start underline">Revise equation</button>}
      </li>)}
    </ul>}
  </div>
}

function Location({ source, onSource, pinned = false }: SourceControls & { pinned?: boolean }) {
  if (!source) return <p role="status" className="text-sm text-ic-muted">Select a cell in the workbook preview.</p>
  if (source.format === "xlsx" || pinned) return <p className="text-sm font-semibold">Source · {sourceLabel(source)}</p>
  return <fieldset className="grid gap-1">
    <legend className="text-sm font-semibold">Source region {source.format === "pdf" && `· Page ${source.page}`}</legend>
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
      {(["Left", "Top", "Right", "Bottom"] as const).map((label, index) => (
        <label key={label} className="grid gap-1 text-sm">{label}
          <input type="number" className={input} min={0} step="any" aria-label={label}
            value={source.box[index]} required onChange={(event) => {
              const box: Box = [...source.box]
              box[index] = Number(event.target.value)
              onSource({ ...source, box })
            }} />
        </label>
      ))}
    </div>
  </fieldset>
}

function Status({ previous }: { previous?: ReviewStatus }) {
  return <label className="grid gap-1">Review status
    <select name="status" aria-label="Review status" className={input} defaultValue={previous === "unavailable" ? "unconfirmed" : previous ?? "unconfirmed"}>
      <option value="unconfirmed">Unconfirmed</option>
      <option value="confirmed">Confirmed</option>
      <option value="ambiguous">Ambiguous</option>
      {previous && <option value="excluded">Excluded</option>}
    </select>
  </label>
}

function FieldForm({ operationPath, document, token, source, revision, prefill, onSource, onSaved, onCancel }:
  Omit<FormProps, "onSaved"> & {
    revision?: FieldRevision; prefill?: FieldSuggestion | null
    onSaved: (row: FieldRevision) => void; onCancel: () => void
  }) {
  const [field, setField] = useState<FieldName>(revision?.field ?? prefill?.field ?? "gross_weight")
  const [value, setValue] = useState<string | null>(revision?.entered_value ?? prefill?.value ?? null)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  const pinned = revision?.source ?? source
  const shownValue = value ?? (field.endsWith("_present") ? "" : workbookValue(document, pinned) ?? "")

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!pinned) return
    const data = new FormData(event.currentTarget)
    const path = revision ? `${operationPath}/fields/${revision.observation_id}`
      : `${operationPath}/documents/${document.id}/fields`
    setBusy(true)
    setError("")
    try {
      const result = await api<FieldRevision>(token, path, {
        method: revision ? "PUT" : "POST",
        body: JSON.stringify({
          field, scope: revision?.scope ?? data.get("scope"), status: data.get("status"), source: pinned,
          value: shownValue || null, unit: data.get("unit") || null,
        }),
      })
      setValue(null)
      onSaved(result)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return <form onSubmit={save} className="grid gap-3 rounded-[var(--radius)] bg-background p-4" aria-label="Field evidence form">
    <Location source={pinned} onSource={onSource} pinned={!!revision} />
    <div className="grid gap-3 sm:grid-cols-2">
      <label className="grid gap-1">Field
        <select aria-label="Field" className={input} value={field} disabled={!!revision} onChange={(event) => {
          setValue(null)
          setField(event.target.value as FieldName)
        }}>
          {Object.entries(fields).filter(([key]) => document.format !== "xlsx" || !key.endsWith("_present"))
            .map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
      </label>
      <label className="grid gap-1">Scope
        <input className={input} name="scope" defaultValue={revision?.scope ?? "shipment"} readOnly={!!revision} required maxLength={64} />
      </label>
      <label className="grid gap-1">Value
        {field.endsWith("_present")
          ? <select aria-label="Value" className={input} value={shownValue} onChange={(event) => setValue(event.target.value)}>
            <option value="">Choose an observation</option>
            <option value="present">Present</option><option value="absent">Absent</option><option value="unclear">Unclear</option>
          </select>
          : <input className={input} value={shownValue} onChange={(event) => setValue(event.target.value)} maxLength={240}
            placeholder={field.endsWith("_date") ? "YYYY-MM-DD" : undefined} />}
      </label>
      {field.endsWith("_weight") && <label className="grid gap-1">Unit
        <select className={input} name="unit" aria-label="Unit" defaultValue={revision?.entered_unit ?? prefill?.unit ?? "kg"}>
          <option value="kg">kg</option><option value="g">g</option><option value="t">t</option><option value="lb">lb</option>
        </select>
      </label>}
      {field.endsWith("_amount") && <label className="grid gap-1">Unit
        <input name="unit" className={input} defaultValue={revision?.entered_unit ?? prefill?.unit ?? ""} maxLength={3} placeholder="Currency code" />
      </label>}
      <Status previous={revision?.status} />
    </div>
    {field.endsWith("_present") && <p className="text-sm text-ic-muted">
      Inspect the selected region. A printed label alone supplies no evidence of a mark.
    </p>}
    {error && <p role="alert" className="text-ic-red">{error}</p>}
    <div className="flex flex-wrap items-center gap-3">
      <button type="submit" className={button} disabled={busy || !pinned}>Save field</button>
      {revision && <button type="button" className="underline" onClick={onCancel}>Cancel revision</button>}
    </div>
  </form>
}

function EquationForm({ operationPath, document, token, source, revision, snapshot, onSource, onSaved, onCancel }:
  Omit<FormProps, "onSaved"> & {
    revision?: EquationRevision; snapshot?: Snapshot; onSaved: (row: EquationRevision) => void; onCancel: () => void
  }) {
  const [arithmetic, setArithmetic] = useState(revision?.operation ?? "sum")
  const [inputCount, setInputCount] = useState(revision?.inputs.length ?? 2)
  const [expression, setExpression] = useState<string | null>(revision?.expression ?? null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const pinned = revision?.source ?? source
  const shownExpression = expression ?? workbookValue(document, pinned) ?? ""
  const docs = new Map(snapshot?.documents.map((item) => [item.id, item]))
  const fieldOptions = new Map<string, string>()
  const equationOptions = new Map<string, string>()
  for (const field of snapshot?.fields ?? []) {
    const doc = docs.get(field.document_id)
    if (!doc || field.status === "excluded") continue
    if (!field.field.endsWith("_weight") && !field.field.endsWith("_amount")) continue
    const target: Target = { kind: "field", series_id: doc.series_id, field: field.field, scope: field.scope }
    fieldOptions.set(JSON.stringify(target), `${doc.filename} · ${fields[field.field]} · ${field.scope}`)
  }
  for (const equation of snapshot?.equations ?? []) {
    const doc = docs.get(equation.document_id)
    if (!doc || equation.status === "excluded") continue
    const target: Target = { kind: "equation", series_id: doc.series_id, key: equation.key }
    equationOptions.set(JSON.stringify(target), `${doc.filename} · Equation ${equation.key}`)
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!pinned) return
    setError("")
    setBusy(true)
    const data = new FormData(event.currentTarget)
    const path = revision ? `${operationPath}/equations/${revision.observation_id}`
      : `${operationPath}/documents/${document.id}/equations`
    try {
      const result = await api<EquationRevision>(token, path, {
        method: revision ? "PUT" : "POST",
        body: JSON.stringify({
          key: revision?.key ?? data.get("key"),
          source: pinned, operation: arithmetic, status: data.get("status"), expression: shownExpression,
          declared: JSON.parse(String(data.get("declared"))),
          inputs: Array.from({ length: inputCount }, (_, index) => JSON.parse(String(data.get(`input-${index + 1}`)))),
        }),
      })
      setExpression(null)
      onSaved(result)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return <form onSubmit={save} className="grid gap-3 rounded-[var(--radius)] bg-background p-4" aria-label="Document equation form">
    <Location source={pinned} onSource={onSource} pinned={!!revision} />
    <div className="grid gap-3 sm:grid-cols-2">
      <label className="grid gap-1">Equation key
        <input className={input} name="key" defaultValue={revision?.key} readOnly={!!revision} required
          pattern="[a-z0-9][a-z0-9\x2d]{0,63}" placeholder="net-weight-definition" />
      </label>
      <label className="grid gap-1">Arithmetic
        <select value={arithmetic} aria-label="Arithmetic" className={input} onChange={(event) => {
          const operation = event.target.value as "sum" | "difference"
          setArithmetic(operation)
          if (operation === "difference") setInputCount(2)
        }}>
          <option value="sum">Addition</option><option value="difference">Subtraction (input 1 minus input 2)</option>
        </select>
      </label>
    </div>
    <label className="grid gap-1">Equation text
      <input className={input} value={shownExpression} onChange={(event) => setExpression(event.target.value)} maxLength={1024} required />
    </label>
    <TargetSelect name="declared" label="Declared result" options={fieldOptions} prior={revision?.declared} />
    {Array.from({ length: inputCount }, (_, index) => <TargetSelect key={index} name={`input-${index + 1}`}
      label={`Input ${index + 1}`} options={new Map([...fieldOptions, ...equationOptions])} prior={revision?.inputs[index]} />)}
    {arithmetic === "sum" && <div className="flex flex-wrap gap-3 text-sm">
      {inputCount < 8 && <button type="button" onClick={() => setInputCount(inputCount + 1)} className="underline">Add input</button>}
      {inputCount > 2 && <button type="button" onClick={() => setInputCount(inputCount - 1)} className="underline">Remove last input</button>}
    </div>}
    <Status previous={revision?.status} />
    {error && <p role="alert" className="text-ic-red">{error}</p>}
    <div className="flex flex-wrap items-center gap-3">
      <button type="submit" className={button} disabled={busy || !pinned}>Save equation</button>
      {revision && <button type="button" className="underline" onClick={onCancel}>Cancel revision</button>}
    </div>
  </form>
}

function TargetSelect({ name, label, options, prior }: {
  name: string; label: string; options: Map<string, string>; prior?: Target
}) {
  const previous = prior && JSON.stringify(prior)
  return <label className="grid gap-1">{label}
    <select name={name} aria-label={label} className={input} defaultValue={previous ?? ""} required>
      <option value="">Select source</option>
      {previous && !options.has(previous) && <option value={previous}>Unresolved previous reference</option>}
      {[...options].map(([value, description]) => <option value={value} key={value}>{description}</option>)}
    </select>
  </label>
}
