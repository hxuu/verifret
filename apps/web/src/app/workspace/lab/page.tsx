"use client"

import { PageHeader } from "../ui"
import { useWorkspace } from "../workspace"
import { PilotLab } from "../test-lab"

export default function LabPage() {
  const { token } = useWorkspace()
  return (
    <>
      <PageHeader eyebrow="Quality" title="Test lab" intro="Run the pilot's negative tests and sample journeys against your own workspace." />
      <PilotLab token={token} />
    </>
  )
}
