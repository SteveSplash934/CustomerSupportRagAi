import { useCallback, useEffect, useState } from "react"
import { z } from "zod"

import type { ChatSessionSummary } from "@/features/chat/types/chat.types"
import { chatService } from "@/services/chat.service"

const sessionIdSchema = z.uuid()

export function useChatSessions() {
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setError(null)
    try {
      const recentSessions = await chatService.listSessions()
      setSessions(
        recentSessions.filter(
          (session) =>
            session.message_count > 0 &&
            session.last_message &&
            sessionIdSchema.safeParse(session.session_id).success,
        ),
      )
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Conversations could not be loaded",
      )
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    // Synchronize the conversation workspace with the Gateway session index.
    // oxlint-disable-next-line react/set-state-in-effect
    void refresh()
  }, [refresh])

  return { sessions, loading, error, refresh }
}
