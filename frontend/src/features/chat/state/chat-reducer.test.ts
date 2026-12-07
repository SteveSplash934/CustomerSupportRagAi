import { describe, expect, it } from "vitest"

import {
  chatReducer,
  initialChatState,
} from "@/features/chat/state/chat-reducer"

describe("chatReducer", () => {
  it("aggregates content deltas by trace and completes the response", () => {
    const first = chatReducer(initialChatState, {
      type: "socket_event",
      event: {
        event: "message_delta",
        content: "Grounded ",
        trace_id: "trace-1",
      },
    })
    const second = chatReducer(first, {
      type: "socket_event",
      event: {
        event: "message_delta",
        content: "answer",
        trace_id: "trace-1",
      },
    })
    const completed = chatReducer(second, {
      type: "socket_event",
      event: { event: "message_completed", trace_id: "trace-1" },
    })

    expect(completed.messages).toHaveLength(1)
    expect(completed.messages[0]).toMatchObject({
      content: "Grounded answer",
      traceId: "trace-1",
      state: "complete",
    })
    expect(completed.activity).toBeNull()
  })

  it("renders escalation as a system message and updates session status", () => {
    const state = chatReducer(initialChatState, {
      type: "socket_event",
      event: {
        event: "system_action",
        action: "escalate_to_human",
        message: "Transferred to Support Queue",
        trace_id: "trace-2",
      },
    })

    expect(state.sessionStatus).toBe("human_escalated")
    expect(state.messages[0]).toMatchObject({
      role: "system",
      content: "Transferred to Support Queue",
    })
  })
})
