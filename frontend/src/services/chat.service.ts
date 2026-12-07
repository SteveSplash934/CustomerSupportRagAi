import { apiRequest } from "@/lib/api-client"
import type {
  ChatHistory,
  ChatSession,
  ChatSessionSummary,
} from "@/features/chat/types/chat.types"
import type { SuccessEnvelope } from "@/types/api"

interface SessionResponse {
  session_id: string
  status: ChatSession["status"]
  websocket_path: string
}

export const chatService = {
  async listSessions(): Promise<ChatSessionSummary[]> {
    const response = await apiRequest<
      SuccessEnvelope<{ sessions: ChatSessionSummary[] }>
    >("/api/v1/chat/sessions")
    return response.data.sessions
  },

  async createSession(): Promise<ChatSession> {
    const response = await apiRequest<SuccessEnvelope<SessionResponse>>(
      "/api/v1/chat/sessions",
      { method: "POST" },
    )
    return {
      sessionId: response.data.session_id,
      status: response.data.status,
      websocketPath: response.data.websocket_path,
    }
  },

  async getHistory(sessionId: string): Promise<ChatHistory> {
    const query = new URLSearchParams({ session_id: sessionId })
    const response = await apiRequest<SuccessEnvelope<ChatHistory>>(
      `/api/v1/chat/history?${query}`,
    )
    return response.data
  },
} as const
