import { describe, expect, it } from "vitest"

import { chatSocketEventSchema } from "@/features/chat/schemas/chat-event.schema"

describe("chatSocketEventSchema", () => {
  it("accepts a completion event", () => {
    expect(
      chatSocketEventSchema.parse({
        event: "message_completed",
        trace_id: "trace-1",
      }),
    ).toEqual({ event: "message_completed", trace_id: "trace-1" })
  })

  it("rejects an unknown event", () => {
    expect(() => chatSocketEventSchema.parse({ event: "unknown" })).toThrow()
  })
})
