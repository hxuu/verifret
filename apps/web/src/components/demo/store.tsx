"use client"

import { createContext, useContext, useMemo, useReducer } from "react"
import { demo, type Status } from "@/content/demo"

/* ---------------- state ---------------- */

type State = {
  docsPresent: boolean[]
  dossier: number // 0 brouillon, 1 approuvé, 2 signé, 3 soumis, 4 domicilié
  blDate: string
  directiveSent: boolean
  amendmentSent: boolean
  packShared: boolean
  ctype: "dry" | "reefer"
  extraDays: number
  includeDemurrage: boolean
  costApproved: boolean
  removed: boolean[]
  worksheet: "draft" | "approved" | "recorded"
  platformRef: string
}

type Action =
  | { type: "receiveMissing" }
  | { type: "advanceDossier" }
  | { type: "receiveCorrectedBL" }
  | { type: "sendDirective" }
  | { type: "sendAmendment" }
  | { type: "sharePack" }
  | { type: "setContainer"; value: "dry" | "reefer" }
  | { type: "setDays"; value: number }
  | { type: "toggleDemurrage"; value: boolean }
  | { type: "approveCost" }
  | { type: "toggleGood"; index: number }
  | { type: "approveWorksheet" }
  | { type: "recordRef"; value: string }
  | { type: "reset" }

const initial: State = {
  docsPresent: demo.bank.documents.map((d) => d.present),
  dossier: 0,
  blDate: demo.bank.transport.date,
  directiveSent: false,
  amendmentSent: false,
  packShared: false,
  ctype: "reefer",
  extraDays: 7,
  includeDemurrage: true,
  costApproved: false,
  removed: demo.micro.goods.map(() => false),
  worksheet: "draft",
  platformRef: "",
}

function reducer(s: State, a: Action): State {
  switch (a.type) {
    case "receiveMissing": return { ...s, docsPresent: s.docsPresent.map(() => true) }
    case "advanceDossier": return { ...s, dossier: Math.min(4, s.dossier + 1) }
    case "receiveCorrectedBL": return { ...s, blDate: demo.bank.transport.correctedDate, directiveSent: false }
    case "sendDirective": return { ...s, directiveSent: true }
    case "sendAmendment": return { ...s, amendmentSent: true }
    case "sharePack": return { ...s, packShared: true }
    case "setContainer": return { ...s, ctype: a.value }
    case "setDays": return { ...s, extraDays: a.value }
    case "toggleDemurrage": return { ...s, includeDemurrage: a.value }
    case "approveCost": return { ...s, costApproved: true }
    case "toggleGood": return { ...s, removed: s.removed.map((r, i) => (i === a.index ? !r : r)) }
    case "approveWorksheet": return { ...s, worksheet: "approved" }
    case "recordRef": return { ...s, worksheet: "recorded", platformRef: a.value }
    case "reset": return initial
  }
}

/* ---------------- derived values (same formulas as the API rules) ---------------- */

const toDate = (s: string) => { const [d, m, y] = s.split("/").map(Number); return new Date(y, m - 1, d) }

export type ReportRow = { condition: string; status: Status; label: string; evidence: string; rule: string }

