"use client"

import { useEffect, useState, type FormEvent } from "react"
import { api } from "./client"
import { reviewClasses } from "./review-client"

const { panel, input, button } = reviewClasses

type Backend = "inherit" | "stub" | "codex" | "openai"

type ProviderView = {
  backend: Backend
  effective_backend: string
  effective_model: string | null
  model: string | null
  base_url: string | null
  hint: string
  configured: boolean
  source: "server" | "workspace"
  updated_at: string | null
  server_backend: string
  server_model: string
  server_ready: boolean
}

type TestResult = {
  backend: string
  model: string | null
  suggestions: { field: string; value: string; unit: string | null; quote: string }[]
}

const modes: { key: Backend; title: string; body: string }[] = [
  {
    key: "inherit",
    title: "Use the pilot default",
    body: "Follow whatever reader the pilot operator configured. Nothing is stored for this workspace.",
  },
  {
    key: "stub",
    title: "Quick reader",
    body: "No model and no key. It matches labels and numbers already visible on the page. Best for a first look.",
  },
  {
    key: "codex",
    title: "My Codex login",
    body: "Paste the contents of ~/.codex/auth.json. The pilot uses it for this workspace only.",
  },
  {
    key: "openai",
    title: "OpenAI-compatible provider",
    body: "Point at OpenRouter, vLLM, Ollama, or any gateway that speaks /chat/completions.",
  },
]

