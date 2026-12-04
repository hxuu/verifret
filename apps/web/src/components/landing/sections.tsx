import Link from "next/link"
import { Check, X } from "lucide-react"
import { Marquee } from "@/components/ui/marquee"
import { NumberTicker } from "@/components/ui/number-ticker"
import { Badge } from "@/components/ui/badge"
import { buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { cn } from "@/lib/utils"
import { site } from "@/content/site"

const nf = new Intl.NumberFormat("fr-FR")

export function Header() {
  return (
    <header className="sticky top-0 z-30 border-b border-border bg-ic-paper/90 backdrop-blur">
      <div className="mx-auto flex h-[72px] max-w-[1240px] items-center justify-between gap-6 px-5 md:px-10">
        <Link href="/" aria-label="Import Control, accueil">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/brand/logo-horizontal.svg" alt="Import Control" className="h-9 w-auto" />
        </Link>
        <nav aria-label="Principale" className="flex items-center gap-7">
          {site.nav.map((n) => (
            <a key={n.href} href={n.href} className="hidden text-[0.9375rem] font-medium text-ic-muted hover:text-ic-ink hover:underline hover:underline-offset-4 lg:inline">
              {n.label}
            </a>
          ))}
          <Link href="/workspace" className={cn(buttonVariants({ variant: "outline" }), "h-10 px-4 font-semibold")}>Espace de vérification</Link>
          <Link href="/demo" className={cn(buttonVariants(), "h-10 px-4 font-semibold")}>Ouvrir la démo</Link>
        </nav>
      </div>
    </header>
  )
}

export function RulesMarquee() {
  return (
    <div className="border-y border-border bg-white py-3" aria-label="Règles vérifiées">
      <Marquee pauseOnHover className="[--duration:48s] [--gap:0.75rem]">
        {site.rules.map((r) => (
          <span key={r} className="flex items-center gap-2 rounded-full border border-border bg-ic-paper px-4 py-1.5 text-sm whitespace-nowrap text-ic-ink">
            <Check className="size-3.5 text-ic-blue" aria-hidden />
            {r}
          </span>
        ))}
      </Marquee>
    </div>
  )
}

export function Section({ id, title, intro, children, dark, className }: { id?: string; title: string; intro?: string; children?: React.ReactNode; dark?: boolean; className?: string }) {
  return (
    <section id={id} className={cn("border-t border-border py-[clamp(64px,8vw,112px)]", dark && "border-0 bg-ic-ink text-white", className)}>
      <div className="mx-auto max-w-[1240px] px-5 md:px-10">
        <h2 className="font-semi max-w-[20ch] text-[clamp(2.1rem,1.4rem+3vw,3.4rem)] leading-[1.06] font-bold tracking-[-0.01em]">{title}</h2>
        {intro && <p className={cn("mt-5 max-w-[34em] text-lg leading-relaxed md:text-xl", dark ? "text-white/80" : "text-ic-muted")}>{intro}</p>}
        {children}
      </div>
    </section>
  )
}

export function Cost() {
  const c = site.cost
  return (
    <Section title={c.title} intro={c.intro}>
      <div className="mt-12 grid gap-6 md:grid-cols-2">
        {c.items.map((it) => (
          <div key={it.label} className="border-t-4 border-ic-red bg-white p-7">
            <p className="font-semi text-[clamp(2.6rem,2rem+2.4vw,4rem)] leading-none font-bold text-ic-red">
              <NumberTicker value={it.value} className="text-ic-red" /> <span className="text-[0.45em] text-ic-ink">DA</span>
            </p>
            <p className="mt-4 text-lg font-semibold">{it.label}</p>
            <p className="mt-1 text-ic-muted">{it.note}</p>
          </div>
        ))}
      </div>
      <p className="mt-5 max-w-[48em] text-sm text-ic-muted">{c.source}</p>
    </Section>
  )
}

export function Problem() {
  const p = site.problem
  return (
    <Section title={p.title}>
      <div className="mt-12" role="table" aria-label={p.title}>
        <div role="row" className="hidden grid-cols-[1.15fr_1.15fr_.9fr] gap-8 border-b-2 border-ic-ink pb-3 text-sm text-ic-muted md:grid">
          {p.columns.map((c) => <span role="columnheader" key={c}>{c}</span>)}
        </div>
        {p.rows.map((r) => (
          <div role="row" key={r.what} className="grid gap-2.5 border-b border-border py-6 md:grid-cols-[1.15fr_1.15fr_.9fr] md:gap-8">
            <p role="cell" className="text-xl leading-snug font-semibold">{r.what}</p>
            <p role="cell" className="text-ic-muted">{r.cost}</p>
            <p role="cell" className="flex items-baseline gap-2.5 font-semibold text-ic-blue-text"><span className="size-2.5 shrink-0 rotate-45 bg-ic-blue" />{r.rule}</p>
          </div>
        ))}
      </div>
    </Section>
  )
}

export function Steps() {
  const s = site.steps
  const tone = { you: "bg-ic-violet-wash text-ic-violet", us: "bg-ic-ink text-white", them: "bg-ic-tint text-ic-blue-text" } as const
  return (
    <Section title={s.title}>
      <ol className="mt-12 grid border-t-2 border-ic-ink sm:grid-cols-2 lg:grid-cols-4">
        {s.items.map((it, i) => (
          <li key={it.title} className={cn("border-b border-border py-7 pr-6 lg:border-b-0", i > 0 && "lg:border-l lg:pl-6", i % 2 === 1 && "sm:border-l sm:pl-6 lg:pl-6")}>
            <span className="font-wide block text-4xl leading-none font-extrabold">{i + 1}</span>
            <span className={cn("mt-5 inline-block rounded-sm px-2 py-0.5 text-[0.8125rem] font-semibold", tone[it.kind])}>{it.who}</span>
            <h3 className="font-semi mt-3 text-xl font-bold">{it.title}</h3>
            <p className="mt-2 text-ic-muted">{it.text}</p>
          </li>
        ))}
      </ol>
    </Section>
  )
}

export function Proof() {
  const p = site.proof
  const f = p.finding
  return (
    <Section id="preuves" title={p.title} intro={p.intro}>
      <div className="mt-12 grid items-start gap-10 lg:grid-cols-[1.25fr_.75fr]">
        <Card className="gap-0 py-0 ring-1 ring-ic-ink/20">
          <CardHeader className="flex flex-row items-center justify-between gap-4 border-b border-border py-5">
            <div>
              <CardDescription>Règle {f.rule}</CardDescription>
              <CardTitle className="text-lg">{f.title}</CardTitle>
            </div>
            <Badge className="border-ic-red bg-ic-red-wash text-ic-red" variant="outline">Élevé</Badge>
          </CardHeader>
          <CardContent className="grid px-0 md:grid-cols-3">
            {f.docs.map((d, i) => (
              <div key={d.name} className={cn("px-6 py-5", i > 0 && "border-t border-border md:border-t-0 md:border-l")}>
                <p className="text-[0.8125rem] text-ic-muted">{d.name}</p>
                <p className="mt-2.5 text-sm text-ic-muted">{d.field}</p>
                <p className={cn("font-semi mt-0.5 text-2xl font-bold", "off" in d && d.off && "text-ic-red underline decoration-wavy decoration-[1.5px] underline-offset-[6px]")}>{d.value}</p>
                <p className="mt-2 text-[0.8125rem] text-ic-blue-text">{d.where}</p>
              </div>
            ))}
          </CardContent>
          <CardFooter className="flex flex-wrap items-center justify-between gap-3 border-t border-border bg-ic-paper py-4">
            <p className="text-sm text-ic-muted">{f.note}</p>
            <Link href="/demo/audit" className={cn(buttonVariants(), "font-semibold")}>Préparer la demande de correction</Link>
          </CardFooter>
        </Card>
        <div className="grid gap-7">
          {p.facts.map((x) => (
            <div key={x.title}>
              <h3 className="font-semi text-lg font-bold">{x.title}</h3>
              <p className="mt-1.5 text-ic-muted">{x.text}</p>
            </div>
          ))}
        </div>
      </div>
    </Section>
  )
}

export function Limits() {
  const l = site.limits
  return (
    <Section title={l.title}>
      <div className="mt-12 grid border-t-2 border-ic-ink md:grid-cols-2">
        {l.items.map((it, i) => (
          <div key={it.title} className={cn("border-b border-border py-7 pr-8", i % 2 === 1 && "md:border-l md:pl-8")}>
            <h3 className="font-semi flex items-start gap-2.5 text-xl font-bold"><X className="mt-1 size-5 shrink-0 text-ic-red" aria-hidden />{it.title}</h3>
            <p className="mt-2 max-w-[30em] pl-7 text-ic-muted">{it.text}</p>
          </div>
        ))}
      </div>
    </Section>
  )
}

export function Pricing() {
  const p = site.pricing
  return (
    <Section id="tarifs" title={p.title} intro={p.intro}>
      <div className="mt-12 grid gap-5 md:grid-cols-3">
        {p.plans.map((pl) => (
          <Card key={pl.name} className={cn("relative", "highlight" in pl && pl.highlight ? "ring-2 ring-ic-ink" : "ring-1 ring-ic-ink/15")}>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="font-wide text-xl font-extrabold tracking-wide uppercase">{pl.name}</CardTitle>
                {"highlight" in pl && pl.highlight && <Badge>Le plus choisi</Badge>}
              </div>
              <CardDescription>{pl.docs} documents par mois, {pl.for}</CardDescription>
            </CardHeader>
            <CardContent>
              <p className="font-semi text-4xl font-bold">{nf.format(pl.price)} <span className="text-base font-medium text-ic-muted">DA / mois HT</span></p>
              <ul className="mt-5 grid gap-2.5">
                {pl.features.map((f) => <li key={f} className="flex gap-2.5"><Check className="mt-0.5 size-4 shrink-0 text-ic-blue" aria-hidden />{f}</li>)}
              </ul>
            </CardContent>
          </Card>
        ))}
      </div>
    </Section>
  )
}

export function Footer() {
  return (
    <footer className="bg-ic-ink py-12 text-white/80">
      <div className="mx-auto flex max-w-[1240px] flex-wrap items-end justify-between gap-8 px-5 md:px-10">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/brand/logo-stacked-white.svg" alt="Import Control" className="h-14 w-auto" />
        <div className="max-w-[36em] text-[0.9375rem]">
          <p>{site.footer.line}</p>
          <p className="mt-2 text-ic-violet-light">{site.footer.demoNote}</p>
        </div>
      </div>
    </footer>
  )
}
