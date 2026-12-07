import { SendHorizontal } from "lucide-react"
import { useState, type KeyboardEvent } from "react"

import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"

const MAX_PROMPT_LENGTH = 20_000

interface ChatComposerProps {
  connected: boolean
  disabled?: boolean
  onSend: (content: string) => boolean
}

export function ChatComposer({
  connected,
  disabled,
  onSend,
}: ChatComposerProps) {
  const [value, setValue] = useState("")
  const normalized = value.trim()

  const submit = () => {
    if (!normalized || !connected || disabled) return
    if (onSend(normalized)) setValue("")
  }

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault()
      submit()
    }
  }

  return (
    <div className="bg-background border-t p-3 sm:p-4">
      <div className="bg-card focus-within:ring-ring/30 flex items-end gap-2 rounded-2xl border p-2 shadow-sm focus-within:ring-2">
        <Textarea
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={handleKeyDown}
          maxLength={MAX_PROMPT_LENGTH}
          rows={1}
          placeholder={
            connected
              ? "Ask a support question..."
              : "Waiting for connection..."
          }
          aria-label="Message support assistant"
          disabled={!connected || disabled}
          className="max-h-36 min-h-11 resize-none border-0 bg-transparent shadow-none focus-visible:ring-0"
        />
        <Button
          type="button"
          size="icon"
          onClick={submit}
          disabled={!normalized || !connected || disabled}
          aria-label="Send message"
          className="rounded-xl"
        >
          <SendHorizontal aria-hidden="true" />
        </Button>
      </div>
      <div className="text-muted-foreground mt-1.5 flex justify-between px-1 text-[11px]">
        <span>Enter to send, Shift+Enter for a new line</span>
        {value.length > MAX_PROMPT_LENGTH * 0.9 && (
          <span>{MAX_PROMPT_LENGTH - value.length} remaining</span>
        )}
      </div>
    </div>
  )
}
