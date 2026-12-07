import { Bot, CircleAlert, UserRound } from "lucide-react"

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { MarkdownMessage } from "@/features/chat/components/markdown-message"
import type { ChatMessage as ChatMessageModel } from "@/features/chat/types/chat.types"
import { cn } from "@/lib/utils"

export function ChatMessage({ message }: { message: ChatMessageModel }) {
  if (message.role === "system") {
    return (
      <Alert
        className="border-amber-300 bg-amber-50 text-amber-950"
        role="status"
      >
        <CircleAlert aria-hidden="true" />
        <AlertTitle>Support handoff</AlertTitle>
        <AlertDescription className="text-amber-900">
          {message.content}
        </AlertDescription>
      </Alert>
    )
  }

  const isUser = message.role === "user"
  return (
    <article
      className={cn("flex gap-3", isUser && "flex-row-reverse")}
      aria-label={`${isUser ? "You" : "Support assistant"} said`}
    >
      <div
        className={cn(
          "mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-full",
          isUser
            ? "bg-primary text-primary-foreground"
            : "bg-muted text-foreground",
        )}
      >
        {isUser ? <UserRound aria-hidden="true" /> : <Bot aria-hidden="true" />}
      </div>
      <div
        className={cn(
          "max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-6 shadow-xs",
          isUser
            ? "bg-primary text-primary-foreground rounded-tr-md"
            : "bg-card rounded-tl-md border",
          message.state === "failed" && "border-destructive/50 opacity-75",
        )}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap">{message.content}</p>
        ) : (
          <MarkdownMessage content={message.content} />
        )}
        {message.state === "failed" && (
          <p className="text-destructive mt-2 text-xs">Message not delivered</p>
        )}
      </div>
    </article>
  )
}
