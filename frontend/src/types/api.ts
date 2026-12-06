export interface ApiMetadata {
  version: string
  timestamp: string
}

export interface SuccessEnvelope<T> {
  success: true
  message: string
  meta: ApiMetadata
  data: T
}

export interface HealthEnvelope {
  success: boolean
  message: string
  data: SystemHealth
  meta?: ApiMetadata
}

export interface ApiErrorDetail {
  code: string
  message: string
  trace_id: string
}

export interface ErrorEnvelope {
  success: false
  error: ApiErrorDetail
  meta?: ApiMetadata
}

export type ServiceHealth = "healthy" | "unhealthy"

export interface SystemHealth {
  status: "healthy" | "degraded"
  services: Record<
    "database" | "redis" | "minio" | "openrouter_api",
    ServiceHealth
  >
}
