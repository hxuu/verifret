"use client"

import { createContext, useContext, useEffect } from "react"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { AnimatePresence, motion } from "motion/react"
import {
  ArrowLeft, Bot, ChevronsUpDown, EyeOff, FlaskConical, FolderOpen, Loader2, LogOut, RefreshCw, ShieldAlert,
  ShieldCheck, UserRound, Users,
} from "lucide-react"
import {
  Sidebar, SidebarContent, SidebarFooter, SidebarGroup, SidebarGroupContent, SidebarGroupLabel, SidebarHeader,
  SidebarInset, SidebarMenu, SidebarMenuButton, SidebarMenuItem, SidebarProvider, SidebarTrigger,
} from "@/components/ui/sidebar"
import { Separator } from "@/components/ui/separator"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Skeleton } from "@/components/ui/skeleton"
import { AuthShell, FormAlert, primaryButton } from "@/components/auth/auth-shell"
import { useAuth } from "@/components/auth/auth-provider"
import type { Account } from "./client"
import { initials, ui } from "./ui"

type WorkspaceContext = { token: string; account: Account }
const Context = createContext<WorkspaceContext | null>(null)

export function useWorkspace() {
  const value = useContext(Context)
  if (!value) throw new Error("useWorkspace must be used inside the workspace")
  return value
}

const NAV = [
  { href: "/workspace", label: "Shipment desk", icon: FolderOpen },
  { href: "/workspace/sensitive-terms", label: "Sensitive terms", icon: EyeOff },
  { href: "/workspace/ai", label: "AI reader", icon: Bot },
  { href: "/workspace/lab", label: "Test lab", icon: FlaskConical },
]

function isInvitationLink() {
  const fragment = new URLSearchParams(window.location.hash.slice(1))
  const query = new URLSearchParams(window.location.search)
  return [fragment.get("type"), query.get("type")].some((type) => type === "invite" || type === "recovery" || type === "signup")
}

export function WorkspaceShell({ children }: { children: React.ReactNode }) {
  const { status, session, account, accountProblem, refreshAccount, signOut } = useAuth()
  const router = useRouter()
  const path = usePathname()

  useEffect(() => {
    // Invitation emails sent before the accounts release still point at /workspace.
    if (isInvitationLink()) {
      router.replace(`/auth/callback${window.location.search}${window.location.hash}`)
      return
    }
    if (status === "signed-out") router.replace(`/login?next=${encodeURIComponent(path)}`)
  }, [path, router, status])

  if (status === "unconfigured") {
    return (
      <AuthShell eyebrow="Configuration" title="Sign-in is not configured." stamp="bloque"
        intro="Set NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY and NEXT_PUBLIC_VERIFRET_API_URL in apps/web/.env.local, then restart the web app.">
        <Link href="/" className={primaryButton}>Back to the site</Link>
      </AuthShell>
    )
  }

  if (session && accountProblem) {
    const suspended = accountProblem.kind === "suspended"
    return (
      <AuthShell eyebrow={suspended ? "Access paused" : "Workspace unavailable"} stamp="bloque"
        title={suspended ? "This account is suspended." : accountProblem.kind === "unreachable" ? "We cannot reach the API." : "Your workspace is not ready."}
        intro={suspended ? "An administrator paused your access. Your files are kept. Contact your administrator to restore it." : accountProblem.message}>
        <div className="grid gap-3">
          {!suspended && <button type="button" className={primaryButton} onClick={() => void refreshAccount()}><RefreshCw className="size-4" />Try again</button>}
          <button type="button" className={ui.secondary + " h-11"} onClick={() => void signOut().then(() => router.replace("/login?notice=signed-out"))}>
            <LogOut className="size-4" />Sign out
          </button>
        </div>
      </AuthShell>
    )
  }

  if (!session || !account) {
    return (
      <div className="grid min-h-svh place-items-center bg-ic-paper" role="status">
        <div className="grid w-72 gap-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/brand/logo-horizontal.svg" alt="Import Control" className="mx-auto mb-3 h-9 w-auto" />
          <Skeleton className="h-3 w-full" /><Skeleton className="h-3 w-4/5" /><Skeleton className="h-3 w-2/3" />
          <p className="mt-2 flex items-center justify-center gap-2 text-sm text-ic-muted"><Loader2 className="size-4 animate-spin" />Opening your workspace…</p>
        </div>
      </div>
    )
  }

  const adminOnly = path.startsWith("/workspace/admin") && !account.admin_tools
  const current = [...NAV, { href: "/workspace/account", label: "Account" }, { href: "/workspace/admin", label: "Accounts & access" }]
    .filter((item) => item.href === "/workspace" ? path === "/workspace" : path.startsWith(item.href))[0]

  return (
    <Context.Provider value={{ token: session.access_token, account }}>
      <div className="bg-ic-violet px-4 py-1.5 text-center text-xs text-white" role="note">
        Private synthetic pilot. Use synthetic documents only. PDF, XLSX, JPEG, and PNG files up to 10 MiB are supported.
      </div>
      <SidebarProvider>
        <WorkspaceSidebar account={account} path={path} onSignOut={async () => { await signOut(); router.replace("/login?notice=signed-out") }} />
        <SidebarInset className="bg-ic-paper">
          <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-border bg-ic-paper/90 px-4 backdrop-blur md:px-8">
            <SidebarTrigger />
            <Separator orientation="vertical" className="h-5" />
            <p className="truncate text-sm text-ic-muted">
              {account.company || "My workspace"} <span className="text-ic-ink/30">/</span> <span className="font-semibold text-ic-ink">{current?.label ?? "Workspace"}</span>
            </p>
            <div className="ml-auto flex items-center gap-2">
              {account.assurance === "aal2" && <span className="hidden items-center gap-1 rounded-full bg-ic-tint px-2.5 py-1 text-xs font-semibold text-ic-blue-text sm:flex"><ShieldCheck className="size-3.5" />MFA verified</span>}
              {account.role === "admin" && <span className="rounded-full bg-ic-violet-wash px-2.5 py-1 text-xs font-semibold text-ic-violet">Admin</span>}
            </div>
          </header>
          <AnimatePresence mode="wait">
            <motion.div key={path} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.22, ease: "easeOut" }} className="mx-auto w-full max-w-[1280px] px-4 py-8 md:px-8">
              {adminOnly ? (
                <div className="grid max-w-lg gap-4">
                  <ShieldAlert className="size-10 text-ic-red" />
                  <h1 className="font-semi text-2xl font-bold">Administrators only</h1>
                  <FormAlert>Your account does not have access to account management.</FormAlert>
                  <Link href="/workspace" className={ui.primary + " justify-self-start"}>Back to the desk</Link>
                </div>
              ) : children}
            </motion.div>
          </AnimatePresence>
        </SidebarInset>
      </SidebarProvider>
    </Context.Provider>
  )
}

