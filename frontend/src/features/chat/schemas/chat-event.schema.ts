import { z } from "zod"

const traceId = z.string().min(1).optional()

export const chatSocketEventSchema = z.discriminatedUnion("event", [
  z.object({
    event: z.literal("status"),
    content: z.string(),
    trace_id: traceId,
  }),
  z.object({
    event: z.literal("message_delta"),
    content: z.string(),
    trace_id: traceId,
  }),
  z.object({
    event: z.literal("message_completed"),
    trace_id: traceId,
  }),
  z.object({
    event: z.literal("system_action"),
    action: z.string(),
    message: z.string(),
    trace_id: traceId,
  }),
  z.object({
    event: z.literal("error"),
    code: z.string(),
    content: z.string(),
    trace_id: traceId,
    attempt_count: z.number().int().optional().nullable(),
  }),
])

export type ChatSocketEvent = z.infer<typeof chatSocketEventSchema>
