"use client"

import { useId, useState } from "react"
import { Eye, EyeOff } from "lucide-react"
import { cn } from "@/lib/utils"
import { fieldClass } from "./auth-shell"

export const MIN_PASSWORD = 10

export function passwordScore(value: string) {
  if (!value) return 0
  let score = 0
  if (value.length >= MIN_PASSWORD) score++
  if (value.length >= 14) score++
  if (/[a-z]/.test(value) && /[A-Z]/.test(value)) score++
  if (/\d/.test(value)) score++
  if (/[^A-Za-z0-9]/.test(value)) score++
  return Math.min(4, value.length < MIN_PASSWORD ? Math.min(score, 1) : score)
}

const LABELS = ["Too short", "Weak", "Fair", "Good", "Strong"]
const COLORS = ["bg-ic-red", "bg-ic-red", "bg-ic-ochre", "bg-ic-blue", "bg-ic-violet"]

export function PasswordField({ name = "password", label = "Password", autoComplete, value, onChange, meter, hint }: {
  name?: string
  label?: string
  autoComplete: "current-password" | "new-password"
  value: string
  onChange: (value: string) => void
  meter?: boolean
  hint?: React.ReactNode
}) {
  const id = useId()
  const [visible, setVisible] = useState(false)
  const score = passwordScore(value)
  return (
    <div className="grid gap-1.5 text-sm font-medium text-ic-ink">
      <div className="flex items-baseline justify-between gap-2">
        <label htmlFor={id}>{label}</label>
        {hint && <span className="text-xs font-normal">{hint}</span>}
      </div>
      <div className="relative">
        <input id={id} name={name} type={visible ? "text" : "password"} autoComplete={autoComplete} required
          minLength={autoComplete === "new-password" ? MIN_PASSWORD : undefined} maxLength={72}
          value={value} onChange={(event) => onChange(event.target.value)} className={cn(fieldClass, "pr-11")} />
        <button type="button" onClick={() => setVisible((v) => !v)} aria-label={visible ? "Hide password" : "Show password"}
          className="absolute inset-y-0 right-0 grid w-11 place-items-center text-ic-muted hover:text-ic-ink">
          {visible ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
        </button>
      </div>
      {meter && value && (
        <div className="grid gap-1" aria-live="polite">
          <div className="grid grid-cols-4 gap-1">
            {[1, 2, 3, 4].map((step) => (
              <span key={step} className={cn("h-1 rounded-full bg-ic-ink/10 transition-colors duration-300", score >= step && COLORS[score])} />
            ))}
          </div>
          <span className="text-xs font-normal text-ic-muted">
            {LABELS[score]}{value.length < MIN_PASSWORD && ` · ${MIN_PASSWORD - value.length} more character${MIN_PASSWORD - value.length === 1 ? "" : "s"}`}
          </span>
        </div>
      )}
    </div>
  )
}
