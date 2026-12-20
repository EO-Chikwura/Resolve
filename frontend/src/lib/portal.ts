export type PortalName = "staff" | "customer";

/** Build the alternate portal sign-in URL while carrying only the email. */
export function portalLoginPath(portal: PortalName, email?: string): string {
  const base = portal === "staff" ? "/login" : "/portal/login";
  const trimmed = (email ?? "").trim();
  return trimmed ? `${base}?email=${encodeURIComponent(trimmed)}` : base;
}
