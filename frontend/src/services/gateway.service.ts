import { apiRequest } from "@/lib/api-client"
import type { HealthEnvelope } from "@/types/api"

export const gatewayService = {
  getHealth: () =>
    apiRequest<HealthEnvelope>("/api/v1/health", {
      acceptedStatuses: [500],
    }),
} as const
