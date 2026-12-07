import { z } from "zod"

const STORAGE_KEY = "customer-support-rag.chat.session.v1"
const storedSessionSchema = z.object({
  version: z.literal(1),
  sessionId: z.uuid(),
})

export function readStoredSessionId(): string | null {
  try {
    const rawValue = window.localStorage.getItem(STORAGE_KEY)
    if (!rawValue) return null
    const parsed = storedSessionSchema.safeParse(JSON.parse(rawValue))
    if (!parsed.success) {
      window.localStorage.removeItem(STORAGE_KEY)
      return null
    }
    return parsed.data.sessionId
  } catch {
    window.localStorage.removeItem(STORAGE_KEY)
    return null
  }
}

export function storeSessionId(sessionId: string): void {
  window.localStorage.setItem(
    STORAGE_KEY,
    JSON.stringify({ version: 1, sessionId }),
  )
}

export function clearStoredSession(): void {
  window.localStorage.removeItem(STORAGE_KEY)
}
