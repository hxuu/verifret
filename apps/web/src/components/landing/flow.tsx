"use client"

import { forwardRef, useRef } from "react"
import { FileText, Landmark, Ship, Boxes } from "lucide-react"
import { AnimatedBeam } from "@/components/ui/animated-beam"
import { cn } from "@/lib/utils"
import { site } from "@/content/site"
import { Section } from "./sections"

const Node = forwardRef<HTMLDivElement, { className?: string; children: React.ReactNode }>(function Node({ className, children }, ref) {
  return (
    <div ref={ref} className={cn("z-10 flex items-center gap-3 rounded-md border border-ic-ink/20 bg-white px-4 py-3 shadow-sm", className)}>
      {children}
    </div>
  )
})

export function Flow() {
  const f = site.flow
  const box = useRef<HTMLDivElement>(null)
  const hub = useRef<HTMLDivElement>(null)
  const i0 = useRef<HTMLDivElement>(null), i1 = useRef<HTMLDivElement>(null), i2 = useRef<HTMLDivElement>(null), i3 = useRef<HTMLDivElement>(null)
  const o0 = useRef<HTMLDivElement>(null), o1 = useRef<HTMLDivElement>(null), o2 = useRef<HTMLDivElement>(null)
  const ins = [i0, i1, i2, i3]
  const outs = [o0, o1, o2]
  const outIcons = [Landmark, Ship, Boxes]

  return (
    <Section id="flux" title={f.title} intro={f.intro}>
      <div ref={box} className="relative mt-14 grid grid-cols-[1fr_auto_1fr] items-center gap-6 md:gap-16">
        <div className="grid gap-4">
          {f.inputs.map((x, i) => (
            <Node key={x} ref={ins[i]}><FileText className="size-4 text-ic-violet" aria-hidden /><span className="text-sm font-semibold md:text-base">{x}</span></Node>
          ))}
        </div>
        <div ref={hub} className="z-10 grid size-28 place-items-center rounded-full border-2 border-ic-ink bg-white shadow-[0_0_0_10px_var(--ic-violet-wash)] md:size-36">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/brand/mark.svg" alt="Import Control" className="w-20 md:w-24" />
        </div>
        <div className="grid gap-4">
          {f.outputs.map((o, i) => {
            const Icon = outIcons[i]
            return (
              <Node key={o.name} ref={outs[i]} className="flex-col items-start gap-0.5">
                <span className="flex items-center gap-2 text-sm font-bold md:text-base"><Icon className="size-4 text-ic-blue" aria-hidden />{o.name}</span>
                <span className="text-xs text-ic-muted md:text-sm">{o.what}</span>
              </Node>
            )
          })}
        </div>
        {ins.map((r, i) => (
          <AnimatedBeam key={`in${i}`} containerRef={box} fromRef={r} toRef={hub} curvature={(i - 1.5) * -18} pathColor="var(--ic-ink)" pathOpacity={0.12} gradientStartColor="#5A3E9B" gradientStopColor="#B8A8EC" duration={4} delay={i * 0.35} />
        ))}
        {outs.map((r, i) => (
          <AnimatedBeam key={`out${i}`} containerRef={box} fromRef={hub} toRef={r} curvature={(i - 1) * -20} pathColor="var(--ic-ink)" pathOpacity={0.12} gradientStartColor="#1F7A8C" gradientStopColor="#7FCAD6" duration={4} delay={1.6 + i * 0.35} />
        ))}
      </div>
    </Section>
  )
}
