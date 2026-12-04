import { createClient, type SupabaseClient } from "@supabase/supabase-js"

const apiBase = process.env.NEXT_PUBLIC_VERIFRET_API_URL ?? "http://localhost:8000"
const authUrl = process.env.NEXT_PUBLIC_SUPABASE_URL
const authKey = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
export const authConfigured = Boolean(authUrl && authKey)
let client: SupabaseClient | undefined

export function browserAuth() {
  if (!authUrl || !authKey) return undefined
  return client ??= createClient(authUrl, authKey, {
    auth: { detectSessionInUrl: false, persistSession: true, autoRefreshToken: true, flowType: "implicit" },
  })
}

/** An API failure that keeps the HTTP status so callers can react to 401/403/409. */
export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message)
  }
}

function detailMessage(detail: unknown): string | undefined {
  if (typeof detail === "string") return detail
  if (Array.isArray(detail) && detail.length) {
    const first = detail[0] as { msg?: unknown; loc?: unknown[] }
    const field = Array.isArray(first?.loc) ? String(first.loc[first.loc.length - 1] ?? "") : ""
    if (typeof first?.msg === "string") return field && field !== "body" ? `${field}: ${first.msg}` : first.msg
  }
}

async function requestUrl(url: string, token: string, init?: RequestInit) {
  const headers = new Headers(init?.headers)
  headers.set("Authorization", `Bearer ${token}`)
  if (typeof init?.body === "string" && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json")
  }
  let response: Response
  try {
    response = await fetch(url, { ...init, headers, cache: "no-store" })
  } catch (failure) {
    if ((failure as Error).name === "AbortError") throw failure
    throw new ApiError("The Verifret API cannot be reached. Check your connection or try again shortly.", 0)
  }
  if (!response.ok) {
    const error: { detail?: unknown } | null = await response.json().catch(() => null)
    const fallback = response.status === 429 ? "Too many requests. Wait a moment and try again." : "The workspace request failed."
    throw new ApiError(detailMessage(error?.detail) ?? fallback, response.status)
  }
  return response
}

function request(token: string, path: string, init?: RequestInit) {
  return requestUrl(`${apiBase}/api/pilot${path}`, token, init)
}

export async function api<T>(token: string, path: string, init?: RequestInit): Promise<T> {
  const response = await request(token, path, init)
  if (response.status === 204) return undefined as T
  return response.json()
}

/** Requests relative to /api, for account and admin routes. */
export async function apiRoot<T>(token: string, path: string, init?: RequestInit): Promise<T> {
  const response = await requestUrl(`${apiBase}/api${path}`, token, init)
  if (response.status === 204 || response.status === 202 && !response.headers.get("content-type")?.includes("json")) {
    return undefined as T
  }
  return response.json()
}

export async function apiBlob(token: string, path: string): Promise<Blob> {
  const response = await request(token, path)
  return response.blob()
}

export type ProbeResult = {
  status: number
  ok: boolean
  headers: Headers
  text: string
  ms: number
}

async function send(url: string, token: string | undefined, init?: RequestInit): Promise<ProbeResult> {
  const headers = new Headers(init?.headers)
  if (token) headers.set("Authorization", `Bearer ${token}`)
  if (typeof init?.body === "string" && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json")
  }
  const started = performance.now()
  const response = await fetch(url, { ...init, headers, cache: "no-store" })
  const text = await response.text()
  return {
    status: response.status,
    ok: response.ok,
    headers: response.headers,
    text,
    ms: Math.round(performance.now() - started),
  }
}

/** Raw request relative to /api/pilot, for deliberate negative tests. */
export function probe(path: string, init?: RequestInit, token?: string) {
  return send(`${apiBase}/api/pilot${path}`, token, init)
}

/** Raw request relative to the API root, e.g. /api/health or /api/openapi.json. */
export function probeRoot(path: string, init?: RequestInit, token?: string) {
  return send(`${apiBase}${path}`, token, init)
}

/** A probe that deliberately sends a specific bearer value. */
export function probeWithBearer(path: string, bearer: string, init?: RequestInit) {
  const headers = new Headers(init?.headers)
  headers.set("Authorization", `Bearer ${bearer}`)
  return send(`${apiBase}/api/pilot${path}`, undefined, { ...init, headers })
}

export type Operation = {
  id: string
  title: string
  company: string
  created_at: string
  archived_at?: string | null
}

export type Account = {
  user_id: string
  email: string
  full_name: string
  company: string
  role: "reviewer" | "admin"
  status: "active" | "suspended"
  created_at: string | null
  workspace_id: string
  assurance: "aal1" | "aal2"
  admin_tools: boolean
}

export type AdminAccount = {
  user_id: string
  email: string
  full_name: string
  company: string
  role: "reviewer" | "admin"
  status: "active" | "suspended"
  created_at: string | null
  last_sign_in_at: string | null
  email_confirmed: boolean
  operations: number
  documents: number
  reports: number
  is_self: boolean
}

export type RedactionTerm = {
  id: string
  term: string
  created_at: string
}

export type PdfPage = {
  page: number
  text: string
  text_truncated: boolean
  width: number
  height: number
}

export type Cell = {
  cell: string
  state: "readable" | "formula" | "unavailable"
  value: string | null
  kind: string
}

export type IntakeDocument = {
  id: string
  operation_id: string
  series_id: string
  version: number
  origin: "exporter" | "importer"
  document_type: string
  status: "draft" | "final" | null
  filename: string
  format: "pdf" | "xlsx" | "jpeg" | "png"
  digest: string
  created_at: string
  archived_at?: string | null
  preview: {
    pdf?: { pages: PdfPage[] }
    xlsx?: { sheets: { name: string; cells: Cell[] }[] }
    image?: { width: number; height: number }
  }
}
