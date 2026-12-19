import { useLocation, NavLink } from "react-router-dom";
import { ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

const crumbLabels: Record<string, string> = {
  "/dashboard": "Dashboard",
  "/tickets": "Tickets",
  "/tickets/new": "New ticket",
  "/customers": "Customers",
  "/teams": "Teams",
  "/organizations": "Organization",
  "/settings": "Settings",
  "/profile": "Profile",
};

export function Breadcrumbs({ className }: { className?: string }) {
  const location = useLocation();
  const pathname = location.pathname;

  let crumbs: { label: string; href: string }[] = [];
  if (pathname.startsWith("/tickets/") && pathname !== "/tickets") {
    const ref = pathname.split("/")[2];
    crumbs = [
      { label: "Tickets", href: "/tickets" },
      { label: ref, href: pathname },
    ];
  } else if (pathname.startsWith("/customers/")) {
    crumbs = [
      { label: "Customers", href: "/customers" },
      { label: pathname.split("/")[2], href: pathname },
    ];
  } else if (pathname.startsWith("/teams/")) {
    crumbs = [
      { label: "Teams", href: "/teams" },
      { label: pathname.split("/")[2], href: pathname },
    ];
  } else {
    const label = crumbLabels[pathname];
    if (label) crumbs = [{ label, href: pathname }];
  }

  if (crumbs.length === 0) return null;

  return (
    <nav className={cn("flex items-center gap-1 text-xs text-neutral-500", className)} aria-label="Breadcrumb">
      {crumbs.map((crumb, i) => {
        const last = i === crumbs.length - 1;
        return (
          <span key={crumb.href} className="flex items-center gap-1">
            {i > 0 && <ChevronRight className="h-3 w-3" />}
            {last ? (
              <span className="text-neutral-300">{crumb.label}</span>
            ) : (
              <NavLink to={crumb.href} className="hover:text-white transition-colors">
                {crumb.label}
              </NavLink>
            )}
          </span>
        );
      })}
    </nav>
  );
}