export function ExtractionSettings({ token }: { token: string }) {
  const [view, setView] = useState<ProviderView>()
  const [backend, setBackend] = useState<Backend>("inherit")
  const [model, setModel] = useState("")
  const [baseUrl, setBaseUrl] = useState("")
  const [apiKey, setApiKey] = useState("")
  const [authJson, setAuthJson] = useState("")
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const [test, setTest] = useState<TestResult>()
  const [busy, setBusy] = useState(false)
  const [testing, setTesting] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    void api<ProviderView>(token, "/provider", { signal: controller.signal }).then((next) => {
      setView(next)
      setBackend(next.backend)
      setModel(next.model ?? "")
      setBaseUrl(next.base_url ?? "")
    }).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [token])

  function payload() {
    return {
      backend,
      model: model.trim() || null,
      base_url: baseUrl.trim() || null,
      api_key: apiKey || null,
      auth_json: authJson.trim() || null,
    }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError("")
    setNotice("")
    setTest(undefined)
    try {
      const next = await api<ProviderView>(token, "/provider", {
        method: "PUT", body: JSON.stringify(payload()),
      })
      setView(next)
      setApiKey("")
      setAuthJson("")
      setNotice("Reader saved. It is used on the next suggestion request.")
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function runTest() {
    setTesting(true)
    setError("")
    setNotice("")
    setTest(undefined)
    try {
      setTest(await api<TestResult>(token, "/provider/test", {
        method: "POST", body: backend === "inherit" ? "null" : JSON.stringify(payload()),
      }))
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setTesting(false)
    }
  }

  async function reset() {
    setBusy(true)
    setError("")
    setNotice("")
    setTest(undefined)
    try {
      const next = await api<ProviderView>(token, "/provider", { method: "DELETE" })
      setView(next)
      setBackend(next.backend)
      setModel("")
      setBaseUrl("")
      setApiKey("")
      setAuthJson("")
      setNotice("Using the pilot default again.")
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className={panel} aria-label="AI reader settings">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold">AI reader</h2>
          <p className="mt-1 max-w-2xl text-sm text-ic-muted">
            Choose how the pilot reads your paperwork. A reader only proposes fields with a quote.
            You still confirm every value before it is saved.
          </p>
        </div>
        {view && <span className="rounded-full border border-border px-3 py-1 text-xs font-semibold">
          {view.source === "workspace" ? "Workspace reader" : "Pilot default"}
          {view.effective_backend ? ` · ${view.effective_backend}` : ""}
        </span>}
      </div>

      {view && (
        <div className="grid gap-1 rounded-[var(--radius)] bg-ic-tint p-3 text-sm">
          <p><strong>In use:</strong> {view.effective_backend}{view.effective_model ? ` · ${view.effective_model}` : ""}</p>
          {view.source === "workspace" && view.hint && <p className="text-ic-muted">Credential: {view.hint}</p>}
          {view.source === "server" && !view.server_ready && <p className="text-ic-muted">
            The pilot default is off. Choose Quick reader or add your own reader below.
          </p>}
          {view.updated_at && <p className="text-ic-muted">Updated {new Date(view.updated_at).toLocaleString()}</p>}
        </div>
      )}

      <form onSubmit={save} className="grid gap-4">
        <fieldset className="grid gap-2">
          <legend className="sr-only">Reader</legend>
          {modes.map((mode) => (
            <label key={mode.key} className={`grid cursor-pointer gap-1 rounded-[var(--radius)] border p-3 ${
              backend === mode.key ? "border-ic-violet bg-ic-violet-wash" : "border-border"
            }`}>
              <span className="flex items-center gap-2 font-semibold">
                <input type="radio" name="backend" value={mode.key} checked={backend === mode.key}
                  onChange={() => { setBackend(mode.key); setTest(undefined); setError("") }} />
                {mode.title}
              </span>
              <span className="pl-6 text-sm text-ic-muted">{mode.body}</span>
            </label>
          ))}
        </fieldset>

        {backend === "codex" && (
          <div className="grid gap-3 rounded-[var(--radius)] border border-border p-3">
            <label className="grid gap-1">Codex auth file
              <textarea value={authJson} onChange={(event) => setAuthJson(event.target.value)}
                className={`${input} min-h-28 font-mono text-xs`} spellCheck={false}
                placeholder='{ "auth_mode": "chatgpt", "tokens": { ... } }' />
            </label>
            <p className="text-sm text-ic-muted">
              Open <code>~/.codex/auth.json</code> on your computer and paste the whole file. Leave this blank to
              keep the credential already on the pilot. It is encrypted before it is written to disk.
            </p>
            <label className="grid gap-1">Model
              <input value={model} onChange={(event) => setModel(event.target.value)} className={input}
                placeholder="gpt-6.2-sol" />
            </label>
          </div>
        )}

        {backend === "openai" && (
          <div className="grid gap-3 rounded-[var(--radius)] border border-border p-3 sm:grid-cols-2">
            <label className="grid gap-1 sm:col-span-2">Base URL
              <input value={baseUrl} onChange={(event) => setBaseUrl(event.target.value)} className={input}
                placeholder="https://openrouter.ai/api/v1" inputMode="url" />
            </label>
            <label className="grid gap-1">Model
              <input value={model} onChange={(event) => setModel(event.target.value)} className={input}
                placeholder="gpt-4o-mini" />
            </label>
            <label className="grid gap-1">API key
              <input value={apiKey} onChange={(event) => setApiKey(event.target.value)} className={input}
                type="password" autoComplete="off" placeholder={view?.hint || "sk-…"} />
            </label>
            <p className="text-sm text-ic-muted sm:col-span-2">
              The pilot calls <code>/chat/completions</code> from the server, so the key never reaches the browser
              again. Private and plain-HTTP addresses are refused on the public pilot.
            </p>
          </div>
        )}

        {error && <p role="alert" className="text-ic-red">{error}</p>}
        {notice && <p role="status" className="text-ic-blue-text">{notice}</p>}

        {test && (
          <div className="grid gap-1 rounded-[var(--radius)] border border-ic-violet bg-ic-violet-wash p-3 text-sm">
            <p><strong>Reader answered:</strong> {test.backend}{test.model ? ` · ${test.model}` : ""}</p>
            {test.suggestions.length > 0
              ? <ul className="grid gap-1 text-ic-muted">
                {test.suggestions.map((item) => <li key={`${item.field}:${item.value}`}>
                  {item.field} = {item.value} {item.unit} · “{item.quote}”
                </li>)}
              </ul>
              : <p className="text-ic-muted">The reader answered but found no grounded fields in the test page.</p>}
          </div>
        )}

        <div className="flex flex-wrap items-center gap-3">
          <button className={button} disabled={busy || testing}>{busy ? "Saving…" : "Save reader"}</button>
          <button type="button" className="underline" disabled={testing || backend === "inherit"}
            onClick={() => void runTest()}>{testing ? "Testing…" : "Test this reader"}</button>
          {view?.source === "workspace" && <button type="button" className="underline" disabled={busy}
            onClick={() => void reset()}>Use the pilot default</button>}
        </div>
      </form>

      <p className="border-t border-border pt-3 text-xs text-ic-muted">
        Test data only. Do not paste credentials you also use for real business files. A reader that is not
        grounded is dropped; a reader failure never writes a field.
      </p>
    </section>
  )
}
