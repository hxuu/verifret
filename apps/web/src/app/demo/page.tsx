"use client"

import Link from "next/link"
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { AnimatedNumber, PageHeader, Screen, StatusBadge } from "@/components/demo/parts"
import { demo } from "@/content/demo"

const chartConfig = { count: { label: "Écarts", color: "var(--ic-violet)" } } satisfies ChartConfig

export default function Dashboard() {
  return (
    <Screen>
      <PageHeader crumb="Tableau de bord" title="Bonjour. Voici vos importations en cours.">
        Cliquez sur l&apos;opération IMP-2026-0142 pour la suivre de la banque jusqu&apos;à l&apos;ERP.
      </PageHeader>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {demo.kpis.map((k) => (
          <Card key={k.label} size="sm">
            <CardHeader>
              <CardDescription>{k.label}</CardDescription>
              <p className="font-semi text-3xl font-bold"><AnimatedNumber value={k.value} /></p>
            </CardHeader>
          </Card>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-[1.6fr_1fr]">
        <Card>
          <CardHeader>
            <CardTitle className="font-semi text-lg font-bold">Opérations</CardTitle>
            <CardDescription>Une opération suit une importation du proforma jusqu&apos;à l&apos;entrée en stock.</CardDescription>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow><TableHead>Référence</TableHead><TableHead>Marchandise</TableHead><TableHead>Étape</TableHead><TableHead>État</TableHead></TableRow>
              </TableHeader>
              <TableBody>
                {demo.operations.map((o) => (
                  <TableRow key={o.id} className={o.main ? "cursor-pointer hover:bg-ic-violet-wash" : ""}>
                    <TableCell className="font-semibold">{o.main ? <Link href="/demo/bank" className="underline underline-offset-4">{o.id}</Link> : o.id}</TableCell>
                    <TableCell><p>{o.title}</p><p className="text-xs text-ic-muted">{o.supplier}, {o.amount}</p></TableCell>
                    <TableCell className="text-ic-muted">{o.stage}</TableCell>
                    <TableCell><StatusBadge status={o.status}>{o.statusLabel}</StatusBadge></TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="font-semi text-lg font-bold">Écarts trouvés par type</CardTitle>
            <CardDescription>Les 30 derniers jours, toutes opérations.</CardDescription>
          </CardHeader>
          <CardContent>
            <ChartContainer config={chartConfig} className="h-[260px] w-full">
              <BarChart data={demo.findingsByRule} layout="vertical" margin={{ left: 8, right: 16 }}>
                <CartesianGrid horizontal={false} />
                <YAxis dataKey="rule" type="category" width={120} tickLine={false} axisLine={false} />
                <XAxis type="number" hide />
                <ChartTooltip content={<ChartTooltipContent hideLabel />} />
                <Bar dataKey="count" fill="var(--color-count)" radius={3} />
              </BarChart>
            </ChartContainer>
          </CardContent>
        </Card>
      </div>
    </Screen>
  )
}
