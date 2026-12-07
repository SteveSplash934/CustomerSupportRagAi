import { useCallback, useEffect, useRef, useState } from "react"

import {
  chatSocketEventSchema,
  type ChatSocketEvent,
} from "@/features/chat/schemas/chat-event.schema"
import type { ChatConnectionStatus } from "@/features/chat/types/chat.types"
import { buildWebSocketUrl } from "@/lib/websocket-url"

interface UseChatSocketOptions {
  path: string | null
  enabled: boolean
  onEvent: (event: ChatSocketEvent) => void
}

const MAX_RECONNECT_ATTEMPTS = 5

export function reconnectDelay(attempt: number): number {
  return Math.min(1_000 * 2 ** attempt, 15_000)
}

export function useChatSocket({
  path,
  enabled,
  onEvent,
}: UseChatSocketOptions) {
  const [status, setStatus] = useState<ChatConnectionStatus>("idle")
  const [connectionGeneration, setConnectionGeneration] = useState(0)
  const socketRef = useRef<WebSocket | null>(null)
  const onEventRef = useRef(onEvent)

  useEffect(() => {
    onEventRef.current = onEvent
  }, [onEvent])

  useEffect(() => {
    if (!enabled || !path) return
    let active = true
    let reconnectAttempt = 0
    let reconnectTimer: number | null = null

    function connectSocket() {
      if (!active) return
      setStatus(reconnectAttempt > 0 ? "reconnecting" : "connecting")
      const socket = new WebSocket(buildWebSocketUrl(path!))
      socketRef.current = socket

      socket.addEventListener("open", () => {
        if (!active) return
        reconnectAttempt = 0
        setStatus("connected")
      })

      socket.addEventListener("message", (message) => {
        try {
          const event = chatSocketEventSchema.safeParse(
            JSON.parse(String(message.data)),
          )
          if (event.success) onEventRef.current(event.data)
          else
            console.warn(
              "Ignored invalid chat socket event",
              event.error.flatten(),
            )
        } catch (error) {
          console.warn("Ignored malformed chat socket message", error)
        }
      })

      socket.addEventListener("close", () => {
        if (socketRef.current === socket) socketRef.current = null
        if (!active) return
        if (reconnectAttempt >= MAX_RECONNECT_ATTEMPTS) {
          setStatus("failed")
          return
        }
        setStatus("reconnecting")
        const delay = reconnectDelay(reconnectAttempt)
        reconnectAttempt += 1
        reconnectTimer = window.setTimeout(connectSocket, delay)
      })

      socket.addEventListener("error", () => socket.close())
    }

    const handleOnline = () => {
      if (socketRef.current?.readyState !== WebSocket.OPEN) {
        if (reconnectTimer !== null) window.clearTimeout(reconnectTimer)
        reconnectAttempt = 0
        connectSocket()
      }
    }

    connectSocket()
    window.addEventListener("online", handleOnline)
    return () => {
      active = false
      window.removeEventListener("online", handleOnline)
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer)
      socketRef.current?.close()
      socketRef.current = null
    }
  }, [connectionGeneration, enabled, path])

  const sendPrompt = useCallback((userPrompt: string): boolean => {
    if (socketRef.current?.readyState !== WebSocket.OPEN) return false
    socketRef.current.send(JSON.stringify({ user_prompt: userPrompt }))
    return true
  }, [])

  const reconnect = useCallback(() => {
    setConnectionGeneration((generation) => generation + 1)
  }, [])

  return { status, sendPrompt, reconnect }
}
