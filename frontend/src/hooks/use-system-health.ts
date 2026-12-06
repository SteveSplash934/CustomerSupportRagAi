import { useQuery } from "@tanstack/react-query"

import { gatewayService } from "@/services/gateway.service"

export const systemHealthQueryKey = ["gateway", "health"] as const

export function useSystemHealth() {
  return useQuery({
    queryKey: systemHealthQueryKey,
    queryFn: gatewayService.getHealth,
    refetchInterval: 30_000,
    retry: 1,
  })
}
