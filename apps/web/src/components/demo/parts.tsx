"use client"

import { useEffect, useRef } from "react"
import gsap from "gsap"
import { useGSAP } from "@gsap/react"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import type { Status } from "@/content/demo"
import { nf } from "./store"

gsap.registerPlugin(useGSAP)

const tone: Record<Status, string> = {
  pass: "border-ic-blue-text/50 bg-ic-tint text-ic-blue-text",
  block: "border-ic-red/50 bg-ic-red-wash text-ic-red",
  warn: "border-ic-ochre/60 bg-ic-ochre-wash text-ic-ochre-text",
  wait: "border-border bg-white text-ic-muted",
  done: "border-ic-violet/50 bg-ic-violet-wash text-ic-violet",
}

/** Status word with a colour; the word is always there, colour is never the only signal. */
export function StatusBadge({ status, children, className }: { status: Status; children: React.ReactNode; className?: string }) {
  return (
    <Badge variant="outline" className={cn("gap-1.5 rounded-sm font-semibold", tone[status], className)}>
      <span className="size-1.5 rotate-45 bg-current" aria-hidden />
      {children}
    </Badge>
  )
}

/** A seal that comes down with a GSAP "slam" every time its image changes. */
export function Stamp({ src, alt, className, rotate = -12 }: { src: string; alt: string; className?: string; rotate?: number }) {
  const ref = useRef<HTMLImageElement>(null)
  useGSAP(
    () => {
      const mm = gsap.matchMedia()
      mm.add("(prefers-reduced-motion: no-preference)", () => {
        gsap.fromTo(ref.current, { scale: 2, autoAlpha: 0, rotate: rotate - 14 }, { scale: 1, autoAlpha: 0.95, rotate, duration: 0.34, ease: "power4.in" })
      })
    },
    { dependencies: [src], revertOnUpdate: true },
  )
  // eslint-disable-next-line @next/next/no-img-element
  return <img ref={ref} src={src} alt={alt} className={cn("ink-texture opacity-95", className)} style={{ rotate: `${rotate}deg` }} />
}

/** Number that tweens to its new value (DA amounts, ratios). */
export function AnimatedNumber({ value, format = (n: number) => nf.format(n), className }: { value: number; format?: (n: number) => string; className?: string }) {
  const ref = useRef<HTMLSpanElement>(null)
  const last = useRef(value)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches
    const obj = { v: last.current }
    if (reduce) { el.textContent = format(value); last.current = value; return }
    const t = gsap.to(obj, { v: value, duration: 0.7, ease: "power3.out", onUpdate: () => { el.textContent = format(obj.v) } })
    last.current = value
    return () => { t.kill() }
  }, [value, format])
  return <span ref={ref} className={className}>{format(value)}</span>
}

export function PageHeader({ crumb, title, children }: { crumb?: string; title: string; children?: React.ReactNode }) {
  return (
    <header className="mb-6">
      {crumb && <p className="mb-1 text-sm font-semibold text-ic-violet">{crumb}</p>}
      <h1 className="font-semi text-[clamp(1.6rem,1.2rem+1.4vw,2.2rem)] leading-tight font-bold">{title}</h1>
      {children && <div className="mt-1.5 text-ic-muted">{children}</div>}
    </header>
  )
}

/** Entrance for each demo screen: one short, quiet stagger of its panels. */
export function Screen({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  useGSAP(
    () => {
      const mm = gsap.matchMedia()
      mm.add("(prefers-reduced-motion: no-preference)", () => {
        gsap.from(ref.current!.querySelectorAll(":scope > *"), { y: 14, autoAlpha: 0, duration: 0.45, stagger: 0.06, ease: "power2.out" })
      })
    },
    { scope: ref },
  )
  return <div ref={ref} className="grid gap-5">{children}</div>
}
