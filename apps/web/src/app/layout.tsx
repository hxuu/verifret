import type { Metadata } from "next"
import localFont from "next/font/local"
import { Toaster } from "@/components/ui/sonner"
import { InkFilter } from "@/components/ink-filter"
import { AuthProvider } from "@/components/auth/auth-provider"
import "./globals.css"

const archivo = localFont({
  src: "../fonts/archivo-latin-wdth-normal.woff2",
  variable: "--font-archivo",
  weight: "100 900",
  display: "swap",
  declarations: [{ prop: "font-stretch", value: "62% 125%" }],
})

export const metadata: Metadata = {
  title: "Import Control — votre dossier d'importation, accepté du premier coup",
  description:
    "Import Control vérifie proformas, factures, connaissements et relevés bancaires avant la banque et avant le port. Votre transitaire reste votre transitaire.",
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr" className={`${archivo.variable} h-full antialiased`}>
      <body className="min-h-full bg-background text-foreground">
        <InkFilter />
        <AuthProvider>{children}</AuthProvider>
        <Toaster position="bottom-center" />
      </body>
    </html>
  )
}