function derive(s: State) {
  const D = demo
  const missing = D.bank.documents.filter((_, i) => !s.docsPresent[i])
  const encoursKnown = missing.length === 0
  const encoursTotal = D.bank.encours.reduce((t, e) => t + e.amount, 0)
  const ratio = encoursTotal / D.company.netEquity
  const domiciled = s.dossier >= 4
  const chrono: { status: Status; label: string; text: string } = !domiciled
    ? { status: "wait", label: "En attente", text: "La domiciliation n'est pas encore obtenue. Le fournisseur ne doit pas embarquer." }
    : toDate(s.blDate) <= toDate(D.bank.domiciliation.date)
      ? { status: "block", label: "Bloqué", text: `Mise à bord le ${s.blDate}, domiciliation le ${D.bank.domiciliation.date}. La mise à bord doit être postérieure.` }
      : { status: "pass", label: "Conforme", text: `Mise à bord le ${s.blDate}, après la domiciliation du ${D.bank.domiciliation.date}.` }
  const fmt = (n: number) => new Intl.NumberFormat("fr-FR").format(Math.round(n))
  const report: ReportRow[] = [
    missing.length
      ? { condition: "Dossier complet selon le profil de la banque", status: "warn", label: "À compléter", evidence: `Pièce manquante : ${missing.map((m) => m.name).join(", ")}`, rule: "R-S1-002" }
      : { condition: "Dossier complet selon le profil de la banque", status: "pass", label: "Conforme", evidence: `${D.bank.documents.length} pièces sur ${D.bank.documents.length}`, rule: "R-S1-002" },
    { condition: "Proforma contrôlé", status: "pass", label: "Conforme", evidence: "4 contrôles sur 4, aucun écart", rule: "R-S1-030 à 033" },
    { condition: "Actif net au moins égal au capital social", status: D.company.netEquity >= D.company.capital ? "pass" : "block", label: D.company.netEquity >= D.company.capital ? "Conforme" : "Bloquant", evidence: `${fmt(D.company.netEquity)} DA d'actif net pour ${fmt(D.company.capital)} DA de capital`, rule: "R-S1-010" },
    encoursKnown
      ? { condition: "Encours toutes banques au plus égaux à l'actif net", status: ratio <= 1 ? "pass" : "block", label: ratio <= 1 ? "Conforme" : "Bloquant", evidence: `${fmt(encoursTotal)} DA, soit ${(ratio * 100).toFixed(1).replace(".", ",")} % de l'actif net`, rule: "R-S1-011" }
      : { condition: "Encours toutes banques au plus égaux à l'actif net", status: "warn", label: "À compléter", evidence: "Impossible de conclure sans le relevé de la Banque fictive B", rule: "R-S1-011" },
    { condition: "Chronologie : domiciliation avant toute mise à bord", status: chrono.status, label: chrono.label, evidence: chrono.text, rule: "R-S1-001" },
  ]
  const dossierReady = report.slice(0, 4).every((r) => r.status === "pass")

  // stage 3
  const fob = D.cost.lines.reduce((t, l) => t + l.qty * l.unitEur * D.cost.fx, 0)
  let left = s.extraDays, demurrageUsd = 0
  for (const t of D.cost.tiers[s.ctype]) { const n = Math.max(0, Math.min(left, t.to - t.from + 1)); demurrageUsd += n * t.usd; left -= n; if (left <= 0) break }
  const demurrage = demurrageUsd * D.cost.usd
  const extra = D.cost.receipts.reduce((t, r) => t + r.amount, 0) + (s.includeDemurrage ? demurrage : 0)
  const lines = D.cost.lines.map((l) => {
    const v = l.qty * l.unitEur * D.cost.fx, share = (v / fob) * extra, landed = (v + share) / l.qty
    const pump = (l.stockQty * l.pumpBefore + l.qty * landed) / (l.stockQty + l.qty)
    return { ...l, v, share, landed, pump }
  })

  // micro
  const kept = D.micro.goods.filter((_, i) => !s.removed[i])
  const tripValue = kept.reduce((t, g) => t + g.valueTry * D.micro.fx, 0)
  const openFlags = kept.filter((g) => "flag" in g && g.flag)
  const duty = tripValue * D.micro.rates.duty
  const ifu = (tripValue + duty) * (1 + D.micro.rates.margin) * D.micro.rates.ifu

  return { missing, encoursTotal, ratio, domiciled, chrono, report, dossierReady, fob, demurrage, demurrageUsd, extra, lines, tripValue, openFlags, duty, ifu }
}

/* ---------------- context ---------------- */

const Ctx = createContext<{ s: State; d: ReturnType<typeof derive>; dispatch: React.Dispatch<Action> } | null>(null)

export function DemoProvider({ children }: { children: React.ReactNode }) {
  const [s, dispatch] = useReducer(reducer, initial)
  const d = useMemo(() => derive(s), [s])
  return <Ctx.Provider value={{ s, d, dispatch }}>{children}</Ctx.Provider>
}

export function useDemo() {
  const v = useContext(Ctx)
  if (!v) throw new Error("useDemo must be used inside DemoProvider")
  return v
}

export const nf = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 })
export const nf2 = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })
