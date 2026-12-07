import { Check, Copy } from "lucide-react"
import { useState, type ComponentPropsWithoutRef } from "react"
import Markdown from "react-markdown"
import rehypeHighlight from "rehype-highlight"
import remarkGfm from "remark-gfm"

import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import "highlight.js/styles/github-dark.css"

function CodeBlock({
  className,
  children,
  ...props
}: ComponentPropsWithoutRef<"code">) {
  const [copied, setCopied] = useState(false)
  const isBlock = className?.includes("language-")
  const code = String(children).replace(/\n$/, "")

  if (!isBlock) {
    return (
      <code
        className="bg-muted rounded px-1.5 py-0.5 font-mono text-[0.875em]"
        {...props}
      >
        {children}
      </code>
    )
  }

  const copy = async () => {
    await navigator.clipboard.writeText(code)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1_500)
  }

  return (
    <div className="group/code relative my-4 overflow-hidden rounded-xl bg-[#0d1117]">
      <Button
        type="button"
        size="icon-xs"
        variant="ghost"
        className="absolute top-2 right-2 z-10 text-slate-300 opacity-0 group-hover/code:opacity-100 focus:opacity-100"
        onClick={copy}
        aria-label={copied ? "Code copied" : "Copy code"}
      >
        {copied ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}
      </Button>
      <code
        className={cn(className, "block overflow-x-auto p-4 text-sm")}
        {...props}
      >
        {children}
      </code>
    </div>
  )
}

export function MarkdownMessage({ content }: { content: string }) {
  return (
    <div className="chat-markdown min-w-0 break-words">
      <Markdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeHighlight]}
        components={{
          code: CodeBlock,
          a: ({ children, ...props }) => (
            <a
              {...props}
              target="_blank"
              rel="noopener noreferrer"
              className="text-primary font-medium underline underline-offset-4"
            >
              {children}
            </a>
          ),
        }}
      >
        {content}
      </Markdown>
    </div>
  )
}
