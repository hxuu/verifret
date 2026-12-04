"use client"

import { useState } from "react"
import { Check, FileText, Mail, Send } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { PageHeader, Screen, Stamp, StatusBadge } from "@/components/demo/parts"
import { useDemo } from "@/components/demo/store"
import { demo } from "@/content/demo"
import { cn } from "@/lib/utils"

const steps = ["Brouillon", "Approuvé", "Signé", "Soumis à la banque", "Domicilié"]

export default function BankPage() {
  const { s, d, dispatch } = useDemo()
  const [preview, setPreview] = useState<(typeof demo.bank.forms)[number] | null>(null)
  const B = demo.bank

  const actions = [
    { label: "Approuver le dossier", ok: d.dossierReady, why: "Complétez d'abord le dossier.", done: "Dossier approuvé. Le PDF du dossier bancaire est prêt à imprimer et signer." },
    { label: "Téléverser le scan signé", ok: true, done: "Scan signé rattaché aux formulaires." },
    { label: "Enregistrer le dépôt à la banque", ok: true, done: "Dépôt enregistré. La banque décide." },
    { label: `Enregistrer la décision : domicilié le ${B.domiciliation.date}`, ok: true, done: `Domiciliation n° ${B.domiciliation.ref} enregistrée. Verrou de chronologie relancé.` },
  ]
  const next = actions[s.dossier]
  const recommendation = !d.dossierReady
    ? "Ne pas déposer encore : complétez les points « À compléter »."
    : s.dossier < 1 ? "Le dossier peut être déposé après votre approbation et votre signature."
    : s.dossier < 4 ? "Dossier déposable. La décision appartient à la banque."
    : d.chrono.status === "pass" ? "Domicilié. Le fournisseur peut embarquer." : "Domicilié, mais le projet de connaissement est daté trop tôt."
  const go = d.chrono.status === "pass"

  return (
    <Screen>
      <PageHeader crumb="Étape 1, avant l'embarquement" title="Dossier bancaire et domiciliation">
        Articles ménagers inox, 50 000 EUR, Ningbo Steelware Co., Ltd (Chine), FOB Ningbo. Revente en l&apos;état.
      </PageHeader>

      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="font-semi text-lg font-bold">Pièces exigées par la banque</CardTitle>
            <CardDescription>{B.profile}</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-0">
            {B.documents.map((doc, i) => (
              <div key={doc.name} className={cn("grid grid-cols-[96px_1fr] items-start gap-3 border-t border-border py-2.5", !s.docsPresent[i] && "bg-gradient-to-r from-ic-ochre-wash to-transparent")}>
                <StatusBadge status={s.docsPresent[i] ? "pass" : "warn"}>{s.docsPresent[i] ? "Reçue" : "Manquante"}</StatusBadge>
                <div><p className="font-medium">{doc.name}</p><p className="text-xs text-ic-muted">{s.docsPresent[i] ? doc.source : "Aucun fichier"}</p></div>
              </div>
            ))}
            <p className="mt-5 mb-2 font-semibold">Proforma contrôlé, jamais réécrit</p>
            {B.proformaChecks.map((c) => (
              <div key={c.rule} className="grid grid-cols-[80px_1fr_auto] items-center gap-3 border-t border-border py-2 text-sm">
                <code className="text-xs font-semibold text-ic-violet">{c.rule}</code><span>{c.label}</span><Check className="size-4 text-ic-blue" aria-label="Conforme" />
              </div>
            ))}
          </CardContent>
          {d.missing.length > 0 && (
            <CardFooter className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={() => toast("Demande de pièce rédigée, en attente de votre approbation.")}><Mail /> Préparer la demande de pièce</Button>
              <Button onClick={() => { dispatch({ type: "receiveMissing" }); toast.success("Relevé reçu et lu. Le ratio des encours est recalculé.") }}>Simuler la réception du relevé</Button>
            </CardFooter>
          )}
        </Card>

        <Card className="relative">
          <CardHeader className="flex items-start justify-between gap-4">
            <div>
              <CardTitle className="font-semi text-lg font-bold">Rapport de recevabilité bancaire</CardTitle>
              <CardDescription>Recalculé à chaque nouvelle pièce. La décision reste celle de la banque.</CardDescription>
            </div>
            <Stamp key={d.dossierReady ? "ok" : "ko"} src={d.dossierReady ? "/brand/seal-conforme.svg" : "/brand/seal-averifier.svg"} alt={d.dossierReady ? "Conforme" : "À vérifier"} className="-my-2 w-20 shrink-0" />
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader><TableRow><TableHead>Condition</TableHead><TableHead className="text-right">Résultat</TableHead></TableRow></TableHeader>
              <TableBody>
                {d.report.map((r) => (
                  <TableRow key={r.condition}>
                    <TableCell className="whitespace-normal">
                      <p className="font-semibold">{r.condition}</p>
                      <p className="text-xs text-ic-muted">{r.evidence}</p>
                      <code className="text-xs font-semibold text-ic-violet">{r.rule}</code>
                    </TableCell>
                    <TableCell className="text-right align-top"><StatusBadge status={r.status}>{r.label}</StatusBadge></TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <p className="mt-4 rounded-md bg-ic-ink px-4 py-3 text-sm text-white"><b>Recommandation.</b> {recommendation}</p>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="font-semi text-lg font-bold">Formulaires préparés</CardTitle>
          <CardDescription>Chaque valeur vient d&apos;un document source. Tant que le modèle officiel de la banque n&apos;est pas chargé, le formulaire porte la mention « Brouillon ».</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 md:grid-cols-3">
          {B.forms.map((f) => (
            <button key={f.name} onClick={() => setPreview(f)} className="group relative overflow-hidden rounded-md border border-ic-ink/20 bg-ic-paper p-4 text-left transition-colors hover:border-ic-violet">
              <span className="font-wide absolute top-3 -right-7 rotate-[18deg] border border-ic-ochre px-7 text-[11px] font-bold text-ic-ochre-text">Brouillon</span>
              <FileText className="size-5 text-ic-violet" />
              <p className="mt-6 font-semibold">{f.name}</p>
              <p className="text-xs text-ic-muted">{f.fields.length} champs remplis depuis les sources</p>
            </button>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle className="font-semi text-lg font-bold">Parcours du dossier</CardTitle></CardHeader>
        <CardContent>
          <ol className="grid gap-2 sm:grid-cols-5">
            {steps.map((st, i) => {
              const done = i < s.dossier || s.dossier === steps.length - 1
              return (
              <li key={st} className="relative pt-7 text-sm">
                <span className={cn("absolute top-[11px] right-0 left-0 hidden h-0.5 sm:block", done ? "bg-ic-violet" : "bg-ic-ink/15")} />
                <span className={cn("absolute top-1 left-0 size-4 rotate-45 border-2 bg-white transition-colors duration-500", done ? "border-ic-violet bg-ic-violet" : i === s.dossier ? "border-ic-ink" : "border-ic-ink/25")} />
                <span className={cn(i <= s.dossier ? "font-semibold text-ic-ink" : "text-ic-muted")}>{st}</span>
              </li>
              )
            })}
          </ol>
        </CardContent>
        {s.dossier < 4 && (
          <CardFooter className="flex flex-wrap items-center gap-3">
            <Button disabled={!next.ok} onClick={() => { dispatch({ type: "advanceDossier" }); toast.success(next.done) }}>{next.label}</Button>
            {!next.ok && <span className="text-sm text-ic-muted">{next.why}</span>}
          </CardFooter>
        )}
      </Card>

      {d.domiciled && (
        <Card className="relative overflow-visible">
          <CardHeader>
            <CardTitle className="font-semi text-lg font-bold">Verrou de chronologie</CardTitle>
            <CardDescription>Règle R-S1-001 : aucune mise à bord ne peut être datée avant la domiciliation (Note 01/DGC/2026).</CardDescription>
          </CardHeader>
          <CardContent className="grid items-center gap-6 md:grid-cols-[1.3fr_.7fr]">
            <div>
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-md border border-border p-3"><p className="text-xs text-ic-muted">Domiciliation</p><p className="font-semi text-2xl font-bold">{B.domiciliation.date}</p><p className="text-xs text-ic-muted">N° {B.domiciliation.ref}</p></div>
                <div className={cn("rounded-md border p-3 transition-colors", d.chrono.status === "block" ? "border-ic-red bg-ic-red-wash" : "border-border")}><p className="text-xs text-ic-muted">{B.transport.doc}</p><p className="font-semi text-2xl font-bold">{s.blDate}</p><p className="text-xs text-ic-muted">{B.transport.field}</p></div>
              </div>
              <p className="mt-4 flex flex-wrap items-baseline gap-2 text-sm"><StatusBadge status={d.chrono.status}>{d.chrono.label}</StatusBadge>{d.chrono.text}</p>
              {d.chrono.status === "block" && (
                <Button variant="outline" className="mt-3" onClick={() => { dispatch({ type: "receiveCorrectedBL" }); toast.success("Connaissement corrigé reçu. Verrou de chronologie : conforme.") }}>Simuler la réception du connaissement corrigé</Button>
              )}
            </div>
            <div className="grid place-items-center">
              <Stamp key={d.chrono.status} src={go ? "/brand/seal-conforme.svg" : "/brand/seal-bloque.svg"} alt={d.chrono.label} className="w-44" />
            </div>
          </CardContent>
          <CardFooter className="block">
            <div className="rounded-md border border-ic-ink/20 bg-ic-paper p-4">
              <div className="flex items-center justify-between gap-3 text-sm text-ic-muted">
                <span>À : {B.supplierEmail}</span>
                <StatusBadge status={s.directiveSent ? "done" : "wait"}>{s.directiveSent ? "Envoyée (simulation)" : "Brouillon"}</StatusBadge>
              </div>
              <p className="mt-2 font-semibold">{go ? "Objet : Feu vert pour l'embarquement, commande NSW-2026-118" : "Objet : NE PAS EMBARQUER, commande NSW-2026-118"}</p>
              <p className="mt-1.5 text-sm">{go ? "Bonjour, la domiciliation bancaire est faite. Vous pouvez embarquer la marchandise. Merci de dater le connaissement au jour réel de mise à bord." : `Bonjour, merci de ne pas embarquer. Le projet de connaissement est daté du ${s.blDate}, avant notre domiciliation du ${B.domiciliation.date}. Merci de nous envoyer un projet daté après cette date.`}</p>
              <Button className="mt-3" disabled={s.directiveSent} onClick={() => { dispatch({ type: "sendDirective" }); toast.success("Consigne approuvée et envoyée au fournisseur (simulation).") }}><Send /> Approuver et envoyer la consigne</Button>
            </div>
          </CardFooter>
        </Card>
      )}

      <Dialog open={!!preview} onOpenChange={(o) => !o && setPreview(null)}>
        <DialogContent className="sm:max-w-lg">
          {preview && (
            <>
              <DialogHeader>
                <DialogTitle className="font-semi text-xl">{preview.name}</DialogTitle>
                <DialogDescription>Brouillon : pas le formulaire officiel de la banque. Chaque valeur renvoie à son document source.</DialogDescription>
              </DialogHeader>
              <div className="relative overflow-hidden rounded-md border border-ic-ink/20 bg-white p-5">
                <span className="font-wide pointer-events-none absolute inset-x-[-10%] top-[42%] -rotate-[20deg] text-center text-xl font-extrabold text-ic-ochre/20">BROUILLON</span>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/brand/logo-horizontal.svg" alt="" className="mb-4 h-6 w-auto" />
                <dl className="grid">
                  {preview.fields.map(([k, v]) => (
                    <div key={k} className="grid grid-cols-[9em_1fr] gap-3 border-b border-border py-2 text-sm"><dt className="text-ic-muted">{k}</dt><dd className="font-semibold">{v}</dd></div>
                  ))}
                </dl>
              </div>
            </>
          )}
        </DialogContent>
      </Dialog>
    </Screen>
  )
}
