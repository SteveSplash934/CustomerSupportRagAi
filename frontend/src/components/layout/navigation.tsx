import type { LucideIcon } from "lucide-react"
import {
  BookOpenText,
  LayoutDashboard,
  MessagesSquare,
  Siren,
} from "lucide-react"
import { NavLink } from "react-router-dom"

import { cn } from "@/lib/utils"

interface NavigationItem {
  label: string
  href: string
  icon: LucideIcon
  end?: boolean
}

const navigationItems: NavigationItem[] = [
  { label: "Overview", href: "/", icon: LayoutDashboard, end: true },
  { label: "Knowledge", href: "/knowledge", icon: BookOpenText },
  { label: "Conversations", href: "/conversations", icon: MessagesSquare },
  { label: "Escalations", href: "/escalations", icon: Siren },
]

interface NavigationProps {
  onNavigate?: () => void
}

export function Navigation({ onNavigate }: NavigationProps) {
  return (
    <nav aria-label="Primary navigation" className="grid gap-1">
      {navigationItems.map(({ label, href, icon: Icon, end }) => (
        <NavLink
          key={href}
          to={href}
          end={end}
          onClick={onNavigate}
          className={({ isActive }) =>
            cn(
              "flex min-h-10 items-center gap-3 rounded-lg px-3 text-sm font-medium transition-colors",
              isActive
                ? "bg-sidebar-accent text-sidebar-accent-foreground"
                : "text-sidebar-foreground/65 hover:bg-sidebar-accent/60 hover:text-sidebar-foreground",
            )
          }
        >
          <Icon className="size-4" aria-hidden="true" />
          {label}
        </NavLink>
      ))}
    </nav>
  )
}
