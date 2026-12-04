"use client"

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react"
import {
  Ban, CircleCheck, KeyRound, Loader2, MailPlus, MoreHorizontal, Pencil, RefreshCw, Search, ShieldCheck, ShieldOff,
  Trash2, UserPlus, Users,
} from "lucide-react"
import { toast } from "sonner"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter,
  AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Switch } from "@/components/ui/switch"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { MIN_PASSWORD } from "@/components/auth/password-field"
import { cn } from "@/lib/utils"
import { apiRoot, type AdminAccount } from "../client"
import { Empty, PageHeader, Panel, Stat, initials, ui } from "../ui"
import { useWorkspace } from "../workspace"

type Pending = { kind: "delete" | "suspend" | "reactivate" | "promote" | "demote" | "reset"; account: AdminAccount }

const fmt = (value: string | null) => value ? new Date(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "Never"

export default function AdminPage() {
  const { token } = useWorkspace()
  const [accounts, setAccounts] = useState<AdminAccount[]>()
  const [serviceKey, setServiceKey] = useState(true)
  const [error, setError] = useState("")
  const [query, setQuery] = useState("")
  const [role, setRole] = useState<"all" | "admin" | "reviewer">("all")
  const [status, setStatus] = useState<"all" | "active" | "suspended">("all")
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<AdminAccount | null>(null)
  const [pending, setPending] = useState<Pending | null>(null)
  const [loading, setLoading] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [list, capabilities] = await Promise.all([
        apiRoot<AdminAccount[]>(token, "/admin/accounts"),
        apiRoot<{ service_key: boolean }>(token, "/admin/capabilities"),
      ])
      setAccounts(list)
      setServiceKey(capabilities.service_key)
      setError("")
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setLoading(false)
    }
  }, [token])

  // Initial fetch; load() owns its own loading and error state.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { void load() }, [load])

  function upsert(account: AdminAccount) {
    setAccounts((current) => {
      const list = current ?? []
      return list.some((item) => item.user_id === account.user_id)
        ? list.map((item) => item.user_id === account.user_id ? account : item)
        : [account, ...list]
    })
  }

  async function update(account: AdminAccount, body: Partial<Pick<AdminAccount, "role" | "status" | "full_name" | "company">>, success: string) {
    const next = await apiRoot<AdminAccount>(token, `/admin/accounts/${account.user_id}`, { method: "PUT", body: JSON.stringify(body) })
    upsert(next)
    toast.success(success)
  }

  async function confirmPending() {
    if (!pending) return
    const { kind, account } = pending
    const who = account.full_name || account.email
    try {
      if (kind === "delete") {
        await apiRoot(token, `/admin/accounts/${account.user_id}`, { method: "DELETE" })
        setAccounts((current) => current?.filter((item) => item.user_id !== account.user_id))
        toast.success(`${who} deleted`)
      } else if (kind === "reset") {
        await apiRoot(token, `/admin/accounts/${account.user_id}/reset-password`, { method: "POST" })
        toast.success(`Password link sent to ${account.email}`)
      } else if (kind === "suspend") await update(account, { status: "suspended" }, `${who} suspended`)
      else if (kind === "reactivate") await update(account, { status: "active" }, `${who} reactivated`)
      else if (kind === "promote") await update(account, { role: "admin" }, `${who} is now an administrator`)
      else await update(account, { role: "reviewer" }, `${who} is now a reviewer`)
      setPending(null)
    } catch (failure) {
      toast.error((failure as Error).message)
    }
  }

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return (accounts ?? []).filter((item) => (role === "all" || item.role === role) && (status === "all" || item.status === status)
      && (!needle || `${item.full_name} ${item.email} ${item.company}`.toLowerCase().includes(needle)))
  }, [accounts, query, role, status])

  const counts = {
    total: accounts?.length ?? 0,
    admins: accounts?.filter((item) => item.role === "admin" && item.status === "active").length ?? 0,
    suspended: accounts?.filter((item) => item.status === "suspended").length ?? 0,
    files: accounts?.reduce((sum, item) => sum + item.operations, 0) ?? 0,
  }

  return (
    <>
      <PageHeader eyebrow="Administration" title="Accounts & access"
        intro="Invite reviewers, promote administrators, pause access and clean up empty accounts. Every workspace stays private to its owner."
        actions={<>
          <button type="button" className={ui.secondary} onClick={() => void load()} disabled={loading}>
            <RefreshCw className={cn("size-4", loading && "animate-spin")} />Refresh
          </button>
          <button type="button" className={ui.primary} onClick={() => setCreating(true)} disabled={!serviceKey}
            title={serviceKey ? undefined : "Set IC_SUPABASE_SERVICE_ROLE_KEY on the API"}>
            <UserPlus className="size-4" />Add account
          </button>
        </>} />

      {!serviceKey && (
        <div role="note" className="mb-6 rounded-[var(--radius)] border border-ic-ochre/30 bg-ic-ochre-wash px-4 py-3 text-sm text-ic-ochre-text">
          Invitations, password links and deletion need <code className="font-semibold">IC_SUPABASE_SERVICE_ROLE_KEY</code> on the API.
          Roles, profile edits and suspension already work without it.
        </div>
      )}
      {error && <div role="alert" className="mb-6 rounded-[var(--radius)] border border-ic-red/30 bg-ic-red-wash px-4 py-3 text-sm text-ic-red">{error}</div>}

      <div className="mb-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Accounts" value={counts.total} tone="ink" />
        <Stat label="Active admins" value={counts.admins} tone="violet" delay={0.05} />
        <Stat label="Suspended" value={counts.suspended} tone="ochre" delay={0.1} />
        <Stat label="Shipment files" value={counts.files} tone="blue" delay={0.15} note="Across all workspaces" />
      </div>

      <Panel delay={0.1}>
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <div className="relative min-w-56 flex-1">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-ic-muted" />
            <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search name, email or company"
              aria-label="Search accounts" className={cn(ui.input, "pl-9")} />
          </div>
          <select aria-label="Filter by role" value={role} onChange={(event) => setRole(event.target.value as typeof role)} className={cn(ui.input, "w-auto")}>
            <option value="all">All roles</option><option value="admin">Administrators</option><option value="reviewer">Reviewers</option>
          </select>
          <select aria-label="Filter by status" value={status} onChange={(event) => setStatus(event.target.value as typeof status)} className={cn(ui.input, "w-auto")}>
            <option value="all">Any status</option><option value="active">Active</option><option value="suspended">Suspended</option>
          </select>
        </div>

        {accounts === undefined ? (
          <p role="status" className="flex items-center gap-2 py-10 text-sm text-ic-muted"><Loader2 className="size-4 animate-spin" />Loading accounts…</p>
        ) : visible.length === 0 ? (
          <Empty icon={<Users className="size-5" />} title="No account matches">Change the search or the filters.</Empty>
        ) : (
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Account</TableHead>
                  <TableHead>Role</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Files</TableHead>
                  <TableHead className="text-right">Docs</TableHead>
                  <TableHead>Last sign-in</TableHead>
                  <TableHead className="w-10"><span className="sr-only">Actions</span></TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {visible.map((item) => (
                  <TableRow key={item.user_id} className={cn(item.status === "suspended" && "bg-ic-ochre-wash/40")}>
                    <TableCell>
                      <div className="flex items-center gap-3">
                        <Avatar className="size-9 rounded-md">
                          <AvatarFallback className={cn("rounded-md text-xs font-bold text-white", item.role === "admin" ? "bg-ic-violet" : "bg-ic-ink")}>
                            {initials(item.full_name, item.email)}
                          </AvatarFallback>
                        </Avatar>
                        <div className="min-w-0">
                          <p className="truncate font-semibold">{item.full_name || "—"}{item.is_self && <span className="ml-1.5 text-xs font-normal text-ic-muted">(you)</span>}</p>
                          <p className="truncate text-xs text-ic-muted">{item.email}{item.company && ` · ${item.company}`}</p>
                          {!item.email_confirmed && <p className="text-xs text-ic-ochre-text">Invitation pending</p>}
                        </div>
                      </div>
                    </TableCell>
                    <TableCell>
                      <span className={cn("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold",
                        item.role === "admin" ? "bg-ic-violet-wash text-ic-violet" : "bg-ic-tint text-ic-blue-text")}>
                        {item.role === "admin" ? <ShieldCheck className="size-3" /> : null}{item.role === "admin" ? "Admin" : "Reviewer"}
                      </span>
                    </TableCell>
                    <TableCell>
                      <span className={cn("inline-flex items-center gap-1 text-xs font-semibold", item.status === "active" ? "text-ic-blue-text" : "text-ic-ochre-text")}>
                        <span className={cn("size-1.5 rounded-full", item.status === "active" ? "bg-ic-blue" : "bg-ic-ochre")} />
                        {item.status === "active" ? "Active" : "Suspended"}
                      </span>
                    </TableCell>
                    <TableCell className="text-right tabular-nums">{item.operations}</TableCell>
                    <TableCell className="text-right tabular-nums">{item.documents}</TableCell>
                    <TableCell className="text-xs text-ic-muted">{fmt(item.last_sign_in_at)}</TableCell>
                    <TableCell>
                      <DropdownMenu>
                        <DropdownMenuTrigger render={<button type="button" className={ui.ghost} aria-label={`Actions for ${item.email}`} />}>
                          <MoreHorizontal className="size-4" />
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end" className="min-w-52">
                          <DropdownMenuItem onClick={() => setEditing(item)}><Pencil />Edit profile</DropdownMenuItem>
                          {!item.is_self && (item.role === "admin"
                            ? <DropdownMenuItem onClick={() => setPending({ kind: "demote", account: item })}><ShieldOff />Make reviewer</DropdownMenuItem>
                            : <DropdownMenuItem onClick={() => setPending({ kind: "promote", account: item })}><ShieldCheck />Make administrator</DropdownMenuItem>)}
                          {!item.is_self && (item.status === "active"
                            ? <DropdownMenuItem onClick={() => setPending({ kind: "suspend", account: item })}><Ban />Suspend access</DropdownMenuItem>
                            : <DropdownMenuItem onClick={() => setPending({ kind: "reactivate", account: item })}><CircleCheck />Reactivate</DropdownMenuItem>)}
                          <DropdownMenuItem disabled={!serviceKey} onClick={() => setPending({ kind: "reset", account: item })}><KeyRound />Send password link</DropdownMenuItem>
                          {!item.is_self && <>
                            <DropdownMenuSeparator />
                            <DropdownMenuItem variant="destructive" disabled={!serviceKey || item.operations > 0}
                              onClick={() => setPending({ kind: "delete", account: item })}><Trash2 />
                              {item.operations > 0 ? "Delete (has files)" : "Delete account"}
                            </DropdownMenuItem>
                          </>}
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </Panel>

      <CreateDialog open={creating} onClose={() => setCreating(false)} onCreated={(account) => { upsert(account); setCreating(false) }} />
      <EditDialog account={editing} onClose={() => setEditing(null)}
        onSave={async (body) => { if (editing) { await update(editing, body, "Profile updated"); setEditing(null) } }} />
      <PendingDialog pending={pending} onCancel={() => setPending(null)} onConfirm={confirmPending} />
    </>
  )
}

const COPY: Record<Pending["kind"], { title: string; action: string; danger?: boolean; body: (a: AdminAccount) => string }> = {
  delete: { title: "Delete this account?", action: "Delete permanently", danger: true, body: (a) => `${a.email} loses access and its empty workspace is removed. This cannot be undone.` },
  suspend: { title: "Suspend access?", action: "Suspend", danger: true, body: (a) => `${a.email} is signed out and cannot use the workspace until reactivated. Files are kept.` },
  reactivate: { title: "Reactivate this account?", action: "Reactivate", body: (a) => `${a.email} can sign in and use the workspace again.` },
  promote: { title: "Make administrator?", action: "Make administrator", body: (a) => `${a.email} will manage every account, including yours.` },
  demote: { title: "Remove administrator rights?", action: "Make reviewer", danger: true, body: (a) => `${a.email} keeps their workspace but loses account management.` },
  reset: { title: "Send a password link?", action: "Send link", body: (a) => `${a.email} receives an email to choose a new password.` },
}

function PendingDialog({ pending, onCancel, onConfirm }: { pending: Pending | null; onCancel: () => void; onConfirm: () => Promise<void> }) {
  const [busy, setBusy] = useState(false)
  const copy = pending ? COPY[pending.kind] : null
  return (
    <AlertDialog open={!!pending} onOpenChange={(open) => { if (!open && !busy) onCancel() }}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{copy?.title}</AlertDialogTitle>
          <AlertDialogDescription>{pending && copy?.body(pending.account)}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={busy}>Cancel</AlertDialogCancel>
          <AlertDialogAction disabled={busy} className={copy?.danger ? "bg-ic-red text-white hover:bg-ic-red/85" : "bg-ic-ink text-white"}
            onClick={async () => { setBusy(true); try { await onConfirm() } finally { setBusy(false) } }}>
            {busy && <Loader2 className="size-4 animate-spin" />}{copy?.action}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

function CreateDialog({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: (account: AdminAccount) => void }) {
  const { token } = useWorkspace()
  const [withPassword, setWithPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const password = String(data.get("password") ?? "")
    if (withPassword && password.length < MIN_PASSWORD) return setError(`Use at least ${MIN_PASSWORD} characters for the password.`)
    setBusy(true)
    setError("")
    try {
      const account = await apiRoot<AdminAccount>(token, "/admin/accounts", {
        method: "POST",
        body: JSON.stringify({
          email: String(data.get("email")).trim().toLowerCase(),
          full_name: String(data.get("full_name") ?? "").trim(),
          company: String(data.get("company") ?? "").trim(),
          role: data.get("role"),
          password: withPassword ? password : null,
        }),
      })
      toast.success(withPassword ? "Account created" : "Invitation sent", { description: account.email })
      onCreated(account)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={(next) => { if (!next) { setError(""); onClose() } }}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Add an account</DialogTitle>
          <DialogDescription>Send an invitation email, or create the account directly with a password you share securely.</DialogDescription>
        </DialogHeader>
        <form id="create-account" onSubmit={submit} className="grid gap-3">
          <label className="grid gap-1.5 text-sm font-medium">Email
            <input name="email" type="email" required className={ui.input} placeholder="reviewer@company.dz" />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="grid gap-1.5 text-sm font-medium">Full name<input name="full_name" maxLength={120} className={ui.input} /></label>
            <label className="grid gap-1.5 text-sm font-medium">Company<input name="company" maxLength={160} className={ui.input} /></label>
          </div>
          <label className="grid gap-1.5 text-sm font-medium">Role
            <select name="role" defaultValue="reviewer" className={ui.input}>
              <option value="reviewer">Reviewer</option><option value="admin">Administrator</option>
            </select>
          </label>
          <label className="flex items-center justify-between gap-3 rounded-[var(--radius)] border border-border px-3 py-2.5 text-sm">
            <span><span className="font-medium">Set a password now</span><span className="block text-xs text-ic-muted">Skips the invitation email. The email is marked confirmed.</span></span>
            <Switch checked={withPassword} onCheckedChange={setWithPassword} />
          </label>
          {withPassword && (
            <label className="grid gap-1.5 text-sm font-medium">Temporary password
              <input name="password" type="text" minLength={MIN_PASSWORD} maxLength={72} required autoComplete="off" className={cn(ui.input, "font-mono")} />
            </label>
          )}
          {error && <p role="alert" className="text-sm text-ic-red">{error}</p>}
        </form>
        <DialogFooter>
          <button type="button" className={ui.secondary} onClick={onClose}>Cancel</button>
          <button type="submit" form="create-account" className={ui.primary} disabled={busy}>
            {busy ? <Loader2 className="size-4 animate-spin" /> : withPassword ? <UserPlus className="size-4" /> : <MailPlus className="size-4" />}
            {withPassword ? "Create account" : "Send invitation"}
          </button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function EditDialog({ account, onClose, onSave }: {
  account: AdminAccount | null; onClose: () => void; onSave: (body: { full_name: string; company: string }) => Promise<void>
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setError("")
    try {
      await onSave({ full_name: String(data.get("full_name") ?? "").trim(), company: String(data.get("company") ?? "").trim() })
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Dialog open={!!account} onOpenChange={(next) => { if (!next) { setError(""); onClose() } }}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Edit profile</DialogTitle>
          <DialogDescription>{account?.email}</DialogDescription>
        </DialogHeader>
        {account && (
          <form id="edit-account" onSubmit={submit} className="grid gap-3">
            <label className="grid gap-1.5 text-sm font-medium">Full name<input name="full_name" maxLength={120} defaultValue={account.full_name} className={ui.input} /></label>
            <label className="grid gap-1.5 text-sm font-medium">Company<input name="company" maxLength={160} defaultValue={account.company} className={ui.input} /></label>
            {error && <p role="alert" className="text-sm text-ic-red">{error}</p>}
          </form>
        )}
        <DialogFooter>
          <button type="button" className={ui.secondary} onClick={onClose}>Cancel</button>
          <button type="submit" form="edit-account" className={ui.primary} disabled={busy}>{busy && <Loader2 className="size-4 animate-spin" />}Save</button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
