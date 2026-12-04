"use client"

import { useState, type FormEvent } from "react"
import { useRouter } from "next/navigation"
import { KeyRound, Loader2, LogOut, Mail, Save, ShieldCheck, Trash2, UserRound } from "lucide-react"
import { toast } from "sonner"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { authErrorMessage, useAuth } from "@/components/auth/auth-provider"
import { MIN_PASSWORD, PasswordField } from "@/components/auth/password-field"
import { cn } from "@/lib/utils"
import { apiRoot, browserAuth, type Account } from "../client"
import { Confirm, PageHeader, Panel, initials, ui } from "../ui"
import { useWorkspace } from "../workspace"

export default function AccountPage() {
  const { account } = useWorkspace()
  return (
    <>
      <PageHeader eyebrow="Account" title="My account" intro="Your profile, sign-in details and session." />
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <div className="grid min-w-0 grid-cols-1 gap-6">
          <ProfileCard key={account.user_id + account.full_name + account.company} />
          <EmailCard />
        </div>
        <div className="grid min-w-0 grid-cols-1 gap-6">
          <PasswordCard />
          <SessionCard />
          <DangerCard />
        </div>
      </div>
    </>
  )
}

function ProfileCard() {
  const { token, account } = useWorkspace()
  const { setAccount } = useAuth()
  const [form, setForm] = useState({ full_name: account.full_name, company: account.company })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const dirty = form.full_name.trim() !== account.full_name || form.company.trim() !== account.company

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError("")
    try {
      const next = await apiRoot<Account>(token, "/account", {
        method: "PUT", body: JSON.stringify({ full_name: form.full_name.trim(), company: form.company.trim() }),
      })
      setAccount(next)
      toast.success("Profile saved")
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Panel title="Profile" description="Shown to administrators and on your workspace.">
      <div className="mb-5 flex items-center gap-4">
        <Avatar className="size-14 rounded-[var(--radius)]">
          <AvatarFallback className="rounded-[var(--radius)] bg-ic-ink text-lg font-bold text-white">{initials(form.full_name, account.email)}</AvatarFallback>
        </Avatar>
        <div className="min-w-0">
          <p className="truncate font-semibold">{account.full_name || "No name yet"}</p>
          <p className="truncate text-sm text-ic-muted">{account.email}</p>
          <div className="mt-1 flex flex-wrap gap-1.5 text-xs">
            <span className={cn("rounded-full px-2 py-0.5 font-semibold", account.role === "admin" ? "bg-ic-violet-wash text-ic-violet" : "bg-ic-tint text-ic-blue-text")}>
              {account.role === "admin" ? "Administrator" : "Reviewer"}
            </span>
            {account.created_at && <span className="rounded-full bg-muted px-2 py-0.5 text-ic-muted">Since {new Date(account.created_at).toLocaleDateString()}</span>}
          </div>
        </div>
      </div>
      <form onSubmit={save} className="grid gap-3">
        <label className="grid gap-1.5 text-sm font-medium">Full name
          <input value={form.full_name} maxLength={120} onChange={(event) => setForm({ ...form, full_name: event.target.value })} className={ui.input} autoComplete="name" />
        </label>
        <label className="grid gap-1.5 text-sm font-medium">Company
          <input value={form.company} maxLength={160} onChange={(event) => setForm({ ...form, company: event.target.value })} className={ui.input} autoComplete="organization" />
        </label>
        {error && <p role="alert" className="text-sm text-ic-red">{error}</p>}
        <button type="submit" className={cn(ui.primary, "justify-self-start")} disabled={busy || !dirty}>
          {busy ? <Loader2 className="size-4 animate-spin" /> : <Save className="size-4" />}Save profile
        </button>
      </form>
    </Panel>
  )
}

function EmailCard() {
  const { account } = useWorkspace()
  const [email, setEmail] = useState("")
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string }>()

  async function change(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const next = email.trim().toLowerCase()
    if (next === account.email) return setMessage({ tone: "error", text: "That is already your email." })
    setBusy(true)
    setMessage(undefined)
    const { error } = await browserAuth()!.auth.updateUser({ email: next }, { emailRedirectTo: `${window.location.origin}/auth/callback?next=/workspace/account` })
    setBusy(false)
    if (error) return setMessage({ tone: "error", text: authErrorMessage(error) })
    setEmail("")
    setMessage({ tone: "ok", text: `Confirm the change from the links sent to ${account.email} and ${next}. Your email stays the same until then.` })
  }

  return (
    <Panel title="Email" description={<>Currently <strong className="text-ic-ink">{account.email}</strong></>} delay={0.1}>
      <form onSubmit={change} className="grid gap-3">
        <label className="grid gap-1.5 text-sm font-medium">New email
          <input type="email" required value={email} onChange={(event) => setEmail(event.target.value)} className={ui.input} autoComplete="email" />
        </label>
        {message && <p role={message.tone === "error" ? "alert" : "status"} className={cn("text-sm", message.tone === "error" ? "text-ic-red" : "text-ic-blue-text")}>{message.text}</p>}
        <button type="submit" className={cn(ui.secondary, "justify-self-start")} disabled={busy || !email}>
          {busy ? <Loader2 className="size-4 animate-spin" /> : <Mail className="size-4" />}Change email
        </button>
      </form>
    </Panel>
  )
}

