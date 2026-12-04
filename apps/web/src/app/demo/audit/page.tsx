"use client"

import { useRef, useState } from "react"
import gsap from "gsap"
import { useGSAP } from "@gsap/react"
import { Package, Send, Share2 } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PageHeader, Screen, StatusBadge } from "@/components/demo/parts"
import { useDemo } from "@/components/demo/store"
import { demo } from "@/content/demo"
import { cn } from "@/lib/utils"

export default function AuditPage() {
  const { s, dispatch } = useDemo()
  const [sel, setSel] = useState(0)
  const f = demo.audit.findings[sel]
  const cmp = useRef<HTMLDivElement>(null)

  // when a finding is selected, its documents slide in side by side and the wrong value is pointed out
  useGSAP(
    () => {
      const mm = gsap.matchMedia()
      mm.add("(prefers-reduced-motion: no-preference)", () => {
        gsap.from(".cmp-doc", { y: 16, autoAlpha: 0, duration: 0.35, stagger: 0.08, ease: "power2.out" })
        gsap.fromTo(".cmp-off", { scale: 1 }, { scale: 1.08, duration: 0.18, yoyo: true, repeat: 1, delay: 0.4, transformOrigin: "left center" })
      })
    },
    { scope: cmp, dependencies: [sel], revertOnUpdate: true },
  )

  const fr = `Objet : Correction des documents, commande NSW-2026-118\n\nBonjour,\n\nAvant l'arrivée de la marchandise à Alger, merci de corriger les points suivants :\n\n${demo.audit.findings.map((x, i) => `${i + 1}. ${x.ask}`).join("\n")}\n\nMerci de nous renvoyer les documents corrigés avant le chargement définitif.\n\nCordialement,\nService import, SARL Atlas Équipement`
  const en = `Subject: Document corrections, order NSW-2026-118\n\nDear partner,\n\nBefore the goods arrive in Algiers, please correct the following:\n\n${demo.audit.findings.map((x, i) => `${i + 1}. ${x.askEn}`).join("\n")}\n\nPlease send the corrected documents before final loading.\n\nBest regards,\nImport department, SARL Atlas Équipement`

  return (
    <Screen>
      <PageHeader crumb="Étape 2, pendant le transit" title="Audit des documents avant l'arrivée">
        Facture, liste de colisage et projet de connaissement comparés champ par champ.
      </PageHeader>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(260px,.75fr)_1.25fr]">
        <Card>
          <CardHeader><CardTitle className="font-semi text-lg font-bold">Écarts trouvés</CardTitle></CardHeader>
          <CardContent className="grid gap-2">
            {demo.audit.findings.map((x, i) => (
              <button key={x.rule} onClick={() => setSel(i)} className={cn("grid gap-1.5 rounded-md border p-3 text-left transition-colors", sel === i ? "border-ic-ink bg-white shadow-[inset_3px_0_0_var(--ic-violet)]" : "border-border bg-ic-paper hover:border-ic-ink/40")}>
                <StatusBadge status={x.severity} className="justify-self-start">{x.severityLabel}</StatusBadge>
                <span className="font-semibold">{x.title}</span>
                <code className="text-xs font-semibold text-ic-violet">{x.rule}</code>
              </button>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardDescription>Règle {f.rule}</CardDescription>
            <CardTitle className="font-semi text-xl font-bold">{f.title}</CardTitle>
          </CardHeader>
          <CardContent>
            <div ref={cmp} className="grid overflow-hidden rounded-md border border-border" style={{ gridTemplateColumns: `repeat(${f.docs.length}, minmax(0,1fr))` }}>
              {f.docs.map((doc, i) => (
                <div key={doc.name} className={cn("cmp-doc p-4", i > 0 && "border-l border-border")}>
                  <p className="text-xs text-ic-muted">{doc.name}</p>
                  <p className="mt-2 text-sm">{doc.field}</p>
                  <p className={cn("font-semi mt-0.5 text-xl font-bold break-all", "off" in doc && doc.off && "cmp-off inline-block text-ic-red underline decoration-wavy decoration-[1.5px] underline-offset-[6px]")}>{doc.value}</p>
                  <p className="mt-1.5 text-xs text-ic-blue-text">{doc.where}</p>
                </div>
              ))}
            </div>
            <p className="mt-4 border-l-[3px] border-ic-violet bg-ic-violet-wash px-4 py-3 text-sm"><b>Demande au fournisseur.</b> {f.ask}</p>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="font-semi text-lg font-bold">Demande de correction au fournisseur</CardTitle>
          <CardDescription>Rédigée à partir des trois écarts. Rien ne part sans votre approbation.</CardDescription>
        </CardHeader>
        <CardContent>
          <Tabs defaultValue="fr">
            <TabsList><TabsTrigger value="fr">Français</TabsTrigger><TabsTrigger value="en">English</TabsTrigger></TabsList>
            <TabsContent value="fr"><pre className="mt-3 rounded-md border border-border bg-ic-paper p-4 font-sans text-sm leading-relaxed whitespace-pre-wrap">{fr}</pre></TabsContent>
            <TabsContent value="en"><pre className="mt-3 rounded-md border border-border bg-ic-paper p-4 font-sans text-sm leading-relaxed whitespace-pre-wrap">{en}</pre></TabsContent>
          </Tabs>
        </CardContent>
        <CardFooter className="flex flex-wrap items-center gap-3">
          <Button disabled={s.amendmentSent} onClick={() => { dispatch({ type: "sendAmendment" }); toast.success("Demande approuvée et envoyée au fournisseur (simulation).") }}><Send /> Approuver et envoyer</Button>
          <StatusBadge status={s.amendmentSent ? "done" : "wait"}>{s.amendmentSent ? "Envoyée (simulation)" : "Brouillon"}</StatusBadge>
        </CardFooter>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="font-semi flex items-center gap-2 text-lg font-bold"><Package className="size-5 text-ic-blue" /> Pack pré-audité pour le transitaire</CardTitle>
          <CardDescription>Le transitaire établit et signe la déclaration sur ALCES. Le pack lui donne des documents déjà concordants.</CardDescription>
        </CardHeader>
        <CardContent>
          <ul className="grid gap-2 sm:grid-cols-2">
            {demo.audit.pack.map((p) => <li key={p} className="rounded-md border border-border bg-white px-3 py-2 text-sm">{p}</li>)}
          </ul>
        </CardContent>
        <CardFooter className="flex flex-wrap items-center gap-3">
          <Button disabled={s.packShared || !s.amendmentSent} onClick={() => { dispatch({ type: "sharePack" }); toast.success(`Pack partagé avec ${demo.audit.transitaire} (simulation).`) }}><Share2 /> Approuver et partager avec {demo.audit.transitaire}</Button>
          {!s.amendmentSent && <span className="text-sm text-ic-muted">Envoyez d&apos;abord la demande de correction.</span>}
          {s.packShared && <StatusBadge status="done">Partagé (simulation)</StatusBadge>}
        </CardFooter>
      </Card>
    </Screen>
  )
}
