import { ArrowRight, Blocks } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"

interface ComingSoonPageProps {
  eyebrow: string
  title: string
  description: string
}

export function ComingSoonPage({
  eyebrow,
  title,
  description,
}: ComingSoonPageProps) {
  return (
    <section className="grid min-h-[calc(100svh-12rem)] place-items-center py-8">
      <Card className="border-primary/10 from-card via-card to-primary/5 w-full max-w-2xl overflow-hidden bg-linear-to-br">
        <CardContent className="p-7 sm:p-10">
          <div className="bg-primary/10 text-primary mb-8 flex size-12 items-center justify-center rounded-2xl">
            <Blocks className="size-6" aria-hidden="true" />
          </div>
          <Badge variant="secondary">{eyebrow}</Badge>
          <h1 className="font-heading mt-5 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">
            {title}
          </h1>
          <p className="text-muted-foreground mt-4 max-w-xl text-base leading-7">
            {description}
          </p>
          <Button className="mt-8" disabled>
            Planned feature
            <ArrowRight aria-hidden="true" />
          </Button>
        </CardContent>
      </Card>
    </section>
  )
}
