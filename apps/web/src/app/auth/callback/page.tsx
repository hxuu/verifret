import type { Metadata } from "next"
import { AuthCallback } from "./callback"

export const metadata: Metadata = { title: "Account | Verifret", robots: { index: false }, referrer: "no-referrer" }

export default function AuthCallbackPage() {
  return <AuthCallback />
}
