import { lazy, Suspense } from "react"
import { useLocation } from "react-router-dom"

const ChatWidget = lazy(() =>
  import("@/features/chat/components/chat-widget").then((module) => ({
    default: module.ChatWidget,
  })),
)

export function GlobalChatWidget() {
  const location = useLocation()

  if (location.pathname === "/conversations") return null
  return (
    <Suspense fallback={null}>
      <ChatWidget />
    </Suspense>
  )
}
