"use client"

import { useState } from "react"
import { BadgeCheck, Tag } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Progress } from "@/components/ui/progress"
import { Table, TableBody, TableCell, TableFooter, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { AnimatedNumber, PageHeader, Screen, Stamp, StatusBadge } from "@/components/demo/parts"
import { nf, useDemo } from "@/components/demo/store"
import { demo } from "@/content/demo"
import { cn } from "@/lib/utils"

export default function MicroPage() {
  const { s, d, dispatch } = useDemo()
  const M = demo.micro
  const [third, setThird] = useState(false)
  const [ref, setRef] = useState("")
  const pct = Math.min(100, (d.tripValue / M.trip.cap) * 100)

  return (
    <Screen>
      <PageHeader crumb="Micro-importateur, décret exécutif 25-170" title={`${M.trip.place}, ${M.trip.dates}`}>
        Compte personnel de {M.person}. Le statut est personnel et non cessible.
      </PageHeader>

      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle className="font-semi text-lg font-bold">Conditions d&apos;exercice</CardTitle></CardHeader>
          <CardContent className="grid">
            {M.profile.map((p) => (
              <div key={p.label} className="flex items-start gap-3 border-t border-border py-2.5">
                <BadgeCheck className="mt-0.5 size-5 shrink-0 text-ic-blue" aria-label="Valide" />
                <div><p className="font-medium">{p.label}</p><p className="text-xs text-ic-muted">{p.detail}</p></div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="font-semi text-lg font-bold">Plafonds</CardTitle>
            <CardDescription>1 800 000 DA par voyage, deux voyages par mois.</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-5">
            <div>
              <p className="font-semi text-3xl font-bold"><AnimatedNumber value={d.tripValue} /> DA <span className="text-base font-medium text-ic-muted">sur {nf.format(M.trip.cap)} DA</span></p>
              <Progress value={pct} className="mt-3" aria-label="Valeur du voyage par rapport au plafond" />
            </div>
            <div className="flex items-center gap-3">
              {Array.from({ length: M.trip.tripsCap }).map((_, i) => <span key={i} className={cn("size-5 rotate-45 border-2 border-ic-violet", i < M.trip.tripsThisMonth && "bg-ic-violet")} />)}
              <span className="text-sm">{M.trip.tripsThisMonth} voyage sur {M.trip.tripsCap} ce mois-ci</span>
            </div>
            <div>
              <Button variant="outline" onClick={() => setThird(true)}>Essayer de créer un troisième voyage</Button>
              {third && <p className="mt-3 flex flex-wrap items-baseline gap-2 text-sm"><StatusBadge status="block">Bloqué</StatusBadge>R-M-003 : deux voyages par mois au plus.</p>}
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="font-semi text-lg font-bold">Marchandises du voyage</CardTitle>
          <CardDescription>Taux fictif : {M.fx.toString().replace(".", ",")} DA pour 1 TRY. Chaque ligne est contrôlée contre les catégories exclues, la durée de vie et la source du paiement.</CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader><TableRow><TableHead>Désignation</TableHead><TableHead className="text-right">Quantité</TableHead><TableHead className="text-right">Valeur</TableHead><TableHead>Paiement</TableHead><TableHead>Contrôle</TableHead><TableHead /></TableRow></TableHeader>
            <TableBody>
              {M.goods.map((g, i) => {
                const off = s.removed[i]
                const flag = "flag" in g ? g.flag : undefined
                return (
                  <TableRow key={g.name} className={cn(off && "opacity-50")}>
                    <TableCell className={cn("font-semibold", off && "line-through")}>{g.name}</TableCell>
                    <TableCell className="text-right">{nf.format(g.qty)}</TableCell>
                    <TableCell className="text-right">{nf.format(g.valueTry * M.fx)} DA</TableCell>
                    <TableCell>{g.pay}</TableCell>
                    <TableCell className="max-w-[300px] whitespace-normal">
                      {flag ? <><StatusBadge status="block">{off ? "Retiré" : "Bloqué"}</StatusBadge><p className="mt-1 text-xs text-ic-muted">{"rule" in g && g.rule} : {flag}</p></> : <StatusBadge status="pass">Conforme</StatusBadge>}
                    </TableCell>
                    <TableCell className="text-right">{flag && <Button size="sm" variant="outline" onClick={() => dispatch({ type: "toggleGood", index: i })}>{off ? "Remettre" : "Retirer du voyage"}</Button>}</TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="font-semi text-lg font-bold">Droits et IFU</CardTitle>
            <CardDescription>Taux tels que publiés pour le décret 25-170 et la loi de finances 2026, à confirmer.</CardDescription>
          </CardHeader>
          <CardContent>
            <Table>
              <TableBody>
                <TableRow><TableCell>Valeur en douane</TableCell><TableCell className="text-right"><AnimatedNumber value={d.tripValue} /> DA</TableCell></TableRow>
                <TableRow><TableCell>Droits de douane, 5 %</TableCell><TableCell className="text-right"><AnimatedNumber value={d.duty} /> DA</TableCell></TableRow>
                <TableRow><TableCell className="whitespace-normal">IFU, 0,5 % de (valeur + droits) majorés de 30 %</TableCell><TableCell className="text-right"><AnimatedNumber value={d.ifu} /> DA</TableCell></TableRow>
              </TableBody>
              <TableFooter><TableRow><TableCell className="font-bold">À payer à la douane</TableCell><TableCell className="text-right font-bold"><AnimatedNumber value={d.duty + d.ifu} /> DA</TableCell></TableRow></TableFooter>
            </Table>
          </CardContent>
        </Card>

        <Card className="relative">
          <CardHeader>
            <CardTitle className="font-semi text-lg font-bold">Déclaration préalable</CardTitle>
            <CardDescription>Vous déclarez vous-même sur la plateforme officielle, avant l&apos;entrée sur le territoire douanier. Import Control prépare la fiche et enregistre la référence.</CardDescription>
          </CardHeader>
          {s.worksheet === "recorded" && <Stamp src="/brand/seal-conforme.svg" alt="Conforme" className="absolute top-4 right-4 w-24" />}
          <CardContent className="grid gap-4">
            {d.openFlags.length > 0 && <p className="flex flex-wrap items-baseline gap-2 text-sm"><StatusBadge status="warn">À traiter</StatusBadge>{d.openFlags.length} ligne(s) bloquée(s) à retirer avant la déclaration.</p>}
            {s.worksheet !== "draft" && (
              <div className="flex flex-wrap items-end gap-2">
                <div className="grid gap-1.5">
                  <Label htmlFor="ref">Référence donnée par la plateforme</Label>
                  <Input id="ref" value={s.worksheet === "recorded" ? s.platformRef : ref} onChange={(e) => setRef(e.target.value)} placeholder="Ex. MI-2026-000123" disabled={s.worksheet === "recorded"} className="min-w-[240px]" />
                </div>
                <Button variant="outline" disabled={s.worksheet === "recorded" || !ref.trim()} onClick={() => { dispatch({ type: "recordRef", value: ref }); toast.success("Référence enregistrée avant l'entrée sur le territoire douanier.") }}>Enregistrer</Button>
              </div>
            )}
          </CardContent>
          <CardFooter className="flex flex-wrap gap-2">
            {s.worksheet === "draft" && <Button disabled={d.openFlags.length > 0} onClick={() => { dispatch({ type: "approveWorksheet" }); toast.success("Fiche approuvée. Déclarez-la sur la plateforme, puis saisissez la référence.") }}>Approuver la fiche de déclaration</Button>}
            {s.worksheet === "recorded" && (
              <>
                <Button variant="outline" onClick={() => toast("Étiquettes et bons de livraison générés (démonstration).")}><Tag /> Étiquettes et bons de livraison</Button>
                <Button variant="outline" onClick={() => toast("Écriture du registre générée (démonstration).")}>Écriture du registre</Button>
              </>
            )}
          </CardFooter>
        </Card>
      </div>
    </Screen>
  )
}
