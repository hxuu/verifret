import { createClient, type SupabaseClient } from "@supabase/supabase-js"

const apiBase = process.env.NEXT_PUBLIC_VERIFRET_API_URL ?? "http://localhost:8000"
const authUrl = process.env.NEXT_PUBLIC_SUPABASE_URL
const authKey = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
export const authConfigured = Boolean(authUrl && authKey)
let client: SupabaseClient | undefined

export function browserAuth() {
  if (!authUrl || !authKey) return undefined
  return client ??= createClient(authUrl, authKey, { auth: { detectSessionInUrl: false } })
}

async function request(token: string, path: string, init?: RequestInit) {
  const headers = new Headers(init?.headers)
  headers.set("Authorization", `Bearer ${token}`)
  if (typeof init?.body === "string" && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json")
  }
  const response = await fetch(`${apiBase}/api/pilot${path}`, { ...init, headers, cache: "no-store" })
  if (!response.ok) {
    const error: { detail?: unknown } | null = await response.json().catch(() => null)
    throw new Error(typeof error?.detail === "string" ? error.detail : "The workspace request failed.")
  }
  return response
}

export async function api<T>(token: string, path: string, init?: RequestInit): Promise<T> {
  const response = await request(token, path, init)
  return response.json()
}

export async function apiBlob(token: string, path: string): Promise<Blob> {
  const response = await request(token, path)
  return response.blob()
}

export type Operation = {
  id: string
  title: string
  company: string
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
  preview: {
    pdf?: { pages: PdfPage[] }
    xlsx?: { sheets: { name: string; cells: Cell[] }[] }
    image?: { width: number; height: number }
  }
}
