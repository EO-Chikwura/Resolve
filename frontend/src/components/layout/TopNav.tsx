import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Search, Bell, ChevronDown, Menu, RefreshCw, CheckCheck, MailOpen, Building2 } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { relativeTime } from "@/lib/utils";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { Notification } from "@/types";

interface TopNavProps {
  onMenuToggle: () => void;
  /** True once the main region has scrolled — drives the header shadow. */
  scrolled?: boolean;
}

export function TopNav({ onMenuToggle, scrolled = false }: TopNavProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [searchQuery, setSearchQuery] = useState("");

  const { data: memberships = [], isLoading: orgsLoading } = useQuery({
    queryKey: ["memberships"],
    queryFn: async () => {
      const res = await api.get<{ results: any[] }>("/api/organizations/memberships/");
      return res.data.results;
    },
    enabled: !!user,
  });

  const { data: notifications = [], refetch, isFetching } = useQuery<Notification[]>({
    queryKey: ["notifications"],
    queryFn: async () => {
      const res = await api.get<{ results: Notification[] }>("/api/notifications/");
      return res.data.results;
    },
    enabled: !!user,
    // Keep the unread badge live without hammering the API.
    refetchInterval: 30_000,
    refetchOnWindowFocus: true,
  });

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const submitSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchQuery.trim();
    navigate(q ? `/tickets?search=${encodeURIComponent(q)}` : "/tickets");
  };

  const markRead = async (n: Notification) => {
    if (!n.is_read) {
      await api.post(`/api/notifications/${n.id}/read/`);
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    }
    if (n.link) navigate(n.link);
  };

  const markAllRead = async () => {
    await api.post("/api/notifications/read-all/");
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
  };

  const currentOrg = memberships[0];

  return (
    <header
      className={[
        "sticky top-0 z-40 flex h-14 items-center justify-between gap-3 px-4",
        "bg-neutral-900 border-b border-neutral-800",
        "transition-shadow duration-300",
        scrolled ? "shadow-lg shadow-black/40" : "",
      ].join(" ")}
    >
      <div className="flex min-w-0 flex-1 items-center gap-2 sm:gap-3">
        <button
          onClick={onMenuToggle}
          className="shrink-0 rounded-md p-2 text-neutral-400 transition-all duration-200 hover:scale-105 hover:bg-neutral-800 hover:text-white md:hidden"
          aria-label="Open navigation menu"
          title="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>
        <form onSubmit={submitSearch} className="hidden min-w-0 flex-1 items-center gap-1 lg:flex lg:max-w-md">
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search tickets…"
            aria-label="Search tickets"
            className="min-w-0 flex-1 rounded-md border border-neutral-700 bg-neutral-950 px-3 py-2 text-sm focus:border-brand-500 focus:ring-1 focus:ring-brand-500 text-neutral-100 placeholder-neutral-500 transition-colors"
          />
          <Button size="sm" variant="outline" className="shrink-0 px-3" type="submit" title="Search tickets">
            <Search className="h-4 w-4 xl:mr-2" />
            <span className="hidden xl:inline">Search</span>
          </Button>
        </form>
        <button
          onClick={() => navigate("/tickets")}
          className="shrink-0 rounded-md p-2 text-neutral-400 transition-all duration-200 hover:scale-105 hover:bg-neutral-800 hover:text-white lg:hidden"
          aria-label="Search tickets"
          title="Search tickets"
        >
          <Search className="h-5 w-5" />
        </button>
      </div>

      <div className="flex shrink-0 items-center gap-1 sm:gap-2">
        {!orgsLoading && (
          <DropdownMenu>
            <DropdownMenuTrigger
              className="flex min-w-0 items-center gap-1.5 rounded-md px-2 py-2 text-sm font-medium text-neutral-300 transition-colors hover:bg-neutral-800"
              title={currentOrg?.name || "Organization"}
            >
              <Building2 className="h-4 w-4 shrink-0 text-neutral-400" />
              <span className="hidden max-w-36 truncate xl:inline">{currentOrg?.name || "Organization"}</span>
              <ChevronDown className="hidden h-4 w-4 shrink-0 fill-neutral-500 xl:block" />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start" className="w-56">
              <DropdownMenuLabel className="font-medium mb-1">Organizations</DropdownMenuLabel>
              {memberships.map((m) => (
                <DropdownMenuItem key={m.id}>
                  {m.name}
                </DropdownMenuItem>
              ))}
              <DropdownMenuSeparator />
              <DropdownMenuItem onSelect={() => navigate("/organizations")}>
                Manage organizations
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        )}

        <button
          onClick={() => refetch()}
          className="p-2 text-neutral-400 hover:text-brand-400 transition-all duration-200 hover:scale-110"
          title="Refresh"
        >
          <RefreshCw className={isFetching ? "h-4 w-4 animate-spin" : "h-4 w-4"} />
        </button>

        <DropdownMenu>
          <DropdownMenuTrigger
            className="relative p-2 text-neutral-400 hover:text-brand-400 transition-all duration-200 hover:scale-110"
            aria-label={`Notifications${unreadCount ? ` (${unreadCount} unread)` : ""}`}
          >
            <Bell className="h-5 w-5" />
            {unreadCount > 0 && (
              <span className="absolute top-1 right-1 flex h-5 w-5 animate-glow-pulse items-center justify-center rounded-full bg-rose-500 text-xs font-bold leading-none text-white ring-2 ring-neutral-900">
                {unreadCount > 9 ? "9+" : unreadCount}
              </span>
            )}
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-80 max-h-96 overflow-y-auto">
            <div className="flex items-center justify-between px-2 py-1.5">
              <DropdownMenuLabel className="p-0 font-medium">Notifications</DropdownMenuLabel>
              {unreadCount > 0 && (
                <button
                  onClick={markAllRead}
                  className="flex items-center gap-1 rounded px-1.5 py-1 text-xs text-brand-400 hover:bg-neutral-800 transition-colors"
                >
                  <CheckCheck className="h-3.5 w-3.5" /> Mark all read
                </button>
              )}
            </div>
            <DropdownMenuSeparator className="m-0" />
            {notifications.length === 0 && (
              <div className="px-3 py-6 text-center text-sm text-neutral-500">
                You're all caught up 🎉
              </div>
            )}
            {notifications.slice(0, 10).map((n) => (
              <button
                key={n.id}
                onClick={() => markRead(n)}
                className={[
                  "flex w-full items-start gap-2.5 px-2.5 py-2.5 text-left transition-colors hover:bg-neutral-800",
                  n.is_read ? "opacity-60" : "",
                ].join(" ")}
              >
                {!n.is_read && <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-brand-500" />}
                {n.is_read && <MailOpen className="mt-0.5 h-3.5 w-3.5 shrink-0 text-neutral-600" />}
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm text-neutral-200">{n.title}</span>
                  <span className="block truncate text-xs text-neutral-500">{n.message}</span>
                  <span className="mt-0.5 block text-xs text-neutral-600">
                    {relativeTime(n.created_at)}
                  </span>
                </span>
              </button>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>

        <DropdownMenu>
          <DropdownMenuTrigger className="flex items-center gap-2 p-1 text-neutral-400 hover:text-white rounded-full hover:bg-neutral-800 transition-colors">
            <div className="hidden xl:block text-left">
              <div className="text-sm font-medium text-neutral-200">{user?.full_name}</div>
              <div className="text-xs text-neutral-500">{user?.email}</div>
            </div>
            <div className="h-8 w-8 rounded-full bg-brand-600 flex items-center justify-center text-sm font-medium transition-transform duration-200 group-hover:scale-105">
              {user?.full_name?.charAt(0) || "U"}
            </div>
            <ChevronDown className="h-4 w-4 fill-neutral-500" />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-48">
            <DropdownMenuLabel className="font-medium">{user?.full_name}</DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={() => navigate("/profile")}>Profile</DropdownMenuItem>
            <DropdownMenuItem onSelect={() => navigate("/settings")}>Settings</DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={logout} className="text-rose-400">Sign out</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
