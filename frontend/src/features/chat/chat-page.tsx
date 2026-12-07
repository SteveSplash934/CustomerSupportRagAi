import { ChatPanel } from "@/features/chat/components/chat-panel"
import { ConversationList } from "@/features/chat/components/conversation-list"
import { useChatSession } from "@/features/chat/hooks/use-chat-session"
import { useChatSessions } from "@/features/chat/hooks/use-chat-sessions"

export function ChatPage() {
  const chat = useChatSession()
  const conversations = useChatSessions()

  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(18rem,24rem)_minmax(0,1fr)] xl:items-start">
      <ConversationList
        sessions={conversations.sessions}
        activeSessionId={chat.session?.sessionId}
        loading={conversations.loading}
        error={conversations.error}
        onRefresh={() => void conversations.refresh()}
        onSelect={(sessionId) => void chat.activateSession(sessionId)}
      />
      <ChatPanel
        className="h-[min(48rem,calc(100svh-8rem))]"
        state={chat.state}
        initializing={chat.initializing}
        initializationError={chat.initializationError}
        onRetryInitialization={chat.retryInitialization}
        onReconnect={chat.reconnect}
        onNewSession={() => void chat.startNewSession()}
        onSend={chat.sendMessage}
      />
    </div>
  )
}
