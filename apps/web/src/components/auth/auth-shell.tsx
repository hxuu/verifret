"use client"

import { useRef } from "react"
import Link from "next/link"
import gsap from "gsap"
import { useGSAP } from "@gsap/react"
import { Check, ShieldCheck } from "lucide-react"
import { Marquee } from "@/components/ui/marquee"
import { DotPattern } from "@/components/ui/dot-pattern"
import { BlurFade } from "@/components/ui/blur-fade"
import { BorderBeam } from "@/components/ui/border-beam"
import { cn } from "@/lib/utils"
import { site } from "@/content/site"

gsap.registerPlugin(useGSAP)

/** Split layout shared by every sign-in screen: the ink side tells the story, the paper side holds the form. */
export function AuthShell({ eyebrow, title, intro, children, footer, stamp = "conforme" }: {
  eyebrow: string
  title: string
  intro?: React.ReactNode
  children: React.ReactNode
  footer?: React.ReactNode
  stamp?: "conforme" | "averifier" | "bloque"
}) {
  const root = useRef<HTMLDivElement>(null)

  useGSAP(() => {
    const mm = gsap.matchMedia()
    mm.add("(prefers-reduced-motion: no-preference)", () => {
      gsap.timeline({ defaults: { ease: "power3.out" } })
        .from(".auth-sheet", { y: 48, autoAlpha: 0, rotate: 3, duration: 0.8 })
        .from(".auth-row", { x: -12, autoAlpha: 0, duration: 0.35, stagger: 0.07 }, "-=0.35")
        .fromTo(".auth-stamp",
          { scale: 2.2, autoAlpha: 0, rotate: -26 },
          { scale: 1, autoAlpha: 0.95, rotate: -12, duration: 0.34, ease: "power4.in" }, "+=0.1")
        .to(".auth-sheet", { y: 4, duration: 0.07, yoyo: true, repeat: 1 }, ">-0.02")
    })
  }, { scope: root })

  return (
    <div ref={root} className="grid min-h-svh bg-ic-paper lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)]">
      <aside className="relative hidden overflow-hidden bg-ic-ink text-white lg:flex lg:flex-col">
        <DotPattern width={22} height={22} cr={1.1} className="text-white/10 [mask-image:radial-gradient(70%_60%_at_30%_40%,white,transparent)]" />
        <div className="relative z-10 flex items-center justify-between px-10 pt-9">
          <Link href="/" aria-label="Import Control, accueil">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/brand/logo-horizontal-on-ink.svg" alt="Import Control" className="h-9 w-auto" />
          </Link>
          <span className="rounded-full border border-white/20 px-3 py-1 text-xs tracking-wide text-white/70 uppercase">Synthetic pilot</span>
        </div>

        <div className="relative z-10 flex flex-1 flex-col justify-center px-10 py-12">
          <p className="font-wide text-xs font-bold tracking-[.18em] text-ic-blue-light uppercase">Verification workspace</p>
          <h2 className="font-semi mt-4 max-w-[15ch] text-[clamp(2rem,1.2rem+2.4vw,3.1rem)] leading-[1.04] font-[720]">
            Every shipment file, checked before the bank and the port.
          </h2>

          <figure aria-hidden className="relative mt-10 max-w-[440px]">
            <article className="auth-sheet relative rotate-[1.2deg] border border-white/15 bg-white p-5 text-ic-ink shadow-[16px_18px_0_-6px_rgba(184,168,236,.35)]">
              <header className="mb-1 flex items-baseline justify-between border-b-2 border-ic-ink pb-2">
                <span className="font-wide text-sm font-bold tracking-[.04em] uppercase">Packing list · v2</span>
                <span className="text-xs text-ic-muted">Synthetic</span>
              </header>
              {[["Gross weight", "1 040 kg"], ["Net weight", "985 kg"], ["Packaging", "55 kg"], ["Invoice total", "EUR 12 480.00"]].map(([k, v]) => (
                <div key={k} className="auth-row flex justify-between border-b border-border py-2 text-sm">
                  <span className="text-ic-muted">{k}</span><span className="font-semibold">{v}</span>
                </div>
              ))}
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={`/brand/seal-${stamp}.svg`} alt="" className="auth-stamp ink-texture pointer-events-none absolute -right-8 -bottom-12 w-36 rotate-[-12deg]" />
            </article>
          </figure>
        </div>

        <div className="relative z-10 border-t border-white/10 py-3">
          <Marquee pauseOnHover className="[--duration:42s] [--gap:0.6rem]">
            {site.rules.map((rule) => (
              <span key={rule} className="flex items-center gap-2 rounded-full border border-white/15 px-3 py-1 text-xs whitespace-nowrap text-white/80">
                <Check className="size-3 text-ic-blue-light" aria-hidden />{rule}
              </span>
            ))}
          </Marquee>
        </div>
      </aside>

      <main className="relative flex flex-col">
        <div className="flex items-center justify-between px-5 pt-6 md:px-10 lg:justify-end">
          <Link href="/" className="lg:hidden" aria-label="Import Control, accueil">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/brand/logo-horizontal.svg" alt="Import Control" className="h-8 w-auto" />
          </Link>
          <Link href="/" className="text-sm font-medium text-ic-muted hover:text-ic-ink hover:underline hover:underline-offset-4">← Back to the site</Link>
        </div>
        <div className="flex flex-1 items-center justify-center px-5 py-10 md:px-10">
          <div className="w-full max-w-[440px]">
            <BlurFade delay={0.05}>
              <p className="font-wide text-xs font-bold tracking-[.16em] text-ic-violet uppercase">{eyebrow}</p>
              <h1 className="font-semi mt-2 text-[clamp(1.9rem,1.4rem+1.6vw,2.6rem)] leading-[1.05] font-[720] tracking-[-0.01em]">{title}</h1>
              {intro && <div className="mt-3 text-[0.98rem] leading-relaxed text-ic-muted">{intro}</div>}
            </BlurFade>
            <BlurFade delay={0.15}>
              <div className="relative mt-8 overflow-hidden rounded-[var(--radius)] border border-ic-ink/25 bg-white p-6 shadow-[14px_16px_0_-6px_var(--ic-violet-wash)] sm:p-7">
                {children}
                <BorderBeam size={90} duration={9} colorFrom="var(--ic-violet)" colorTo="var(--ic-blue)" borderWidth={1.5} />
              </div>
            </BlurFade>
            {footer && <BlurFade delay={0.25}><div className="mt-6 text-center text-sm text-ic-muted">{footer}</div></BlurFade>}
            <p className="mt-10 flex items-center justify-center gap-2 text-xs text-ic-muted">
              <ShieldCheck className="size-3.5 text-ic-blue" aria-hidden />Use synthetic documents only during the pilot.
            </p>
          </div>
        </div>
      </main>
    </div>
  )
}

