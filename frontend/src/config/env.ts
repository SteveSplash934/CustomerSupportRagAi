import { z } from "zod"

const environmentSchema = z.object({
  VITE_API_BASE_URL: z.url().default("https://localhost:18100"),
  VITE_REQUEST_TIMEOUT_MS: z.coerce.number().int().positive().default(30_000),
})

const parsedEnvironment = environmentSchema.safeParse(import.meta.env)

if (!parsedEnvironment.success) {
  console.error(
    "Invalid frontend environment configuration",
    parsedEnvironment.error.flatten(),
  )
  throw new Error("Invalid frontend environment configuration")
}

export const env = {
  apiBaseUrl: parsedEnvironment.data.VITE_API_BASE_URL.replace(/\/$/, ""),
  requestTimeoutMs: parsedEnvironment.data.VITE_REQUEST_TIMEOUT_MS,
} as const
