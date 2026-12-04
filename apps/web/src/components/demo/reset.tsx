"use client"

import { RotateCcw } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { useDemo } from "./store"

export function ResetButton() {
  const { dispatch } = useDemo()
  return (
    <Button variant="ghost" size="sm" onClick={() => { dispatch({ type: "reset" }); toast("Démo remise à zéro.") }}>
      <RotateCcw /> Recommencer
    </Button>
  )
}
