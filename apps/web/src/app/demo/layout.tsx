import type { Metadata } from "next"
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar"
import { Separator } from "@/components/ui/separator"
import { DemoSidebar } from "@/components/demo/sidebar"
import { DemoProvider } from "@/components/demo/store"
import { ResetButton } from "@/components/demo/reset"

export const metadata: Metadata = { title: "Démo — Import Control", robots: { index: false } }

export default function DemoLayout({ children }: { children: React.ReactNode }) {
  return (
    <DemoProvider>
      <div className="bg-ic-violet px-4 py-2 text-center text-sm text-white" role="note">
        Démonstration : toutes les données sont fictives. Aucun courriel, aucun fichier, aucune donnée ne quitte cette page.
      </div>
      <SidebarProvider>
        <DemoSidebar />
        <SidebarInset className="bg-ic-paper">
          <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-border bg-ic-paper/90 px-4 backdrop-blur md:px-8">
            <SidebarTrigger />
            <Separator orientation="vertical" className="h-5" />
            <p className="text-sm text-ic-muted">SARL Atlas Équipement <span className="text-ic-ink/30">/</span> <span className="font-semibold text-ic-ink">IMP-2026-0142</span></p>
            <div className="ml-auto"><ResetButton /></div>
          </header>
          <div className="mx-auto w-full max-w-[1200px] px-4 py-8 md:px-8">{children}</div>
        </SidebarInset>
      </SidebarProvider>
    </DemoProvider>
  )
}
