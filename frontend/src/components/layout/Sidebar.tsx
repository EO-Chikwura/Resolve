import { useState } from "react";
import { useLocation } from "react-router-dom";
import { LayoutDashboard, Ticket, Users, Briefcase, Settings, LogOut } from "lucide-react";
import { Link } from "react-router-dom";
import { cn } from "@/lib/utils";

const navItems = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/tickets", label: "Tickets", icon: Ticket },
  { href: "/customers", label: "Customers", icon: Users },
  { href: "/teams", label: "Teams", icon: Briefcase },
  { href: "/organizations", label: "Organization", icon: Settings },
];

export interface SidebarProps {
  onLogout: () => void;
}

export function Sidebar({ onLogout }: SidebarProps) {
  const location = useLocation();
  // Desktop rail: collapsed by default, expands while the pointer is over it.
  // The mobile navigation is a separate drawer toggled from TopNav.
  const [isOpen, setIsOpen] = useState(false);

  return (
    <aside
      onMouseEnter={() => setIsOpen(true)}
      onMouseLeave={() => setIsOpen(false)}
      className={cn(
        "fixed inset-y-0 left-0 z-50 hidden md:flex flex-col border-r border-neutral-800 bg-neutral-900 transition-all duration-300",
        isOpen ? "w-64 shadow-2xl shadow-black/50" : "w-16",
      )}
    >
      {/* Brand block only — desktop expands on hover, mobile uses the drawer. */}
      <div
        className={cn(
          "flex h-14 shrink-0 items-center border-b border-neutral-800",
          isOpen ? "px-4" : "justify-center px-0",
        )}
      >
        {isOpen ? (
          <span className="flex min-w-0 items-center gap-2.5">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-brand-600 text-xs font-bold text-white">
              R
            </span>
            <span className="min-w-0 truncate text-sm font-semibold tracking-tight">
              Resolve
            </span>
          </span>
        ) : (
          <span
            title="Resolve"
            className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-sm font-bold text-white"
          >
            R
          </span>
        )}
      </div>

      <nav className="flex-1 space-y-1 p-2">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = location.pathname === item.href;
          return (
            <Link
              key={item.href}
              to={item.href}
              title={isOpen ? undefined : item.label}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-all duration-200",
                isActive
                  ? "bg-brand-600/10 text-brand-400 border-r-2 border-brand-500"
                  : "text-neutral-400 hover:text-white hover:bg-neutral-800 hover:translate-x-0.5",
                isOpen ? "w-full" : "flex flex-col items-center gap-1 px-2 py-3",
              )}
            >
              <Icon className={cn("h-5 w-5", isOpen ? "" : "h-4 w-4")} />
              {isOpen && <span>{item.label}</span>}
            </Link>
          );
        })}
      </nav>

      <div className="mt-auto border-t border-neutral-800 p-3 shrink-0">
        <button
          onClick={onLogout}
          title="Sign out"
          className={cn(
            "flex w-full items-center gap-3 rounded-md py-2 text-sm font-medium text-neutral-400 hover:text-white hover:bg-neutral-800 transition-colors",
            isOpen ? "px-3" : "justify-center px-0",
          )}
        >
          <LogOut className="h-4 w-4" />
          <span className={isOpen ? "block" : "hidden"}>Sign out</span>
        </button>
      </div>
    </aside>
  );
}
