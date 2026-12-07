import { CircleHelp, Menu, Settings2 } from "lucide-react"
import { useState } from "react"
import { Outlet } from "react-router-dom"

import { BrandMark } from "@/components/brand/brand-mark"
import { Navigation } from "@/components/layout/navigation"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Separator } from "@/components/ui/separator"
import { GlobalChatWidget } from "@/features/chat/components/global-chat-widget"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet"

export function AppShell() {
  const [mobileNavigationOpen, setMobileNavigationOpen] = useState(false)

  return (
    <div className="bg-background min-h-svh">
      <aside className="border-sidebar-border bg-sidebar fixed inset-y-0 left-0 z-30 hidden w-64 border-r lg:flex lg:flex-col">
        <div className="flex h-20 items-center px-6">
          <BrandMark />
        </div>
        <div className="flex-1 px-3 py-4">
          <Navigation />
        </div>
        <div className="p-4">
          <div className="bg-background/65 rounded-xl border p-4">
            <p className="text-sm font-medium">Gateway connection</p>
            <p className="text-muted-foreground mt-1 text-xs leading-relaxed">
              Runtime status is checked every 30 seconds from the configured
              API.
            </p>
          </div>
        </div>
      </aside>

      <div className="lg:pl-64">
        <header className="bg-background/90 sticky top-0 z-20 border-b backdrop-blur-xl">
          <div className="flex h-16 items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
            <div className="flex items-center gap-3 lg:hidden">
              <Sheet
                open={mobileNavigationOpen}
                onOpenChange={setMobileNavigationOpen}
              >
                <SheetTrigger
                  render={
                    <Button
                      variant="outline"
                      size="icon"
                      aria-label="Open navigation"
                    />
                  }
                >
                  <Menu aria-hidden="true" />
                </SheetTrigger>
                <SheetContent side="left" className="w-[19rem] p-0">
                  <SheetHeader className="border-b p-5 text-left">
                    <SheetTitle className="sr-only">Navigation</SheetTitle>
                    <SheetDescription className="sr-only">
                      Navigate the support operations console
                    </SheetDescription>
                    <BrandMark />
                  </SheetHeader>
                  <div className="p-3">
                    <Navigation
                      onNavigate={() => setMobileNavigationOpen(false)}
                    />
                  </div>
                </SheetContent>
              </Sheet>
              <BrandMark compact />
            </div>

            <p className="text-muted-foreground hidden text-sm sm:block lg:ml-0">
              Customer support knowledge and conversation operations
            </p>

            <DropdownMenu>
              <DropdownMenuTrigger
                render={
                  <Button
                    variant="ghost"
                    className="h-10 gap-2 px-2"
                    aria-label="Open account menu"
                  />
                }
              >
                <Avatar className="size-8">
                  <AvatarFallback>SO</AvatarFallback>
                </Avatar>
                <span className="hidden text-sm font-medium sm:inline">
                  Support operator
                </span>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <DropdownMenuGroup>
                  <DropdownMenuLabel>Workspace</DropdownMenuLabel>
                </DropdownMenuGroup>
                <DropdownMenuSeparator />
                <DropdownMenuItem>
                  <Settings2 aria-hidden="true" />
                  Settings
                </DropdownMenuItem>
                <DropdownMenuItem>
                  <CircleHelp aria-hidden="true" />
                  Documentation
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>

        <main className="px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <div className="mx-auto w-full max-w-7xl">
            <Outlet />
          </div>
        </main>
        <Separator />
        <footer className="text-muted-foreground px-4 py-5 text-center text-xs sm:px-6 lg:px-8">
          Customer Support RAG operations console
        </footer>
      </div>
      <GlobalChatWidget />
    </div>
  )
}
