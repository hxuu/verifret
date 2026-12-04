"use client"

import { Download } from "lucide-react"
import { toast } from "sonner"
import { Pie, PieChart, Cell } from "recharts"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import { Slider } from "@/components/ui/slider"
import { Table, TableBody, TableCell, TableFooter, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { AnimatedNumber, PageHeader, Screen, StatusBadge } from "@/components/demo/parts"
import { nf, nf2, useDemo } from "@/components/demo/store"
import { demo } from "@/content/demo"

const colors = ["#0B1E55", "#5A3E9B", "#1F7A8C", "#B8A8EC", "#7FCAD6", "#9A6B12", "#B3261E"]

export default function CostPage() {
  const { s, d, dispatch } = useDemo()
  const C = demo.cost
  const parts = [{ name: "Valeur FOB", value: d.fob }, ...C.receipts.map((r) => ({ name: r.label, value: r.amount })), ...(s.includeDemurrage ? [{ name: "Surestaries simulées", value: d.demurrage }] : [])]
  const config = Object.fromEntries(parts.map((p, i) => [p.name, { label: p.name, color: colors[i % colors.length] }])) satisfies ChartConfig
  const reconciles = Math.abs(d.lines.reduce((t, l) => t + l.share, 0) - d.extra) < 0.01

  const exportCsv = (target: "odoo" | "dlg" | "sage") => {
    const rows = {
      odoo: [["Product/Internal Reference", "Product", "Quantity", "Unit Cost (DZD)"], ...d.lines.map((l) => [l.sku, l.name, l.qty, l.landed.toFixed(2)])],
      dlg: [["Code article", "Désignation", "Qté entrée", "Prix de revient unitaire", "PUMP après entrée"], ...d.lines.map((l) => [l.sku, l.name, l.qty, l.landed.toFixed(2), l.pump.toFixed(2)])],
      sage: [["Référence", "Désignation", "Quantité", "Coût unitaire"], ...d.lines.map((l) => [l.sku, l.name, l.qty, l.landed.toFixed(2)])],
    }[target]
    const csv = "﻿" + rows.map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(";")).join("\n")
    const a = document.createElement("a")
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }))
    a.download = `import-control-IMP-2026-0142-${target}-DEMO.csv`
    a.click()
    toast.success("Fichier de démonstration téléchargé.")
  }

  return (
    <Screen>
      <PageHeader crumb="Étape 3, après l'arrivée" title="Coût de revient et PUMP par article">
        Frais remis par le transitaire, répartis au prorata de la valeur. Taux fictif : {nf2.format(C.fx)} DA pour 1 EUR.
      </PageHeader>

      <div className="grid items-start gap-5 lg:grid-cols-[1.1fr_.9fr]">
        <Card>
          <CardHeader>
            <CardTitle className="font-semi text-lg font-bold">Coût total rendu entrepôt</CardTitle>
            <CardDescription>Ce que l&apos;importation coûte vraiment, frais compris.</CardDescription>
          </CardHeader>
          <CardContent className="grid items-center gap-4 sm:grid-cols-[1fr_200px]">
            <Table>
              <TableBody>
                {parts.map((p, i) => (
                  <TableRow key={p.name}>
                    <TableCell className="flex items-center gap-2"><span className="size-2.5 rounded-sm" style={{ background: colors[i % colors.length] }} />{p.name}</TableCell>
                    <TableCell className="text-right"><AnimatedNumber value={p.value} /> DA</TableCell>
                  </TableRow>
                ))}
              </TableBody>
              <TableFooter>
                <TableRow><TableCell className="font-bold">Total</TableCell><TableCell className="text-right font-bold"><AnimatedNumber value={d.fob + d.extra} /> DA</TableCell></TableRow>
              </TableFooter>
            </Table>
            <ChartContainer config={config} className="mx-auto aspect-square h-[200px]">
              <PieChart>
                <ChartTooltip content={<ChartTooltipContent hideLabel />} />
                <Pie data={parts} dataKey="value" nameKey="name" innerRadius={54} strokeWidth={2}>
                  {parts.map((p, i) => <Cell key={p.name} fill={colors[i % colors.length]} />)}
                </Pie>
              </PieChart>
            </ChartContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="font-semi text-lg font-bold">Simulation des surestaries</CardTitle>
            <CardDescription>Conteneur 40 pieds, tarif public import Algérie de Maersk, converti à {C.usd} DA pour 1 USD.</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-5">
            <ToggleGroup value={[s.ctype]} onValueChange={(v) => v[0] && dispatch({ type: "setContainer", value: v[0] as "dry" | "reefer" })} variant="outline">
              <ToggleGroupItem value="dry">Dry</ToggleGroupItem>
              <ToggleGroupItem value="reefer">Reefer</ToggleGroupItem>
            </ToggleGroup>
            <div className="grid gap-3">
              <Label>{s.extraDays} jours après la fin de la franchise</Label>
              <Slider value={[s.extraDays]} min={0} max={30} onValueChange={(v) => dispatch({ type: "setDays", value: Array.isArray(v) ? v[0] : v })} />
            </div>
            <p className="font-semi text-4xl font-bold text-ic-red"><AnimatedNumber value={d.demurrage} /> <span className="text-lg text-ic-ink">DA</span></p>
            <p className="-mt-3 text-sm text-ic-muted">{nf.format(d.demurrageUsd)} USD payés en devises à l&apos;armateur.</p>
            <div className="flex items-center gap-2">
              <Checkbox id="inc" checked={s.includeDemurrage} onCheckedChange={(c) => dispatch({ type: "toggleDemurrage", value: !!c })} />
              <Label htmlFor="inc">Inclure dans le coût de revient</Label>
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="font-semi text-lg font-bold">Par article</CardTitle>
          <CardDescription>PUMP après entrée = (stock × PUMP actuel + quantité reçue × coût de revient) ÷ stock total.</CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Article</TableHead><TableHead className="text-right">Quantité</TableHead><TableHead className="text-right">Valeur FOB</TableHead>
                <TableHead className="text-right">Frais répartis</TableHead><TableHead className="text-right">Coût de revient unitaire</TableHead>
                <TableHead className="text-right">PUMP actuel</TableHead><TableHead className="text-right">PUMP après entrée</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {d.lines.map((l) => (
                <TableRow key={l.sku}>
                  <TableCell><p className="font-semibold">{l.sku}</p><p className="text-xs text-ic-muted">{l.name}</p></TableCell>
                  <TableCell className="text-right">{nf.format(l.qty)}</TableCell>
                  <TableCell className="text-right">{nf.format(l.v)}</TableCell>
                  <TableCell className="text-right"><AnimatedNumber value={l.share} /></TableCell>
                  <TableCell className="text-right font-bold"><AnimatedNumber value={l.landed} format={(n) => nf2.format(n)} /></TableCell>
                  <TableCell className="text-right">{nf.format(l.pumpBefore)}</TableCell>
                  <TableCell className="text-right font-bold"><AnimatedNumber value={l.pump} format={(n) => nf2.format(n)} /></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <p className="mt-4 flex items-center gap-2 text-sm"><StatusBadge status={reconciles ? "pass" : "block"}>{reconciles ? "Rapproché" : "Écart"}</StatusBadge> La somme des frais répartis est égale au total des frais, au centime près.</p>
        </CardContent>
        <CardFooter className="flex flex-wrap gap-2">
          <Button disabled={s.costApproved} onClick={() => { dispatch({ type: "approveCost" }); toast.success("Calcul approuvé. Les exports sont disponibles.") }}>{s.costApproved ? "Calcul approuvé" : "Approuver le calcul"}</Button>
          {(["odoo", "dlg", "sage"] as const).map((t) => (
            <Button key={t} variant="outline" disabled={!s.costApproved} onClick={() => exportCsv(t)}><Download /> {t === "odoo" ? "Odoo" : t === "dlg" ? "DLG PC Stock" : "Sage"}</Button>
          ))}
        </CardFooter>
      </Card>
    </Screen>
  )
}
