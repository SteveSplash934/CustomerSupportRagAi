import { Clock3, MessageSquareText, RefreshCw } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import type { ChatSessionSummary } from "@/features/chat/types/chat.types"
import { cn } from "@/lib/utils"

interface ConversationListProps {
  sessions: ChatSessionSummary[]
  activeSessionId?: string
  loading: boolean
  error: string | null
  onRefresh: () => void
  onSelect: (sessionId: string) => void
}

function formatTimestamp(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(value))
}

export function ConversationList({
  sessions,
  activeSessionId,
  loading,
  error,
  onRefresh,
  onSelect,
}: ConversationListProps) {
  return (
    <section className="bg-card overflow-hidden rounded-3xl border shadow-sm">
      <header className="flex items-center justify-between border-b px-5 py-4">
        <div>
          <h1 className="font-heading text-lg font-semibold">Conversations</h1>
          <p className="text-muted-foreground text-sm">
            Recent customer sessions
          </p>
        </div>
        <Button
          variant="ghost"
          size="icon"
          onClick={onRefresh}
          aria-label="Refresh conversations"
        >
          <RefreshCw aria-hidden="true" />
        </Button>
      </header>

      <div className="max-h-[calc(100svh-14rem)] space-y-2 overflow-y-auto p-3">
        {loading &&
          Array.from({ length: 4 }, (_, index) => (
            <Skeleton key={index} className="h-24 rounded-2xl" />
          ))}
        {error && (
          <div className="border-destructive/25 bg-destructive/5 text-destructive rounded-2xl border p-4 text-sm">
            {error}
          </div>
        )}
        {!loading && !error && sessions.length === 0 && (
          <div className="text-muted-foreground px-4 py-12 text-center text-sm">
            No conversations have been created yet.
          </div>
        )}
        {sessions.map((session) => (
          <button
            key={session.session_id}
            type="button"
            onClick={() => onSelect(session.session_id)}
            className={cn(
              "hover:bg-muted/60 focus-visible:ring-ring w-full rounded-2xl border p-4 text-left transition-colors focus-visible:ring-2 focus-visible:outline-none",
              activeSessionId === session.session_id &&
                "border-primary bg-primary/5",
            )}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="truncate text-sm font-medium">
                  {session.last_message}
                </p>
                <div className="text-muted-foreground mt-2 flex items-center gap-3 text-xs">
                  <span className="flex items-center gap-1">
                    <MessageSquareText className="size-3" aria-hidden="true" />
                    {session.message_count}
                  </span>
                  <span className="flex items-center gap-1">
                    <Clock3 className="size-3" aria-hidden="true" />
                    {formatTimestamp(session.updated_at)}
                  </span>
                </div>
              </div>
              <Badge variant="outline" className="shrink-0 capitalize">
                {session.status.replace("_", " ")}
              </Badge>
            </div>
          </button>
        ))}
      </div>
    </section>
  )
}
