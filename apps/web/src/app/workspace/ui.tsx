"use client"

import { useState } from "react"
import { Loader2 } from "lucide-react"
import { BlurFade } from "@/components/ui/blur-fade"
import { NumberTicker } from "@/components/ui/number-ticker"
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { cn } from "@/lib/utils"

/** Shared look for the workspace: paper cards with an ink border and an offset wash, like the landing page sheets. */
export const ui = {
  card: "rounded-[var(--radius)] border border-ic-ink/20 bg-white shadow-[10px_12px_0_-6px_var(--ic-violet-wash)]",
  input: "h-10 w-full min-w-0 rounded-[var(--radius)] border border-input bg-white px-3 text-sm text-ic-ink outline-none transition placeholder:text-ic-muted/60 focus-visible:border-ic-violet focus-visible:ring-3 focus-visible:ring-ic-violet/20 disabled:opacity-60",
  primary: "inline-flex h-10 items-center justify-center gap-2 rounded-[var(--radius)] bg-ic-ink px-4 text-sm font-semibold text-white transition hover:bg-ic-ink/85 active:translate-y-px disabled:pointer-events-none disabled:opacity-60",
  secondary: "inline-flex h-10 items-center justify-center gap-2 rounded-[var(--radius)] border border-ic-ink/25 bg-white px-4 text-sm font-semibold text-ic-ink transition hover:bg-ic-violet-wash active:translate-y-px disabled:pointer-events-none disabled:opacity-60",
  danger: "inline-flex h-10 items-center justify-center gap-2 rounded-[var(--radius)] border border-ic-red/30 bg-ic-red-wash px-4 text-sm font-semibold text-ic-red transition hover:bg-ic-red/15 active:translate-y-px disabled:pointer-events-none disabled:opacity-60",
  ghost: "inline-flex h-8 items-center justify-center gap-1.5 rounded-[var(--radius)] px-2.5 text-sm font-medium text-ic-muted transition hover:bg-ic-violet-wash hover:text-ic-ink disabled:opacity-50",
}

export function PageHeader({ eyebrow, title, intro, actions }: {
  eyebrow: string; title: string; intro?: React.ReactNode; actions?: React.ReactNode
}) {
  return (
    <BlurFade className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="font-wide text-xs font-bold tracking-[.16em] text-ic-violet uppercase">{eyebrow}</p>
        <h1 className="font-semi mt-1.5 text-[clamp(1.8rem,1.3rem+1.4vw,2.5rem)] leading-[1.05] font-[720] tracking-[-0.01em]">{title}</h1>
        {intro && <p className="mt-2 max-w-[44em] text-ic-muted">{intro}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </BlurFade>
  )
}

export function Panel({ title, description, actions, children, className, delay = 0.05 }: {
  title?: React.ReactNode; description?: React.ReactNode; actions?: React.ReactNode
  children: React.ReactNode; className?: string; delay?: number
}) {
  return (
    <BlurFade delay={delay} className={cn(ui.card, "min-w-0 p-5 sm:p-6", className)}>
      {(title || actions) && (
        <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div>
            {title && <h2 className="font-semi text-lg font-bold">{title}</h2>}
            {description && <p className="mt-0.5 text-sm text-ic-muted">{description}</p>}
          </div>
          {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
        </div>
      )}
      {children}
    </BlurFade>
  )
}

export function Stat({ label, value, note, tone = "ink", delay = 0 }: {
  label: string; value: number; note?: React.ReactNode; tone?: "ink" | "violet" | "blue" | "ochre"; delay?: number
}) {
  return (
    <BlurFade delay={delay} className={cn(ui.card, "relative overflow-hidden p-4")}>
      <span aria-hidden className={cn("absolute inset-y-0 left-0 w-1",
        tone === "ink" && "bg-ic-ink", tone === "violet" && "bg-ic-violet", tone === "blue" && "bg-ic-blue", tone === "ochre" && "bg-ic-ochre")} />
      <p className="text-xs font-semibold tracking-wide text-ic-muted uppercase">{label}</p>
      <p className="font-semi mt-1 text-3xl font-bold">{value > 0 ? <NumberTicker value={value} /> : 0}</p>
      {note && <p className="mt-0.5 text-sm text-ic-muted">{note}</p>}
    </BlurFade>
  )
}

export function Empty({ icon, title, children }: { icon: React.ReactNode; title: string; children?: React.ReactNode }) {
  return (
    <div className="grid place-items-center gap-2 rounded-[var(--radius)] border border-dashed border-ic-ink/20 px-6 py-10 text-center">
      <div className="grid size-12 place-items-center rounded-full bg-ic-violet-wash text-ic-violet">{icon}</div>
      <p className="font-semibold">{title}</p>
      {children && <div className="max-w-sm text-sm text-ic-muted">{children}</div>}
    </div>
  )
}

/** A destructive or significant action behind a confirmation dialog. */
export function Confirm({ trigger, ariaLabel, triggerClassName, title, description, confirmLabel, onConfirm, tone = "danger", disabled }: {
  trigger: React.ReactNode; ariaLabel?: string; triggerClassName?: string; title: string; description: React.ReactNode; confirmLabel: string
  onConfirm: () => Promise<void> | void; tone?: "danger" | "primary"; disabled?: boolean
}) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  return (
    <AlertDialog open={open} onOpenChange={setOpen}>
      <AlertDialogTrigger disabled={disabled} aria-label={ariaLabel} render={<button type="button" className={triggerClassName ?? ui.ghost} />}>{trigger}</AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription>{description}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={busy}>Cancel</AlertDialogCancel>
          <AlertDialogAction disabled={busy} className={tone === "danger" ? "bg-ic-red text-white hover:bg-ic-red/85" : "bg-ic-ink text-white"}
            onClick={async (event) => {
              event.preventDefault()
              setBusy(true)
              try { await onConfirm(); setOpen(false) } finally { setBusy(false) }
            }}>
            {busy && <Loader2 className="size-4 animate-spin" />}{confirmLabel}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

export function initials(name: string, email: string) {
  const source = name.trim() || email.split("@")[0] || "?"
  const parts = source.split(/[\s._-]+/).filter(Boolean)
  return ((parts[0]?.[0] ?? "?") + (parts[1]?.[0] ?? "")).toUpperCase()
}
