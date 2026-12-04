"use client"

import Link from "next/link"
import { buttonVariants } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import { useAuth } from "@/components/auth/auth-provider"

/** Landing header: "Connexion / Créer un compte" when signed out, "Mon espace" when signed in. */
export function AccountLinks() {
  const { status } = useAuth()
  if (status === "signed-in") {
    return <Link href="/workspace" className={cn(buttonVariants({ variant: "outline" }), "h-10 px-4 font-semibold")}>Mon espace</Link>
  }
  return (
    <>
      <Link href="/login" className="hidden text-[0.9375rem] font-semibold text-ic-ink hover:underline hover:underline-offset-4 sm:inline">Connexion</Link>
      <Link href="/signup" className={cn(buttonVariants({ variant: "outline" }), "h-10 px-4 font-semibold")}>Créer un compte</Link>
    </>
  )
}
