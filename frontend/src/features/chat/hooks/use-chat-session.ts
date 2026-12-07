import { useCallback, useEffect, useReducer, useState } from "react"

import type { ChatSocketEvent } from "@/features/chat/schemas/chat-event.schema"
import { useChatSocket } from "@/features/chat/hooks/use-chat-socket"
import {
  chatReducer,
  initialChatState,
} from "@/features/chat/state/chat-reducer"
import {
  clearStoredSession,
  readStoredSessionId,
  storeSessionId,
} from "@/features/chat/state/chat-storage"
import type { ChatSession } from "@/features/chat/types/chat.types"
import { chatService } from "@/services/chat.service"

function sessionPath(sessionId: string): string {
  return `/ws/v1/chat/${encodeURIComponent(sessionId)}`
}

export function useChatSession() {
  const [state, dispatch] = useReducer(chatReducer, initialChatState)
  const [session, setSession] = useState<ChatSession | null>(null)
  const [initializing, setInitializing] = useState(true)
  const [initializationError, setInitializationError] = useState<string | null>(
    null,
  )

  const activateSession = useCallback(async (sessionId: string) => {
    setInitializing(true)
    setInitializationError(null)
    setSession(null)
    dispatch({ type: "reset" })
    try {
      const history = await chatService.getHistory(sessionId)
      storeSessionId(sessionId)
      dispatch({ type: "history_loaded", history })
      setSession({
        sessionId,
        status: history.status ?? "ai_managed",
        websocketPath: sessionPath(sessionId),
      })
    } catch (error) {
      setInitializationError(
        error instanceof Error
          ? error.message
          : "Conversation could not be loaded",
      )
    } finally {
      setInitializing(false)
    }
  }, [])

  const initialize = useCallback(async () => {
    try {
      const storedSessionId = readStoredSessionId()
      if (storedSessionId) {
        const history = await chatService.getHistory(storedSessionId)
        dispatch({ type: "history_loaded", history })
        setSession({
          sessionId: storedSessionId,
          status: history.status ?? "ai_managed",
          websocketPath: sessionPath(storedSessionId),
        })
      } else {
        const created = await chatService.createSession()
        storeSessionId(created.sessionId)
        setSession(created)
      }
    } catch (error) {
      setInitializationError(
        error instanceof Error
          ? error.message
          : "Chat could not be initialized",
      )
    } finally {
      setInitializing(false)
    }
  }, [])

  useEffect(() => {
    // The initial request synchronizes React with versioned browser storage and the Gateway.
    // oxlint-disable-next-line react/set-state-in-effect
    void initialize()
  }, [initialize])

  const retryInitialization = useCallback(() => {
    setInitializing(true)
    setInitializationError(null)
    void initialize()
  }, [initialize])

  const handleSocketEvent = useCallback((event: ChatSocketEvent) => {
    dispatch({ type: "socket_event", event })
  }, [])

  const socket = useChatSocket({
    path: session?.websocketPath ?? null,
    enabled: Boolean(session),
    onEvent: handleSocketEvent,
  })

  const sendMessage = useCallback(
    (content: string): boolean => {
      const normalized = content.trim()
      if (!normalized) return false
      const id = crypto.randomUUID()
      dispatch({
        type: "user_message_added",
        message: {
          id,
          role: "user",
          content: normalized,
          createdAt: new Date().toISOString(),
          state: "sending",
        },
      })
      const sent = socket.sendPrompt(normalized)
      if (!sent) {
        dispatch({
          type: "send_failed",
          id,
          error:
            "Your message was not sent because the connection is unavailable.",
        })
      }
      return sent
    },
    [socket],
  )

  const startNewSession = useCallback(async () => {
    clearStoredSession()
    setSession(null)
    dispatch({ type: "reset" })
    setInitializing(true)
    setInitializationError(null)
    try {
      const created = await chatService.createSession()
      storeSessionId(created.sessionId)
      setSession(created)
    } catch (error) {
      setInitializationError(
        error instanceof Error
          ? error.message
          : "Chat could not be initialized",
      )
    } finally {
      setInitializing(false)
    }
  }, [])

  return {
    state: { ...state, connectionStatus: socket.status },
    session,
    initializing,
    initializationError,
    retryInitialization,
    sendMessage,
    reconnect: socket.reconnect,
    startNewSession,
    activateSession,
  }
}
