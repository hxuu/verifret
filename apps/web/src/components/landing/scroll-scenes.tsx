"use client"

import { useRef } from "react"
import gsap from "gsap"
import { ScrollTrigger } from "gsap/ScrollTrigger"
import { useGSAP } from "@gsap/react"
import { Check } from "lucide-react"
import { buttonVariants } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import { site } from "@/content/site"

gsap.registerPlugin(ScrollTrigger, useGSAP)

const nf = new Intl.NumberFormat("fr-FR")

/** The import route: on wide screens the section pins and the ship sails along the milestones as you scroll. */
export function Route() {
  const root = useRef<HTMLElement>(null)
  const r = site.route
  const n = r.milestones.length

  useGSAP(
    () => {
      const mm = gsap.matchMedia()
      mm.add("(min-width: 1024px) and (prefers-reduced-motion: no-preference)", () => {
        const stages = gsap.utils.toArray<HTMLElement>(".route-stage")
        gsap.set(stages, { autoAlpha: 0, y: 24 })
        gsap.set(stages[0], { autoAlpha: 1, y: 0 })
        const tl = gsap.timeline({
          defaults: { ease: "none" },
          scrollTrigger: { trigger: ".route-pin", start: "top top+=80", end: "+=1800", scrub: 0.6, pin: true, anticipatePin: 1 },
        })
        tl.to(".route-ship", { left: "100%", xPercent: -100, duration: 1 }, 0)
          .to(".route-progress", { scaleX: 1, duration: 1 }, 0)
        r.milestones.forEach((_, i) => {
          tl.to(`.route-ms-${i}`, { backgroundColor: "var(--ic-ink)", borderColor: "var(--ic-ink)", duration: 0.02 }, i / (n - 1) - 0.01)
        })
        r.stages.forEach((s, i) => {
          if (i === 0) return
          const at = s.from / (n - 1) - 0.02
          tl.to(stages[i - 1], { autoAlpha: 0, y: -24, duration: 0.06 }, at).to(stages[i], { autoAlpha: 1, y: 0, duration: 0.06 }, at + 0.04)
        })
      })
    },
    { scope: root },
  )

  const tones = ["border-ic-violet bg-ic-violet-wash", "border-ic-blue bg-ic-tint", "border-ic-ink bg-white"]

  return (
    <section ref={root} id="parcours" className="border-t border-border py-[clamp(64px,8vw,112px)]" aria-labelledby="route-title">
      <div className="route-pin mx-auto max-w-[1240px] px-5 md:px-10">
        <h2 id="route-title" className="font-semi max-w-[22ch] text-[clamp(2.1rem,1.4rem+3vw,3.4rem)] leading-[1.06] font-bold tracking-[-0.01em]">{r.title}</h2>

        <div className="relative mt-14 hidden lg:block" aria-hidden>
          <div className="relative h-24">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/brand/mark.svg" alt="" className="route-ship absolute bottom-6 left-0 w-28" />
            <div className="absolute inset-x-0 bottom-[30px] h-[3px] bg-ic-ink/15" />
            <div className="route-progress absolute inset-x-0 bottom-[30px] h-[3px] origin-left scale-x-0 bg-ic-blue" />
          </div>
          <div className="relative grid" style={{ gridTemplateColumns: `repeat(${n - 1}, 1fr) 0` }}>
            {r.milestones.map((m, i) => (
              <div key={m} className="relative -mt-[39px]">
                <span className={cn(`route-ms-${i}`, "block size-4 rotate-45 border-2 border-ic-ink/40 bg-ic-paper", i === n - 1 && "-ml-4")} />
                <p className={cn("mt-3 text-sm font-semibold whitespace-nowrap", i === n - 1 && "-translate-x-full")}>{m}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="relative mt-10 grid gap-4 lg:mt-12 lg:block lg:h-[300px]">
          {r.stages.map((s, i) => (
            <div key={s.name} className={cn("route-stage border-t-4 p-6 lg:absolute lg:inset-x-0 lg:top-0 lg:grid lg:grid-cols-[.8fr_1.2fr] lg:gap-10 lg:p-8", tones[i])}>
              <div>
                <p className="text-sm font-semibold text-ic-muted">{s.name}, {r.milestones[s.from].toLowerCase()} à {r.milestones[s.to].toLowerCase()}</p>
                <h3 className="font-semi mt-1.5 text-[clamp(1.5rem,1.2rem+1vw,2.1rem)] font-bold">{s.title}</h3>
              </div>
              <ul className="mt-4 grid gap-2.5 lg:mt-0">
                {s.points.map((p) => <li key={p} className="flex gap-2.5"><Check className="mt-1 size-4 shrink-0 text-ic-blue" aria-hidden />{p}</li>)}
              </ul>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

/** Micro-importers: the quota meter fills when it scrolls into view. */
export function Micro() {
  const root = useRef<HTMLElement>(null)
  const m = site.micro
  const q = m.quota
  const pct = (q.used / q.cap) * 100

  useGSAP(
    () => {
      const mm = gsap.matchMedia()
      mm.add("(prefers-reduced-motion: no-preference)", () => {
        gsap.from(".micro-fill", { scaleX: 0, transformOrigin: "left", duration: 1.4, ease: "power3.out", scrollTrigger: { trigger: ".micro-meter", start: "top 80%" } })
        const counter = { v: 0 }
        gsap.to(counter, {
          v: q.used, duration: 1.4, ease: "power3.out",
          scrollTrigger: { trigger: ".micro-meter", start: "top 80%" },
          onUpdate: () => { const el = root.current?.querySelector(".micro-num"); if (el) el.textContent = `${nf.format(Math.round(counter.v))} DA` },
        })
      })
    },
    { scope: root },
  )

  return (
    <section ref={root} id="micro" className="bg-ic-ink py-[clamp(64px,8vw,112px)] text-white" aria-labelledby="micro-title">
      <div className="mx-auto max-w-[1240px] px-5 md:px-10">
        <h2 id="micro-title" className="font-semi max-w-[20ch] text-[clamp(2.1rem,1.4rem+3vw,3.4rem)] leading-[1.06] font-bold">{m.title}</h2>
        <p className="mt-5 max-w-[34em] text-lg text-white/80 md:text-xl">{m.intro}</p>
        <div className="mt-12 grid items-start gap-12 lg:grid-cols-[.9fr_1.1fr]">
          <div className="micro-meter rounded-md border border-white/20 p-7">
            <p className="text-white/75">{q.label}</p>
            <p className="font-semi mt-1.5 text-4xl font-bold"><span className="micro-num">{nf.format(q.used)} DA</span> <span className="text-base font-medium text-white/65">sur {nf.format(q.cap)} DA</span></p>
            <div className="relative mt-4 h-3 bg-white/12" role="img" aria-label={`${Math.round(pct)} % du plafond par voyage`}>
              <div className="micro-fill absolute inset-y-0 left-0 bg-ic-blue-light" style={{ width: `${pct}%` }} />
              <div className="absolute -inset-y-1.5 right-0 w-0.5 bg-white" />
            </div>
            <div className="mt-6 flex items-center gap-3 text-white/75">
              {Array.from({ length: q.tripsCap }).map((_, i) => <span key={i} className={cn("size-5 rotate-45 border-2 border-ic-violet-light", i < q.trips && "bg-ic-violet-light")} />)}
              <span>{q.trips} voyage sur {q.tripsCap} ce mois-ci</span>
            </div>
          </div>
          <div>
            <ul className="grid gap-x-8 gap-y-4 sm:grid-cols-2">
              {m.checks.map((c) => <li key={c} className="flex gap-3"><Check className="mt-1 size-4 shrink-0 text-ic-blue-light" aria-hidden />{c}</li>)}
            </ul>
            <p className="mt-7 border-t border-white/20 pt-5 text-ic-violet-light">{m.note}</p>
          </div>
        </div>
      </div>
    </section>
  )
}

/** Final call: the CONFORME stamp comes down when the section scrolls in, closing the story the hero opened. */
export function FinalCta() {
  const root = useRef<HTMLElement>(null)
  const a = site.audit
  useGSAP(
    () => {
      const mm = gsap.matchMedia()
      mm.add("(prefers-reduced-motion: no-preference)", () => {
        gsap.fromTo(".final-stamp", { scale: 2, autoAlpha: 0, rotate: -10 }, { scale: 1, autoAlpha: 0.95, rotate: 8, duration: 0.35, ease: "power4.in", scrollTrigger: { trigger: ".final-stamp", start: "top 75%" } })
      })
    },
    { scope: root },
  )
  return (
    <section ref={root} id="audit" className="border-t border-border bg-white py-[clamp(72px,10vw,140px)]">
      <div className="mx-auto grid max-w-[1240px] items-center gap-12 px-5 md:px-10 lg:grid-cols-[1.3fr_.7fr]">
        <div>
          <h2 className="font-semi max-w-[14ch] text-[clamp(2.4rem,1.3rem+4vw,4.4rem)] leading-[1.02] font-[720] tracking-[-0.012em]">{a.title}</h2>
          <p className="mt-6 max-w-[32em] text-lg text-ic-muted md:text-xl">{a.text}</p>
          <div className="mt-9 flex flex-wrap items-center gap-3">
            <a href={`mailto:${site.contactEmail}?subject=${encodeURIComponent(a.primary.subject)}`} className={cn(buttonVariants({ size: "lg" }), "h-12 px-6 text-base font-semibold")}>{a.primary.label}</a>
            <a href="/demo" className={cn(buttonVariants({ size: "lg", variant: "outline" }), "h-12 border-2 border-ic-ink px-6 text-base font-semibold")}>Ouvrir la démo</a>
            <span className="text-ic-muted">{a.risk}</span>
          </div>
        </div>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/brand/seal-conforme.svg" alt="Cachet Import Control : conforme" className="final-stamp ink-texture w-[min(300px,70%)] rotate-[8deg] justify-self-center opacity-95" />
      </div>
    </section>
  )
}
