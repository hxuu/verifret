import type { Metadata } from "next"
import { Suspense } from "react"
import { ForgotForm } from "./forgot-form"

export const metadata: Metadata = { title: "Reset your password | Verifret", robots: { index: false } }

export default function ForgotPasswordPage() {
  return <Suspense><ForgotForm /></Suspense>
}
