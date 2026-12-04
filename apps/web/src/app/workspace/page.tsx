import type { Metadata } from "next"
import { Workspace } from "./workspace"

export const metadata: Metadata = {
  title: "Verification workspace | Verifret",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
}

export default function WorkspacePage() {
  return <Workspace />
}
