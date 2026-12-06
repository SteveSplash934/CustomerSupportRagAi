import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router-dom"
import { describe, expect, it, vi } from "vitest"

import { OverviewPage } from "@/features/overview/overview-page"

vi.mock("@/hooks/use-system-health", () => ({
  useSystemHealth: () => ({
    data: {
      data: {
        status: "healthy",
        services: {
          database: "healthy",
          redis: "healthy",
          minio: "healthy",
          openrouter_api: "healthy",
        },
      },
    },
    isPending: false,
    isError: false,
    isFetching: false,
    refetch: vi.fn(),
  }),
}))

describe("OverviewPage", () => {
  it("renders the product foundation and healthy service state", () => {
    const queryClient = new QueryClient()
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <OverviewPage />
        </MemoryRouter>
      </QueryClientProvider>,
    )

    expect(
      screen.getByRole("heading", { name: /build support experiences/i }),
    ).toBeInTheDocument()
    expect(screen.getByText("PostgreSQL")).toBeInTheDocument()
    expect(screen.getAllByText("Operational")).toHaveLength(4)
  })
})
