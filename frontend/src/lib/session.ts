import type { QueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";

export const STAFF_ROLES = ["owner", "manager", "agent"] as const;

export interface Membership {
  id: number;
  name?: string;
  slug?: string;
  user_membership_role?: string | null;
  [key: string]: unknown;
}

export interface SessionUser {
  is_platform_admin?: boolean;
}

/** Shared memberships query used by the layout guards and post-login routing. */
export const MEMBERSHIPS_QUERY_KEY = ["memberships"] as const;

export function hasStaffAccess(
  user: SessionUser | null | undefined,
  memberships: Membership[],
): boolean {
  if (user?.is_platform_admin) return true;
  return memberships.some((m) =>
    (STAFF_ROLES as readonly string[]).includes(m.user_membership_role ?? ""),
  );
}

export async function fetchMemberships(): Promise<Membership[]> {
  const res = await api.get<{ results: Membership[] }>(
    "/api/organizations/memberships/",
  );
  return res.data.results;
}

/**
 * Decide where an account should land right after authenticating:
 * staff/agents go to the staff workspace, customers to the customer portal.
 * The memberships are cached under the shared query key so the layout guards
 * reuse the result instead of issuing a second request.
 */
/**
 * Decide where an account should land right after authenticating:
 * - staff/agents → the staff workspace
 * - accounts with no organization yet (fresh staff sign-up) → onboarding on
 *   /organizations so they can create their first organization
 * - customer-only accounts → the customer portal
 * The memberships are cached under the shared query key so the layout guards
 * reuse the result instead of issuing a second request.
 */
export async function resolvePostLoginPath(
  queryClient: QueryClient,
  user: SessionUser | null | undefined,
  fallback: string,
): Promise<string> {
  try {
    const memberships = await queryClient.fetchQuery({
      queryKey: MEMBERSHIPS_QUERY_KEY,
      queryFn: fetchMemberships,
    });
    if (hasStaffAccess(user, memberships)) return "/dashboard";
    if (memberships.length === 0) return "/organizations";
    return "/portal/tickets";
  } catch {
    // If memberships can't be loaded right now, let the route guards decide
    // with a safe default instead of blocking the login.
    return fallback;
  }
}
