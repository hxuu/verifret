"use client"

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react"
import type { Session } from "@supabase/supabase-js"
import { ApiError, apiRoot, authConfigured, browserAuth, type Account } from "@/app/workspace/client"

export type AuthStatus = "loading" | "unconfigured" | "signed-out" | "signed-in"
export type AccountProblem = "suspended" | "no-workspace" | "unreachable" | "other"

type AuthState = {
  status: AuthStatus
  session: Session | null
  account?: Account
  accountProblem?: { kind: AccountProblem; message: string }
  refreshAccount: () => Promise<void>
  setAccount: (account: Account) => void
  signOut: () => Promise<void>
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<Session | null | undefined>(authConfigured ? undefined : null)
  const [account, setAccount] = useState<Account>()
  const [problem, setProblem] = useState<{ userId: string; kind: AccountProblem; message: string }>()

  useEffect(() => {
    const auth = browserAuth()
    if (!auth) return
    const { data } = auth.auth.onAuthStateChange((_event, current) => setSession(current))
    return () => data.subscription.unsubscribe()
  }, [])

  const token = session?.access_token
  const userId = session?.user.id

  const load = useCallback(async (accessToken: string, forUser: string, signal?: AbortSignal) => {
    try {
      const next = await apiRoot<Account>(accessToken, "/account", { signal })
      setAccount(next)
      setProblem(undefined)
    } catch (failure) {
      if ((failure as Error).name === "AbortError") return
      const error = failure as ApiError
      const kind: AccountProblem = error.status === 403 && /suspend/i.test(error.message) ? "suspended"
        : error.status === 403 ? "no-workspace"
          : error.status === 0 || error.status >= 500 ? "unreachable" : "other"
      setProblem({ userId: forUser, kind, message: error.message })
    }
  }, [])

  useEffect(() => {
    if (!token || !userId) return
    const controller = new AbortController()
    // load() only sets state after the request resolves.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load(token, userId, controller.signal)
    return () => controller.abort()
    // Reload when the user changes, not on every silent token refresh.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [userId, load])

  // Never show one user's account or error to another user after a switch.
  const currentAccount = account && account.user_id === userId ? account : undefined
  const accountProblem = problem && problem.userId === userId ? { kind: problem.kind, message: problem.message } : undefined

  const value = useMemo<AuthState>(() => ({
    status: !authConfigured ? "unconfigured" : session === undefined ? "loading" : session ? "signed-in" : "signed-out",
    session: session ?? null,
    account: currentAccount,
    accountProblem,
    refreshAccount: async () => { if (session) await load(session.access_token, session.user.id) },
    setAccount,
    signOut: async () => {
      await browserAuth()?.auth.signOut({ scope: "local" })
      setAccount(undefined)
    },
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [currentAccount, problem, userId, load, session])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error("useAuth must be used inside <AuthProvider>")
  return value
}

/** Only allow same-site relative redirects after sign-in. */
export function safeNext(value: string | null | undefined, fallback = "/workspace") {
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.startsWith("/\\")) return fallback
  return value
}

export function authErrorMessage(error: { message?: string; code?: string; status?: number } | null | undefined) {
  const message = error?.message ?? ""
  const code = error?.code ?? ""
  if (code === "invalid_credentials" || /invalid login credentials/i.test(message)) return "Wrong email or password."
  if (code === "email_not_confirmed" || /email not confirmed/i.test(message)) return "Confirm your email first. Check your inbox for the confirmation link."
  if (code === "user_banned" || /banned/i.test(message)) return "This account is suspended. Contact your administrator."
  if (code === "user_already_exists" || /already registered/i.test(message)) return "An account with this email already exists. Sign in or reset your password."
  if (code === "weak_password" || /password/i.test(message) && /(weak|short|least|characters)/i.test(message)) return "Choose a stronger password: at least 10 characters, mixing letters, numbers and symbols."
  if (code === "signup_disabled" || /signups not allowed/i.test(message)) return "Self-service sign-up is closed. Ask an administrator for an invitation."
  if (code === "over_email_send_rate_limit" || code === "over_request_rate_limit" || error?.status === 429) return "Too many attempts. Wait a minute and try again."
  if (code === "same_password") return "Choose a password different from your current one."
  if (code === "otp_expired" || /expired/i.test(message)) return "This link has expired or was already used. Request a new one."
  if (code === "email_address_invalid" || /invalid.*email/i.test(message)) return "Enter a valid email address."
  if (/fetch|network/i.test(message)) return "The sign-in service cannot be reached. Check your connection."
  return message || "Something went wrong. Try again."
}
