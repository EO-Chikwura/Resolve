import { Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { getToken } from "@/lib/api";
import { Ticket, LogOut } from "lucide-react";
import { cn } from "@/lib/utils";

export function PortalLayout() {
  const { logout } = useAuth();
  const navigate = useNavigate();

  return (
    <div className="flex h-screen flex-col bg-neutral-950 text-neutral-100">
      <header className="border-b border-neutral-800 bg-neutral-900/80 backdrop-blur px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Ticket className="h-5 w-5 text-brand-400" />
          <span className="font-semibold tracking-tight">Resolve Support</span>
        </div>
        <div className="hidden md:flex items-center gap-4">
          <a
            href="/portal/tickets"
            onClick={(e) => { e.preventDefault(); navigate("/portal/tickets"); }}
            className={cn("text-sm font-medium", "text-neutral-300 hover:text-white")}
          >
            My tickets
          </a>
          <a
            href="/portal/tickets/new"
            onClick={(e) => { e.preventDefault(); navigate("/portal/tickets/new"); }}
            className={cn("text-sm font-medium", "text-neutral-300 hover:text-white")}
          >
            New ticket
          </a>
        </div>
        <div className="flex items-center gap-3">
          {getToken() && (
            <button
              onClick={logout}
              className="flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium text-neutral-400 hover:text-white hover:bg-neutral-800"
            >
              <LogOut className="h-4 w-4" /> Sign out
            </button>
          )}
        </div>
      </header>
      <main className="flex-1 overflow-y-auto p-6">
        <Outlet />
      </main>
    </div>
  );
}
