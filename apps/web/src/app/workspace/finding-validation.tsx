"use client"

import { useMemo, useState } from "react"
import { Bot, FileWarning, Loader2 } from "lucide-react"
import { toast } from "sonner"
import { api } from "./client"
import type { Acknowledgment } from "./finding-acknowledgment"
import type { Finding } from "./review-client"
import { ui } from "./ui"

type Validation = { acknowledgment: Acknowledgment; verdict: string; excluded: number }

/** The only human step of the automatic review: confirm the document is wrong, or that the AI misread it. */
export function FindingValidation({ token, path, finding, recorded, onRecorded }: {
  token: string
  path: string
  finding: Finding
  recorded?: Acknowledgment
  onRecorded: (value: Acknowledgment, excluded: number) => void
}) {
  const [busy, setBusy] = useState<"" | "document_wrong" | "model_misread">("")
  const [note, setNote] = useState("")
  const [error, setError] = useState("")
  const readable = useMemo(() => {
    const seen = new Map<string, string>()
    for (const item of finding.evidence) if (item.extracted_by === "model") seen.set(item.document_id, item.filename)
    return [...seen.entries()]
  }, [finding.evidence])
  const suspects = (finding.details.suspects ?? "").split(",").filter(Boolean)
  const [documentId, setDocumentId] = useState(suspects.find((id) => readable.some(([key]) => key === id)) ?? readable[0]?.[0] ?? "")

  if (recorded) {
    const misread = recorded.reason.includes("misread")
    return (
      <div className={`grid gap-1 rounded-[var(--radius)] p-3 text-sm ${misread ? "bg-ic-violet-wash" : "bg-ic-red-wash"}`}>
        <p className="font-semibold">{misread ? "You said the AI misread it" : "You confirmed the document is wrong"} ·{" "}
          <time dateTime={recorded.created_at}>{new Date(recorded.created_at).toLocaleString()}</time></p>
        <p className="break-words whitespace-pre-wrap text-ic-muted">{recorded.reason}</p>
      </div>
    )
  }

  async function send(verdict: "document_wrong" | "model_misread") {
    setBusy(verdict)
    setError("")
    try {
      const result = await api<Validation>(token, path, {
        method: "POST",
        body: JSON.stringify({ finding_key: finding.key, verdict, note, ...(verdict === "model_misread" && documentId ? { document_id: documentId } : {}) }),
      })
      onRecorded(result.acknowledgment, result.excluded)
      toast.success(verdict === "document_wrong" ? "Recorded: the document is wrong" : "Recorded: the AI misread it",
        { description: verdict === "model_misread" ? "Its reading is excluded. Run the automatic review again to re-check." : undefined })
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy("")
    }
  }

  return (
    <div className="grid gap-3 rounded-[var(--radius)] border border-ic-ochre/40 bg-ic-ochre-wash/60 p-3 text-sm">
      <p className="font-semibold text-ic-ochre-text">Your validation is needed: is this document actually wrong?</p>
      <input value={note} onChange={(event) => setNote(event.target.value)} maxLength={1000} aria-label="Validation note"
        placeholder="Optional note (what you saw on the document)" className={ui.input} />
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" className={ui.danger} disabled={!!busy} onClick={() => void send("document_wrong")}>
          {busy === "document_wrong" ? <Loader2 className="size-4 animate-spin" /> : <FileWarning className="size-4" />}
          Yes, the document is wrong
        </button>
        {readable.length > 0 && <>
          {readable.length > 1 && (
            <select aria-label="Document the AI misread" value={documentId} onChange={(event) => setDocumentId(event.target.value)}
              className={ui.input + " w-auto"}>
              {readable.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select>
          )}
          <button type="button" className={ui.secondary} disabled={!!busy || !documentId} onClick={() => void send("model_misread")}>
            {busy === "model_misread" ? <Loader2 className="size-4 animate-spin" /> : <Bot className="size-4" />}
            No, the AI misread {readable.length === 1 ? readable[0][1] : "it"}
          </button>
        </>}
      </div>
      {error && <p role="alert" className="text-ic-red">{error}</p>}
    </div>
  )
}