function PasswordCard() {
  const { account } = useWorkspace()
  const [current, setCurrent] = useState("")
  const [next, setNext] = useState("")
  const [confirm, setConfirm] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  async function change(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (next.length < MIN_PASSWORD) return setError(`Use at least ${MIN_PASSWORD} characters.`)
    if (next !== confirm) return setError("The two new passwords do not match.")
    if (next === current) return setError("Choose a password different from your current one.")
    const auth = browserAuth()!
    setBusy(true)
    setError("")
    // Re-check the current password so an unattended session cannot change it.
    const check = await auth.auth.signInWithPassword({ email: account.email, password: current })
    if (check.error) {
      setBusy(false)
      return setError(check.error.code === "invalid_credentials" ? "Your current password is wrong." : authErrorMessage(check.error))
    }
    const { error } = await auth.auth.updateUser({ password: next })
    setBusy(false)
    if (error) return setError(authErrorMessage(error))
    setCurrent(""); setNext(""); setConfirm("")
    toast.success("Password changed")
  }

  return (
    <Panel title="Password" description="At least 10 characters." delay={0.05}>
      <form onSubmit={change} className="grid gap-3">
        <PasswordField name="current" label="Current password" autoComplete="current-password" value={current} onChange={setCurrent} />
        <PasswordField name="new" label="New password" autoComplete="new-password" value={next} onChange={setNext} meter />
        <PasswordField name="confirm" label="Confirm new password" autoComplete="new-password" value={confirm} onChange={setConfirm}
          hint={confirm && confirm !== next ? <span className="text-ic-red">Does not match</span> : undefined} />
        {error && <p role="alert" className="text-sm text-ic-red">{error}</p>}
        <button type="submit" className={cn(ui.primary, "justify-self-start")} disabled={busy || !current || !next}>
          {busy ? <Loader2 className="size-4 animate-spin" /> : <KeyRound className="size-4" />}Change password
        </button>
      </form>
    </Panel>
  )
}

function SessionCard() {
  const { account } = useWorkspace()
  const { signOut } = useAuth()
  const router = useRouter()
  return (
    <Panel title="Sessions" delay={0.1}>
      <div className="grid gap-3 text-sm">
        <p className="flex items-center gap-2">
          {account.assurance === "aal2"
            ? <><ShieldCheck className="size-4 text-ic-blue" />This session passed multi-factor authentication.</>
            : <><UserRound className="size-4 text-ic-muted" />Password session. You set up an authenticator when you first approve a report.</>}
        </p>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={ui.secondary} onClick={() => void signOut().then(() => router.replace("/login?notice=signed-out"))}>
            <LogOut className="size-4" />Sign out
          </button>
          <Confirm trigger={<><LogOut className="size-4" />Sign out everywhere</>} tone="primary" confirmLabel="Sign out everywhere"
            title="Sign out on every device?" description="All your sessions end, including this one."
            triggerClassName={ui.secondary}
            onConfirm={async () => {
              await browserAuth()?.auth.signOut({ scope: "global" })
              router.replace("/login?notice=signed-out")
            }} />
        </div>
      </div>
    </Panel>
  )
}

function DangerCard() {
  const { token, account } = useWorkspace()
  const { signOut } = useAuth()
  const router = useRouter()
  const [error, setError] = useState("")
  return (
    <Panel title="Delete account" delay={0.15} className="border-ic-red/30 shadow-[10px_12px_0_-6px_var(--ic-red-wash)]"
      description="Removes your sign-in and your empty workspace. Workspaces with shipment files are kept for the audit trail; ask an administrator to suspend them instead.">
      {error && <p role="alert" className="mb-3 text-sm text-ic-red">{error}</p>}
      <Confirm trigger={<><Trash2 className="size-4" />Delete my account</>} confirmLabel="Delete permanently"
        title="Delete your account?" description={`This permanently removes ${account.email}. It cannot be undone.`}
        triggerClassName={ui.danger}
        onConfirm={async () => {
          setError("")
          try {
            await apiRoot(token, "/account", { method: "DELETE" })
            await signOut()
            router.replace("/login?notice=signed-out")
          } catch (failure) {
            setError((failure as Error).message)
          }
        }} />
    </Panel>
  )
}
