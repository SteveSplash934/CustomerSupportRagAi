import { beforeEach, describe, expect, it } from "vitest"

import {
  clearStoredSession,
  readStoredSessionId,
  storeSessionId,
} from "@/features/chat/state/chat-storage"

const key = "customer-support-rag.chat.session.v1"
const sessionId = "7b45f6fd-7c56-4f07-a87a-5169de8bc01f"

describe("chat session storage", () => {
  beforeEach(() => window.localStorage.clear())

  it("round trips a valid UUID in the versioned format", () => {
    storeSessionId(sessionId)
    expect(readStoredSessionId()).toBe(sessionId)
    clearStoredSession()
    expect(readStoredSessionId()).toBeNull()
  })

  it("removes malformed values", () => {
    window.localStorage.setItem(
      key,
      JSON.stringify({ version: 1, sessionId: "invalid" }),
    )
    expect(readStoredSessionId()).toBeNull()
    expect(window.localStorage.getItem(key)).toBeNull()
  })
})