function WorkspaceSidebar({ account, path, onSignOut }: { account: Account; path: string; onSignOut: () => Promise<void> }) {
  const active = (href: string) => href === "/workspace" ? path === "/workspace" : path.startsWith(href)
  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="px-3 pt-4 pb-2">
        <Link href="/" className="flex items-center" aria-label="Back to the site">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/brand/logo-horizontal-on-ink.svg" alt="Import Control" className="h-8 w-auto group-data-[collapsible=icon]:hidden" />
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/brand/mark-white.svg" alt="Import Control" className="hidden w-8 group-data-[collapsible=icon]:block" />
        </Link>
      </SidebarHeader>
      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel className="text-ic-violet-light">Verification</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {NAV.map((item) => (
                <SidebarMenuItem key={item.href}>
                  <SidebarMenuButton isActive={active(item.href)} tooltip={item.label} render={<Link href={item.href} />}>
                    <item.icon /><span>{item.label}</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
        <SidebarGroup>
          <SidebarGroupLabel className="text-ic-violet-light">Account</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              <SidebarMenuItem>
                <SidebarMenuButton isActive={active("/workspace/account")} tooltip="My account" render={<Link href="/workspace/account" />}>
                  <UserRound /><span>My account</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
              {account.admin_tools && (
                <SidebarMenuItem>
                  <SidebarMenuButton isActive={active("/workspace/admin")} tooltip="Accounts & access" render={<Link href="/workspace/admin" />}>
                    <Users /><span>Accounts & access</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              )}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>
      <SidebarFooter>
        <SidebarMenu>
          <SidebarMenuItem>
            <DropdownMenu>
              <DropdownMenuTrigger render={<SidebarMenuButton size="lg" tooltip={account.email} className="data-popup-open:bg-sidebar-accent" />}>
                <Avatar className="size-8 rounded-md">
                  <AvatarFallback className="rounded-md bg-ic-violet text-xs font-bold text-white">{initials(account.full_name, account.email)}</AvatarFallback>
                </Avatar>
                <span className="grid flex-1 text-left text-sm leading-tight">
                  <span className="truncate font-semibold">{account.full_name || account.email.split("@")[0]}</span>
                  <span className="truncate text-xs opacity-70">{account.email}</span>
                </span>
                <ChevronsUpDown className="ml-auto size-4" />
              </DropdownMenuTrigger>
              <DropdownMenuContent side="top" align="start" className="min-w-56">
                <DropdownMenuGroup>
                  <DropdownMenuLabel className="truncate">{account.email}</DropdownMenuLabel>
                </DropdownMenuGroup>
                <DropdownMenuSeparator />
                <DropdownMenuItem render={<Link href="/workspace/account" />}><UserRound />My account</DropdownMenuItem>
                <DropdownMenuItem render={<Link href="/" />}><ArrowLeft />Back to the site</DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem variant="destructive" onClick={() => void onSignOut()}><LogOut />Sign out</DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  )
}
