export type ChatRole = "user" | "assistant" | "system"
export type ChatSessionStatus = "ai_managed" | "human_escalated" | "closed"
export type ChatConnectionStatus =
  | "idle"
  | "connecting"
  | "connected"
  | "reconnecting"
  | "disconnected"
  | "failed"

export interface ChatMessage {
  id: string
  role: ChatRole
  content: string
  traceId?: string
  createdAt: string
  state: "sending" | "streaming" | "complete" | "failed"
}

export interface ChatSession {
  sessionId: string
  status: ChatSessionStatus
  websocketPath: string
}

export interface ChatHistoryMessage {
  id: number
  role: ChatRole
  content: string
  tool_call_id: string | null
  trace_id: string | null
  created_at: string
}

export interface ChatHistory {
  session_id: string
  status?: ChatSessionStatus
  messages: ChatHistoryMessage[]
}

export interface ChatSessionSummary {
  session_id: string
  status: ChatSessionStatus
  message_count: number
  last_message: string | null
  created_at: string
  updated_at: string
}