export const fieldClass = "h-11 w-full min-w-0 rounded-[var(--radius)] border border-input bg-white px-3 text-[0.95rem] text-ic-ink outline-none transition placeholder:text-ic-muted/60 focus-visible:border-ic-violet focus-visible:ring-3 focus-visible:ring-ic-violet/20 aria-invalid:border-ic-red disabled:opacity-60"
export const primaryButton = "inline-flex h-11 w-full items-center justify-center gap-2 rounded-[var(--radius)] bg-ic-ink px-5 font-semibold text-white transition hover:bg-ic-ink/85 active:translate-y-px disabled:pointer-events-none disabled:opacity-60"

export function Field({ label, hint, error, children, className }: {
  label: string; hint?: React.ReactNode; error?: string; children: React.ReactNode; className?: string
}) {
  return (
    <label className={cn("grid gap-1.5 text-sm font-medium text-ic-ink", className)}>
      <span className="flex items-baseline justify-between gap-2">{label}{hint && <span className="text-xs font-normal text-ic-muted">{hint}</span>}</span>
      {children}
      {error && <span role="alert" className="text-xs font-normal text-ic-red">{error}</span>}
    </label>
  )
}

export function FormAlert({ tone = "error", children }: { tone?: "error" | "success" | "info"; children: React.ReactNode }) {
  return (
    <div role={tone === "error" ? "alert" : "status"} className={cn(
      "rounded-[var(--radius)] border px-3.5 py-2.5 text-sm leading-snug",
      tone === "error" && "border-ic-red/30 bg-ic-red-wash text-ic-red",
      tone === "success" && "border-ic-blue/30 bg-ic-tint text-ic-blue-text",
      tone === "info" && "border-ic-violet/25 bg-ic-violet-wash text-ic-ink",
    )}>{children}</div>
  )
}
