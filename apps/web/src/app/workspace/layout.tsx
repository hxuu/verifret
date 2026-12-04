import type { Metadata } from "next"
import { WorkspaceShell } from "./workspace"

export const metadata: Metadata = {
  title: "Verification workspace | Verifret",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
}

export default function WorkspaceLayout({ children }: { children: React.ReactNode }) {
  return <WorkspaceShell>{children}</WorkspaceShell>
}
