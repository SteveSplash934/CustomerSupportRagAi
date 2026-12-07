import {
  ArrowUpRight,
  BookOpenText,
  Bot,
  CheckCircle2,
  Database,
  HardDrive,
  MessageSquareText,
  RadioTower,
  RefreshCw,
  ServerCog,
  Sparkles,
} from "lucide-react"
import { Link } from "react-router-dom"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useSystemHealth } from "@/hooks/use-system-health"
import type { ServiceHealth } from "@/types/api"

const servicePresentation = {
  database: { label: "PostgreSQL", icon: Database },
  redis: { label: "Redis", icon: RadioTower },
  minio: { label: "MinIO", icon: HardDrive },
  openrouter_api: { label: "OpenRouter", icon: Bot },
} as const

const roadmap = [
  {
    title: "Customer chat",
    description:
      "Responsive customer conversation experience with resilient WebSocket sessions.",
    href: "/conversations",
    icon: MessageSquareText,
  },
  {
    title: "Knowledge operations",
    description:
      "Upload, inspect, and synchronize the documents that ground every response.",
    href: "/knowledge",
    icon: BookOpenText,
  },
  {
    title: "Human escalation",
    description:
      "Route uncertain conversations to support operators with full context.",
    href: "/escalations",
    icon: ServerCog,
  },
] as const

function HealthBadge({ status }: { status: ServiceHealth }) {
  return (
    <Badge variant={status === "healthy" ? "secondary" : "destructive"}>
      <span
        className={`size-1.5 rounded-full ${status === "healthy" ? "bg-emerald-500" : "bg-destructive"}`}
      />
      {status === "healthy" ? "Operational" : "Unavailable"}
    </Badge>
  )
}

