"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import { LayoutDashboard, Landmark, ScanSearch, Calculator, Plane, ArrowLeft } from "lucide-react"
import {
  Sidebar, SidebarContent, SidebarFooter, SidebarGroup, SidebarGroupContent, SidebarGroupLabel,
  SidebarHeader, SidebarMenu, SidebarMenuBadge, SidebarMenuButton, SidebarMenuItem,
} from "@/components/ui/sidebar"
import { useDemo } from "./store"

export function DemoSidebar() {
  const path = usePathname()
  const { d, s } = useDemo()
  const importer = [
    { href: "/demo", label: "Tableau de bord", icon: LayoutDashboard },
    { href: "/demo/bank", label: "1. Dossier bancaire", icon: Landmark, badge: d.dossierReady ? undefined : String(d.report.filter((r) => r.status === "warn" || r.status === "block").length) },
    { href: "/demo/audit", label: "2. Audit avant arrivée", icon: ScanSearch, badge: s.amendmentSent ? undefined : "3" },
    { href: "/demo/cost", label: "3. Coût de revient", icon: Calculator },
  ]
  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="px-3 pt-4 pb-2">
        <Link href="/" className="flex items-center" aria-label="Retour au site">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/brand/logo-horizontal-on-ink.svg" alt="Import Control" className="h-8 w-auto group-data-[collapsible=icon]:hidden" />
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/brand/mark-white.svg" alt="Import Control" className="hidden w-8 group-data-[collapsible=icon]:block" />
        </Link>
      </SidebarHeader>
      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel className="text-ic-violet-light">Importateur</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {importer.map((it) => (
                <SidebarMenuItem key={it.href}>
                  <SidebarMenuButton isActive={path === it.href} tooltip={it.label} render={<Link href={it.href} />}>
                    <it.icon /><span>{it.label}</span>
                  </SidebarMenuButton>
                  {it.badge && <SidebarMenuBadge className="bg-ic-ochre text-white">{it.badge}</SidebarMenuBadge>}
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
        <SidebarGroup>
          <SidebarGroupLabel className="text-ic-violet-light">Micro-importateur</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              <SidebarMenuItem>
                <SidebarMenuButton isActive={path === "/demo/micro"} tooltip="Voyage et plafonds" render={<Link href="/demo/micro" />}>
                  <Plane /><span>Voyage et plafonds</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>
      <SidebarFooter>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton tooltip="Retour au site" render={<Link href="/" />}><ArrowLeft /><span>Retour au site</span></SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  )
}
