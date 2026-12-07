import { MessageCircleMore, X } from "lucide-react"
import { useState } from "react"

import { Button } from "@/components/ui/button"
import { ChatPanel } from "@/features/chat/components/chat-panel"
import { useChatSession } from "@/features/chat/hooks/use-chat-session"

function OpenChatPanel({ onClose }: { onClose: () => void }) {
  const chat = useChatSession()

  return (
    <div
      className="bg-background fixed inset-0 z-40 sm:inset-auto sm:right-6 sm:bottom-24 sm:h-[min(46rem,calc(100svh-7rem))] sm:w-[26rem] sm:bg-transparent"
      role="dialog"
      aria-modal="true"
      aria-label="Customer support chat"
    >
      <ChatPanel
        className="h-full min-h-0 rounded-none sm:rounded-3xl"
        state={chat.state}
        initializing={chat.initializing}
        initializationError={chat.initializationError}
        onClose={onClose}
        onRetryInitialization={chat.retryInitialization}
        onReconnect={chat.reconnect}
        onNewSession={() => void chat.startNewSession()}
        onSend={chat.sendMessage}
      />
    </div>
  )
}

export function ChatWidget() {
  const [open, setOpen] = useState(false)

  return (
    <div className="fixed right-4 bottom-4 z-40 sm:right-6 sm:bottom-6">
      {open && <OpenChatPanel onClose={() => setOpen(false)} />}
      <Button
        type="button"
        size="lg"
        className="relative z-50 h-14 rounded-full px-5 shadow-lg"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        aria-label={
          open ? "Close customer support chat" : "Open customer support chat"
        }
      >
        {open ? (
          <X aria-hidden="true" />
        ) : (
          <MessageCircleMore aria-hidden="true" />
        )}
        <span className="hidden sm:inline">
          {open ? "Close" : "Chat with support"}
        </span>
      </Button>
    </div>
  )
}
