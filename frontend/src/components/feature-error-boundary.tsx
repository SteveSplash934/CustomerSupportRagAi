import { Component, type ErrorInfo, type ReactNode } from "react"
import { CircleAlert, RefreshCw } from "lucide-react"

import { Button } from "@/components/ui/button"

interface FeatureErrorBoundaryProps {
  children: ReactNode
  title: string
}

interface FeatureErrorBoundaryState {
  failed: boolean
}

export class FeatureErrorBoundary extends Component<
  FeatureErrorBoundaryProps,
  FeatureErrorBoundaryState
> {
  state: FeatureErrorBoundaryState = { failed: false }

  static getDerivedStateFromError(): FeatureErrorBoundaryState {
    return { failed: true }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Feature rendering failed", error, info)
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <section className="bg-card grid min-h-96 place-items-center rounded-3xl border p-8 text-center">
        <div>
          <CircleAlert
            className="text-destructive mx-auto size-9"
            aria-hidden="true"
          />
          <h1 className="font-heading mt-4 text-xl font-semibold">
            {this.props.title}
          </h1>
          <p className="text-muted-foreground mt-2 text-sm">
            Reload this feature to try again. Your saved conversation session is
            preserved.
          </p>
          <Button
            className="mt-5"
            onClick={() => this.setState({ failed: false })}
          >
            <RefreshCw aria-hidden="true" />
            Reload feature
          </Button>
        </div>
      </section>
    )
  }
}