export function OverviewPage() {
  const healthQuery = useSystemHealth()
  const health = healthQuery.data?.data
  const operationalServices = health
    ? Object.values(health.services).filter((status) => status === "healthy")
        .length
    : 0

  return (
    <div className="space-y-8">
      <section className="relative overflow-hidden rounded-3xl border bg-[linear-gradient(135deg,var(--card)_0%,var(--card)_55%,color-mix(in_oklch,var(--primary)_9%,var(--card))_100%)] p-6 shadow-sm sm:p-8 lg:p-10">
        <div className="bg-primary/8 pointer-events-none absolute -top-24 -right-16 size-64 rounded-full blur-3xl" />
        <div className="relative grid gap-8 lg:grid-cols-[minmax(0,1fr)_22rem] lg:items-end">
          <div>
            <Badge variant="outline" className="bg-background/70">
              <Sparkles aria-hidden="true" />
              RAG operations workspace
            </Badge>
            <h1 className="font-heading mt-5 max-w-3xl text-3xl font-semibold tracking-[-0.035em] text-balance sm:text-4xl lg:text-5xl">
              Build support experiences your team can trust.
            </h1>
            <p className="text-muted-foreground mt-5 max-w-2xl text-base leading-7 sm:text-lg">
              Operate knowledge ingestion, AI-assisted conversations, and human
              escalation from one maintainable workspace.
            </p>
            <div className="mt-7 flex flex-col gap-3 sm:flex-row">
              <Button
                size="lg"
                nativeButton={false}
                render={<Link to="/knowledge" />}
              >
                Open knowledge base
                <ArrowUpRight aria-hidden="true" />
              </Button>
              <Button
                size="lg"
                variant="outline"
                nativeButton={false}
                render={<Link to="/conversations" />}
              >
                View conversations
              </Button>
            </div>
          </div>

          <Card className="bg-primary text-primary-foreground shadow-primary/10 border-white/10 shadow-xl">
            <CardHeader>
              <CardDescription className="text-primary-foreground/65">
                Platform status
              </CardDescription>
              <CardTitle className="flex items-end justify-between text-3xl">
                {healthQuery.isPending
                  ? "Checking"
                  : `${operationalServices}/4`}
                <CheckCircle2
                  className="size-6 opacity-80"
                  aria-hidden="true"
                />
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-primary-foreground/70 text-sm leading-6">
                {healthQuery.isError
                  ? "The Gateway is currently unreachable from this browser."
                  : health?.status === "healthy"
                    ? "All core services report healthy."
                    : "Live health is checked through the Gateway."}
              </p>
            </CardContent>
          </Card>
        </div>
      </section>

      <section aria-labelledby="platform-heading">
        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-primary text-sm font-medium">
              Runtime visibility
            </p>
            <h2
              id="platform-heading"
              className="font-heading mt-1 text-2xl font-semibold tracking-tight"
            >
              Platform services
            </h2>
          </div>
          <Button
            variant="outline"
            onClick={() => healthQuery.refetch()}
            disabled={healthQuery.isFetching}
          >
            <RefreshCw
              className={healthQuery.isFetching ? "animate-spin" : ""}
              aria-hidden="true"
            />
            Refresh status
          </Button>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {healthQuery.isPending
            ? Array.from({ length: 4 }, (_, index) => (
                <Skeleton key={index} className="h-36 rounded-2xl" />
              ))
            : Object.entries(servicePresentation).map(
                ([serviceKey, presentation]) => {
                  const Icon = presentation.icon
                  const status =
                    health?.services[
                      serviceKey as keyof typeof health.services
                    ] ?? "unhealthy"
                  return (
                    <Card key={serviceKey} className="gap-5 py-5">
                      <CardHeader className="flex-row items-start justify-between px-5">
                        <div className="bg-muted text-foreground flex size-10 items-center justify-center rounded-xl">
                          <Icon className="size-5" aria-hidden="true" />
                        </div>
                        <HealthBadge status={status} />
                      </CardHeader>
                      <CardContent className="px-5">
                        <CardTitle className="text-base">
                          {presentation.label}
                        </CardTitle>
                        <CardDescription className="mt-1">
                          Connected through the Gateway
                        </CardDescription>
                      </CardContent>
                    </Card>
                  )
                },
              )}
        </div>
      </section>

      <Tabs defaultValue="roadmap" className="gap-4">
        <TabsList aria-label="Foundation information">
          <TabsTrigger value="roadmap">Product areas</TabsTrigger>
          <TabsTrigger value="architecture">Frontend foundation</TabsTrigger>
        </TabsList>
        <TabsContent value="roadmap">
          <div className="grid gap-4 lg:grid-cols-3">
            {roadmap.map(({ title, description, href, icon: Icon }) => (
              <Card
                key={title}
                className="group transition-all hover:-translate-y-0.5 hover:shadow-md"
              >
                <CardHeader>
                  <div className="bg-primary/10 text-primary mb-3 flex size-10 items-center justify-center rounded-xl">
                    <Icon className="size-5" aria-hidden="true" />
                  </div>
                  <CardTitle>{title}</CardTitle>
                  <CardDescription className="leading-6">
                    {description}
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <Button
                    variant="link"
                    className="h-auto p-0"
                    nativeButton={false}
                    render={<Link to={href} />}
                  >
                    Explore area
                    <ArrowUpRight aria-hidden="true" />
                  </Button>
                </CardContent>
              </Card>
            ))}
          </div>
        </TabsContent>
        <TabsContent value="architecture">
          <Card>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Layer</TableHead>
                  <TableHead>Responsibility</TableHead>
                  <TableHead className="hidden md:table-cell">
                    Technology
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                <TableRow>
                  <TableCell className="font-medium">Application</TableCell>
                  <TableCell>
                    Routes, providers, and layout composition
                  </TableCell>
                  <TableCell className="text-muted-foreground hidden md:table-cell">
                    React Router
                  </TableCell>
                </TableRow>
                <TableRow>
                  <TableCell className="font-medium">Server state</TableCell>
                  <TableCell>
                    Typed queries, caching, and refresh behavior
                  </TableCell>
                  <TableCell className="text-muted-foreground hidden md:table-cell">
                    TanStack Query
                  </TableCell>
                </TableRow>
                <TableRow>
                  <TableCell className="font-medium">Integration</TableCell>
                  <TableCell>
                    API envelopes, timeouts, and normalized errors
                  </TableCell>
                  <TableCell className="text-muted-foreground hidden md:table-cell">
                    Fetch + Zod
                  </TableCell>
                </TableRow>
                <TableRow>
                  <TableCell className="font-medium">Interface</TableCell>
                  <TableCell>
                    Accessible primitives and responsive composition
                  </TableCell>
                  <TableCell className="text-muted-foreground hidden md:table-cell">
                    Shadcn/UI + Tailwind v4
                  </TableCell>
                </TableRow>
              </TableBody>
            </Table>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}
