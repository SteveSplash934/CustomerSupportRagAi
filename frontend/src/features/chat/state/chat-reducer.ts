import type { ChatSocketEvent } from "@/features/chat/schemas/chat-event.schema"
import type {
  ChatConnectionStatus,
  ChatHistory,
  ChatMessage,
  ChatSessionStatus,
} from "@/features/chat/types/chat.types"

export interface ChatState {
  messages: ChatMessage[]
  connectionStatus: ChatConnectionStatus
  sessionStatus: ChatSessionStatus
  activity: string | null
  error: string | null
}

export const initialChatState: ChatState = {
  messages: [],
  connectionStatus: "idle",
  sessionStatus: "ai_managed",
  activity: null,
  error: null,
}

export type ChatAction =
  | { type: "history_loaded"; history: ChatHistory }
  | { type: "user_message_added"; message: ChatMessage }
  | { type: "socket_event"; event: ChatSocketEvent }
  | { type: "send_failed"; id: string; error: string }
  | { type: "reset" }

function applySocketEvent(state: ChatState, event: ChatSocketEvent): ChatState {
  if (event.event === "status") {
    return {
      ...state,
      activity: event.content,
      error: null,
      messages: state.messages.map((message) =>
        message.role === "user" && message.state === "sending"
          ? { ...message, state: "complete" }
          : message,
      ),
    }
  }

  if (event.event === "message_delta") {
    const traceId = event.trace_id ?? "untraced"
    const existingIndex = state.messages.findIndex(
      (message) =>
        message.role === "assistant" &&
        message.traceId === traceId &&
        message.state === "streaming",
    )
    if (existingIndex >= 0) {
      const messages = [...state.messages]
      const existing = messages[existingIndex]
      messages[existingIndex] = {
        ...existing,
        content: `${existing.content}${event.content}`,
      }
      return { ...state, messages, activity: "Generating response..." }
    }
    return {
      ...state,
      activity: "Generating response...",
      messages: [
        ...state.messages,
        {
          id: `assistant-${traceId}`,
          role: "assistant",
          content: event.content,
          traceId,
          createdAt: new Date().toISOString(),
          state: "streaming",
        },
      ],
    }
  }

  if (event.event === "message_completed") {
    return {
      ...state,
      activity: null,
      messages: state.messages.map((message) =>
        message.role === "assistant" && message.traceId === event.trace_id
          ? { ...message, state: "complete" }
          : message,
      ),
    }
  }

  if (event.event === "system_action") {
    return {
      ...state,
      activity: null,
      sessionStatus:
        event.action === "escalate_to_human"
          ? "human_escalated"
          : state.sessionStatus,
      messages: [
        ...state.messages,
        {
          id: `system-${event.trace_id ?? crypto.randomUUID()}`,
          role: "system",
          content: event.message,
          traceId: event.trace_id,
          createdAt: new Date().toISOString(),
          state: "complete",
        },
      ],
    }
  }

  return { ...state, activity: null, error: event.content }
}

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case "history_loaded":
      return {
        ...state,
        sessionStatus: action.history.status ?? "ai_managed",
        messages: action.history.messages.map((message) => ({
          id: `history-${message.id}`,
          role: message.role,
          content: message.content,
          traceId: message.trace_id ?? undefined,
          createdAt: message.created_at,
          state: "complete",
        })),
      }
    case "user_message_added":
      return {
        ...state,
        error: null,
        messages: [...state.messages, action.message],
      }
    case "socket_event":
      return applySocketEvent(state, action.event)
    case "send_failed":
      return {
        ...state,
        error: action.error,
        activity: null,
        messages: state.messages.map((message) =>
          message.id === action.id ? { ...message, state: "failed" } : message,
        ),
      }
    case "reset":
      return initialChatState
  }
}
