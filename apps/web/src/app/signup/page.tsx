import type { Metadata } from "next"
import { Suspense } from "react"
import { SignupForm } from "./signup-form"

export const metadata: Metadata = { title: "Create an account | Verifret", robots: { index: false } }

export default function SignupPage() {
  return <Suspense><SignupForm /></Suspense>
}
