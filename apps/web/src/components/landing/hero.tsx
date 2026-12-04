"use client"

import { useRef } from "react"
import Link from "next/link"
import gsap from "gsap"
import { SplitText } from "gsap/SplitText"
import { useGSAP } from "@gsap/react"
import { ShieldCheck, Undo2 } from "lucide-react"
import { buttonVariants } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import { site } from "@/content/site"

gsap.registerPlugin(SplitText, useGSAP)

export function Hero() {
  const root = useRef<HTMLElement>(null)
  const h = site.hero
  const d = h.document

  useGSAP(
    () => {
      const mm = gsap.matchMedia()
      mm.add("(prefers-reduced-motion: no-preference)", () => {
        const split = SplitText.create(".hero-title", { type: "words", mask: "words" })
        const tl = gsap.timeline({ defaults: { ease: "power3.out" } })
        tl.from(split.words, { yPercent: 110, duration: 0.8, stagger: 0.045 })
          .from(".hero-fade", { autoAlpha: 0, y: 16, duration: 0.6, stagger: 0.08 }, "-=0.45")
          // the ship sails in and berths at the quay
          .from(".hero-ship", { xPercent: -260, duration: 1.6, ease: "power2.inOut" }, 0.1)
          .from(".hero-water line", { scaleX: 0, transformOrigin: "left center", duration: 1.2, stagger: 0.12 }, 0.1)
          .to(".hero-ship", { y: -2, duration: 1.4, ease: "sine.inOut", yoyo: true, repeat: -1 }, ">")
          // the document is unloaded
          .from(".hero-sheet", { y: 60, autoAlpha: 0, rotate: 4, duration: 0.7 }, 1.1)
          .from(".hero-row", { autoAlpha: 0, x: -10, duration: 0.3, stagger: 0.06 }, 1.35)
          .from(".hero-slip", { x: -50, autoAlpha: 0, rotate: -8, duration: 0.6 }, 1.75)
          .fromTo(".hero-hit", { backgroundColor: "rgba(179,38,30,0)" }, { backgroundColor: "rgba(179,38,30,0.12)", duration: 0.25, repeat: 3, yoyo: true }, 2.1)
          // the stamp comes down
          .fromTo(
            ".hero-stamp",
            { scale: 2.1, autoAlpha: 0, rotate: -24 },
            { scale: 1, autoAlpha: 0.96, rotate: -14, duration: 0.32, ease: "power4.in" },
            2.6,
          )
          .to(".hero-sheet", { y: 4, duration: 0.07, yoyo: true, repeat: 1, ease: "power1.inOut" }, ">-0.02")
          .from(".hero-verdict", { y: 24, autoAlpha: 0, duration: 0.5 }, ">0.1")
        return () => split.revert()
      })
    },
    { scope: root },
  )

  return (
    <section ref={root} className="relative overflow-hidden" aria-labelledby="hero-title">
      <div className="mx-auto grid max-w-[1240px] items-center gap-12 px-5 pt-14 pb-20 md:px-10 lg:grid-cols-[1.05fr_.95fr] lg:pt-20 lg:pb-28">
        <div>
          <h1
            id="hero-title"
            className="hero-title font-semi max-w-[13ch] text-[clamp(2.5rem,1.3rem+4vw,4.5rem)] leading-[1.02] font-[720] tracking-[-0.012em]"
          >
            {h.title}
          </h1>
          <p className="hero-fade mt-7 max-w-[33em] text-lg leading-relaxed text-ic-muted md:text-xl">{h.subtitle}</p>
          <div className="hero-fade mt-9 flex flex-wrap gap-3">
            <Link href={h.primary.href} className={cn(buttonVariants({ size: "lg" }), "h-12 px-6 text-base font-semibold")}>
              {h.primary.label}
            </Link>
            <Link
              href={h.secondary.href}
              className={cn(buttonVariants({ size: "lg", variant: "outline" }), "h-12 border-2 border-ic-ink px-6 text-base font-semibold")}
            >
              {h.secondary.label}
            </Link>
          </div>
          <ul className="hero-fade mt-7 grid gap-2 text-[0.9375rem] text-ic-muted">
            <li className="flex items-center gap-2.5"><ShieldCheck className="size-4 text-ic-blue" aria-hidden />{h.proof}</li>
            <li className="flex items-center gap-2.5"><Undo2 className="size-4 text-ic-blue" aria-hidden />{h.risk}</li>
          </ul>
        </div>

        <figure className="relative mx-auto w-full max-w-[560px]" aria-label="Exemple : un connaissement bloqué par le verrou de chronologie">
          {/* the port: water, quay and the ship berthing */}
          <div className="relative h-28" aria-hidden>
            <svg className="hero-water absolute inset-x-0 bottom-3 h-6 w-full" viewBox="0 0 560 24" preserveAspectRatio="none">
              <line x1="0" y1="6" x2="520" y2="6" stroke="var(--ic-blue)" strokeWidth="3" strokeLinecap="round" />
              <line x1="60" y1="16" x2="470" y2="16" stroke="var(--ic-blue)" strokeWidth="3" strokeLinecap="round" opacity=".55" />
            </svg>
            <div className="absolute right-0 bottom-0 h-16 w-3 rounded-sm bg-ic-ink" />
            <div className="absolute right-3 bottom-[52px] h-2 w-10 rounded-sm bg-ic-ink" />
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/brand/mark.svg" alt="" className="hero-ship absolute right-12 bottom-1 w-[150px]" />
          </div>

          <article className="hero-sheet relative ml-[6%] rotate-[1.2deg] border border-ic-ink/30 bg-white p-6 shadow-[18px_22px_0_-6px_var(--ic-violet-wash)]">
            <header className="mb-1.5 flex items-baseline justify-between gap-3 border-b-2 border-ic-ink pb-2.5">
              <h2 className="font-wide text-[1.0625rem] font-bold tracking-[.03em] uppercase">{d.title}</h2>
              <span className="text-xs text-ic-muted">{d.status}</span>
            </header>
            <dl className="grid grid-cols-[9.5em_1fr] text-[0.9rem] sm:grid-cols-[10.5em_1fr]">
              {d.rows.map(([k, v], i) => {
                const hit = i === d.highlightRow
                return (
                  <div key={k} className={cn("hero-row col-span-2 grid grid-cols-subgrid border-b border-border", hit && "hero-hit")}>
                    <dt className={cn("py-2.5", hit ? "pl-2.5 font-semibold text-ic-red shadow-[inset_3px_0_0_var(--ic-red)]" : "text-ic-muted")}>{k}</dt>
                    <dd className="py-2.5 font-semibold">{v}</dd>
                  </div>
                )
              })}
            </dl>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/brand/seal-bloque.svg" alt="Cachet : bloqué" className="hero-stamp ink-texture pointer-events-none absolute -right-10 -bottom-14 w-[clamp(140px,14vw,190px)] rotate-[-14deg] opacity-95" />
          </article>

          <div className="mt-4 grid gap-3 sm:grid-cols-[0.9fr_1.1fr] sm:items-end">
            <aside className="hero-slip -rotate-2 border border-ic-ink/30 bg-ic-paper p-4 shadow-[8px_10px_0_-4px_var(--ic-tint)] sm:-mt-10">
              <p className="font-wide text-xs font-bold tracking-[.04em] text-ic-blue-text uppercase">{d.slip.title}</p>
              <p className="mt-1 text-sm text-ic-muted">{d.slip.ref}</p>
              <p className="font-semi mt-1 text-2xl font-bold">{d.slip.date}</p>
            </aside>
            <figcaption className="hero-verdict rounded-md bg-ic-ink p-4 text-white">
              <p className="text-[0.9375rem] leading-snug">{d.finding}</p>
              <p className="mt-2 text-[0.8125rem] text-ic-violet-light">{d.rule}</p>
            </figcaption>
          </div>
        </figure>
      </div>
    </section>
  )
}
