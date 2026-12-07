import {
  CircleAlert,
  LoaderCircle,
  MessageCircleMore,
  MoreHorizontal,
  RefreshCw,
  RotateCcw,
  Wifi,
  WifiOff,
  X,
} from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Skeleton } from "@/components/ui/skeleton"
import { ChatComposer } from "@/features/chat/components/chat-composer"
import { ChatMessage } from "@/features/chat/components/chat-message"
import type { ChatState } from "@/features/chat/state/chat-reducer"
import { cn } from "@/lib/utils"

interface ChatPanelProps {
  className?: string
  state: ChatState
  initializing: boolean
  initializationError: string | null
  onRetryInitialization: () => void
  onReconnect: () => void
  onNewSession: () => void
  onSend: (content: string) => boolean
  onClose?: () => void
}

export function ChatPanel({
  state,
  initializing,
  initializationError,
  onRetryInitialization,
  onReconnect,
  onNewSession,
  onSend,
  onClose,
  className,
}: ChatPanelProps) {
  const bottomRef = useRef<HTMLDivElement>(null)
  const scrollRef = useRef<HTMLDivElement>(null)
  const followingLatestRef = useRef(true)
  const [showJumpToLatest, setShowJumpToLatest] = useState(false)
  const connected = state.connectionStatus === "connected"

  useEffect(() => {
    if (followingLatestRef.current) {
      bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" })
      setShowJumpToLatest(false)
    } else {
      setShowJumpToLatest(true)
    }
  }, [state.messages, state.activity])

  const handleScroll = () => {
    const element = scrollRef.current
    if (!element) return
    const nearBottom =
      element.scrollHeight - element.scrollTop - element.clientHeight < 80
    followingLatestRef.current = nearBottom
    if (nearBottom) setShowJumpToLatest(false)
  }

  const jumpToLatest = () => {
    followingLatestRef.current = true
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" })
    setShowJumpToLatest(false)
  }

  return (
    <section
      className={cn(
        "bg-background shadow-primary/5 flex h-[min(46rem,calc(100svh-9rem))] min-h-[32rem] flex-col overflow-hidden rounded-3xl border shadow-xl",
        className,
      )}
    >
      <header className="bg-card flex items-center justify-between gap-3 border-b px-4 py-3 sm:px-5">
        <div className="flex min-w-0 items-center gap-3">
          <div className="bg-primary text-primary-foreground flex size-10 shrink-0 items-center justify-center rounded-xl">
            <MessageCircleMore aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <h1 className="font-heading truncate font-semibold">
              Customer support
            </h1>
            <div
              className="text-muted-foreground flex items-center gap-1.5 text-xs"
              aria-live="polite"
            >
              {connected ? (
                <Wifi className="size-3" aria-hidden="true" />
              ) : (
                <WifiOff className="size-3" aria-hidden="true" />
              )}
              <span className="capitalize">{state.connectionStatus}</span>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-1">
          <DropdownMenu>
            <DropdownMenuTrigger
              render={
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label="Conversation options"
                />
              }
            >
              <MoreHorizontal aria-hidden="true" />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onClick={onNewSession}>
                <RotateCcw aria-hidden="true" />
                Start new conversation
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
          {onClose && (
            <Button
              variant="ghost"
              size="icon"
              onClick={onClose}
              aria-label="Close chat"
            >
              <X aria-hidden="true" />
            </Button>
          )}
        </div>
      </header>

      <div
        ref={scrollRef}
        className="relative min-h-0 flex-1 overflow-y-auto"
        onScroll={handleScroll}
      >
        <div
          className="space-y-5 p-4 sm:p-6"
          aria-live="polite"
          aria-relevant="additions text"
        >
          {initializing && (
            <div className="space-y-3">
              <Skeleton className="h-20 w-4/5 rounded-2xl" />
              <Skeleton className="ml-auto h-14 w-3/5 rounded-2xl" />
            </div>
          )}

          {initializationError && (
            <div className="grid place-items-center gap-4 py-16 text-center">
              <CircleAlert
                className="text-destructive size-8"
                aria-hidden="true"
              />
              <div>
                <p className="font-medium">Chat could not be started</p>
                <p className="text-muted-foreground mt-1 max-w-sm text-sm">
                  {initializationError}
                </p>
              </div>
              <Button variant="outline" onClick={onRetryInitialization}>
                <RefreshCw aria-hidden="true" />
                Try again
              </Button>
            </div>
          )}

          {!initializing &&
            !initializationError &&
            state.messages.length === 0 && (
              <div className="mx-auto max-w-md py-10 text-center sm:py-16">
                <div className="bg-primary/10 text-primary mx-auto flex size-14 items-center justify-center rounded-2xl">
                  <MessageCircleMore className="size-7" aria-hidden="true" />
                </div>
                <h2 className="font-heading mt-5 text-xl font-semibold">
                  How can we help?
                </h2>
                <p className="text-muted-foreground mt-2 text-sm leading-6">
                  Ask a question about the indexed support documentation.
                  Responses are grounded in the knowledge base.
                </p>
              </div>
            )}

          {state.messages.map((message) => (
            <ChatMessage key={message.id} message={message} />
          ))}

          {state.activity && (
            <div
              className="text-muted-foreground flex items-center gap-2 text-sm"
              role="status"
            >
              <LoaderCircle
                className="size-4 animate-spin"
                aria-hidden="true"
              />
              {state.activity}
            </div>
          )}

          {state.error && (
            <div
              className="border-destructive/25 bg-destructive/5 text-destructive flex items-start gap-2 rounded-xl border p-3 text-sm"
              role="alert"
            >
              <CircleAlert
                className="mt-0.5 size-4 shrink-0"
                aria-hidden="true"
              />
              {state.error}
            </div>
          )}

          {(state.connectionStatus === "failed" ||
            state.connectionStatus === "disconnected") &&
            !initializationError && (
              <Button variant="outline" size="sm" onClick={onReconnect}>
                <RefreshCw aria-hidden="true" />
                Reconnect
              </Button>
            )}
          <div ref={bottomRef} />
        </div>
        {showJumpToLatest && (
          <Button
            type="button"
            size="sm"
            variant="secondary"
            className="sticky bottom-3 left-1/2 -translate-x-1/2 rounded-full shadow-md"
            onClick={jumpToLatest}
          >
            Jump to latest
          </Button>
        )}
      </div>

      <ChatComposer
        connected={connected}
        disabled={initializing || Boolean(initializationError)}
        onSend={onSend}
      />
    </section>
  )
}
