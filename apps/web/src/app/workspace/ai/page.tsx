"use client"

import Link from "next/link"
import { EyeOff } from "lucide-react"
import { PageHeader } from "../ui"
import { useWorkspace } from "../workspace"
import { ExtractionSettings } from "../provider-settings"

export default function AiReaderPage() {
  const { token } = useWorkspace()
  return (
    <>
      <PageHeader eyebrow="Settings" title="AI reader" intro="Choose which model proposes fields. Every proposal is grounded against the document before you see it."
        actions={<Link href="/workspace/sensitive-terms" className="inline-flex h-10 items-center gap-2 rounded-[var(--radius)] border border-ic-ink/25 bg-white px-4 text-sm font-semibold hover:bg-ic-violet-wash"><EyeOff className="size-4" />Sensitive terms</Link>} />
      <ExtractionSettings token={token} />
    </>
  )
}
