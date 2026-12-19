import { useEffect, useRef, useState } from "react";
import { Navigate, Outlet, Link, useLocation } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { Sidebar } from "./Sidebar";
import { TopNav } from "./TopNav";
import { Breadcrumbs } from "./Breadcrumbs";
import { useAuth } from "@/context/AuthContext";
import {
  MEMBERSHIPS_QUERY_KEY,
  fetchMemberships,
  hasStaffAccess,
  type Membership,
} from "@/lib/session";
import { cn } from "@/lib/utils";

const drawerLinks = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/tickets", label: "Tickets" },
  { href: "/customers", label: "Customers" },
  { href: "/teams", label: "Teams" },
  { href: "/organizations", label: "Organization" },
  { href: "/profile", label: "Profile" },
];

export function Layout() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const [mobileDrawer, setMobileDrawer] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const mainRef = useRef<HTMLElement>(null);

  // Shared with TopNav ("memberships" key) — used to bounce customer accounts
  // to the portal instead of showing them staff pages that would 403.
  const { data: memberships = [], isSuccess: membershipsLoaded, isError: membershipsFailed } = useQuery<Membership[]>({
    queryKey: MEMBERSHIPS_QUERY_KEY,
    queryFn: fetchMemberships,
    enabled: !!user,
    staleTime: 60_000,
  });

  const isStaff = hasStaffAccess(user, memberships);

  // The TopNav hamburger is mobile-only; desktop navigation expands on hover.
  const handleMenuToggle = () => {
    setMobileDrawer((prev) => !prev);
  };

  // Track scroll position of the content region (the window itself never
  // scrolls) so the header can add its elevation shadow.
  useEffect(() => {
    const el = mainRef.current;
    if (!el) return;
    const onScroll = () => setScrolled(el.scrollTop > 4);
    onScroll();
    el.addEventListener("scroll", onScroll, { passive: true });
    return () => el.removeEventListener("scroll", onScroll);
  }, []);

  if (!membershipsLoaded && !membershipsFailed) {
    return (
      <div className="flex h-screen items-center justify-center bg-neutral-950 text-neutral-100">
        <Loader2 className="h-6 w-6 animate-spin text-neutral-500" />
        <span className="sr-only">Checking access…</span>
      </div>
    );
  }
  // Customer-only accounts belong in the portal. Accounts with no membership
  // yet (fresh staff sign-up) are sent to the organization setup page, never
  // to the dashboard or other staff pages that require an organization.
  if (membershipsLoaded && memberships.length > 0 && !isStaff) {
    return <Navigate to="/portal/tickets" replace />;
  }
  if (
    membershipsLoaded &&
    memberships.length === 0 &&
    !isStaff &&
    location.pathname !== "/organizations"
  ) {
    return <Navigate to="/organizations" replace />;
  }

  return (
    <div className="flex h-screen bg-neutral-950 text-neutral-100 overflow-hidden">
      <Sidebar onLogout={logout} />
      {mobileDrawer && (
        <div
          className="fixed inset-0 z-50 bg-neutral-950/95 backdrop-blur-sm md:hidden animate-fade-in"
          onClick={() => setMobileDrawer(false)}
        >
          <div className="absolute top-0 right-0 p-4">
            <button
              onClick={() => setMobileDrawer(false)}
              className="text-neutral-400 hover:text-white transition-colors"
            >
              Close
            </button>
          </div>
          <nav className="p-4 space-y-2">
            {drawerLinks.map((n, i) => (
              <Link
                key={n.href}
                to={n.href}
                onClick={() => setMobileDrawer(false)}
                style={{ animationDelay: `${i * 45}ms` }}
                className="block px-4 py-3 rounded-md text-neutral-300 hover:bg-neutral-800 hover:text-white hover:translate-x-1 transition-all duration-200 animate-fade-in-left"
              >
                {n.label}
              </Link>
            ))}
          </nav>
        </div>
      )}
      <div
        className={cn(
          "flex-1 flex flex-col overflow-hidden min-w-0",
          // Reserve the collapsed rail width on desktop; the hover-expanded
          // sidebar overlays content instead of reflowing the page.
          "md:ml-16",
        )}
      >
        <TopNav onMenuToggle={handleMenuToggle} scrolled={scrolled} />
        <main ref={mainRef} className="flex-1 overflow-y-auto p-6 relative">
          <Breadcrumbs className="mb-4" />
          <div key={location.pathname} className="animate-fade-in">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
