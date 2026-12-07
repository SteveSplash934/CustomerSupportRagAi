import { lazy, Suspense } from "react"
import { Navigate, Route, Routes } from "react-router-dom"

import { AppShell } from "@/components/layout/app-shell"
import { FeatureErrorBoundary } from "@/components/feature-error-boundary"
import { Skeleton } from "@/components/ui/skeleton"

const OverviewPage = lazy(() =>
  import("@/features/overview/overview-page").then((module) => ({
    default: module.OverviewPage,
  })),
)

const ComingSoonPage = lazy(() =>
  import("@/features/shared/coming-soon-page").then((module) => ({
    default: module.ComingSoonPage,
  })),
)

const ChatPage = lazy(() =>
  import("@/features/chat/chat-page").then((module) => ({
    default: module.ChatPage,
  })),
)

function PageLoader() {
  return (
    <div className="space-y-5" aria-label="Loading page">
      <Skeleton className="h-72 rounded-3xl" />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 4 }, (_, index) => (
          <Skeleton key={index} className="h-36 rounded-2xl" />
        ))}
      </div>
    </div>
  )
}

export function App() {
  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<OverviewPage />} />
          <Route
            path="knowledge"
            element={
              <ComingSoonPage
                eyebrow="Knowledge operations"
                title="Manage the knowledge lifecycle"
                description="Repository synchronization, uploads, indexing progress, and document inspection arrive in Task 2.3."
              />
            }
          />
          <Route
            path="conversations"
            element={
              <FeatureErrorBoundary title="The conversation workspace encountered a problem">
                <ChatPage />
              </FeatureErrorBoundary>
            }
          />
          <Route
            path="escalations"
            element={
              <ComingSoonPage
                eyebrow="Human support"
                title="Resolve escalated conversations"
                description="The live support queue and agent takeover workflow arrive in Task 2.4."
              />
            }
          />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  )
}
