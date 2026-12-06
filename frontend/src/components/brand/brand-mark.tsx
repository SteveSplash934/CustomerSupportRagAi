import { MessagesSquare } from "lucide-react"

import { cn } from "@/lib/utils"

interface BrandMarkProps {
  className?: string
  compact?: boolean
}

export function BrandMark({ className, compact = false }: BrandMarkProps) {
  return (
    <div className={cn("flex items-center gap-3", className)}>
      <div className="bg-primary text-primary-foreground flex size-10 items-center justify-center rounded-xl shadow-sm">
        <MessagesSquare className="size-5" aria-hidden="true" />
      </div>
      {!compact && (
        <div className="min-w-0">
          <p className="font-heading truncate text-sm font-semibold tracking-tight">
            Support Intelligence
          </p>
          <p className="text-muted-foreground truncate text-xs">
            Operations console
          </p>
        </div>
      )}
    </div>
  )
}
