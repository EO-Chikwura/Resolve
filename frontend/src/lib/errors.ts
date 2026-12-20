/** Extract the most relevant DRF error message from an axios failure. */
export function getApiErrorMessage(error: unknown, fallback: string): string {
  const data = (error as { response?: { data?: unknown } } | null)?.response?.data;
  if (!data || typeof data === "string") return fallback;

  if (typeof data === "object") {
    const record = data as Record<string, unknown>;
    const detail = record.detail;
    if (typeof detail === "string" && detail) return detail;
    if (Array.isArray(detail) && typeof detail[0] === "string") return detail[0];

    for (const key of [
      "email",
      "password",
      "full_name",
      "slug",
      "name",
      "non_field_errors",
    ]) {
      const value = record[key];
      if (typeof value === "string" && value) return value;
      if (Array.isArray(value) && typeof value[0] === "string") return value[0];
    }

    for (const value of Object.values(record)) {
      if (typeof value === "string" && value) return value;
      if (Array.isArray(value) && typeof value[0] === "string") return value[0];
    }
  }

  return fallback;
}

export interface PortalMismatch {
  message: string;
  suggestedPortal: "staff" | "customer";
}

/** Return account-type mismatch details only for the backend's 403 response. */
export function getPortalMismatch(error: unknown): PortalMismatch | null {
  const response = (
    error as { response?: { status?: number; data?: unknown } } | null
  )?.response;
  if (!response || response.status !== 403) return null;

  const data = response.data;
  if (!data || typeof data !== "object") return null;
  const record = data as Record<string, unknown>;
  if (record.code !== "portal_mismatch") return null;

  const suggested = record.suggested_portal;
  if (suggested !== "staff" && suggested !== "customer") return null;

  const detail =
    typeof record.detail === "string" && record.detail ? record.detail : null;
  const fallback =
    suggested === "staff"
      ? "This email is registered for the staff portal. Please sign in through the staff portal to access your account."
      : "This email is registered for the customer portal. Please sign in through the customer portal to access your account.";

  return {
    message: detail ?? fallback,
    suggestedPortal: suggested,
  };
}

/** Human-friendly login error that distinguishes network/server failures. */
export function getLoginErrorMessage(error: unknown): string {
  const response = (
    error as { response?: { status?: number; data?: unknown } } | null
  )?.response;
  if (!response) {
    return "Unable to connect to the server. Please check your connection and try again.";
  }
  const status = response.status ?? 0;
  if (status >= 500 || status === 0) {
    return "Something went wrong while signing in. Please try again.";
  }
  if (status === 429) {
    return getApiErrorMessage(
      error,
      "Too many attempts. Please try again later.",
    );
  }
  if (status === 403) {
    return getApiErrorMessage(
      error,
      "This account cannot sign in through this portal.",
    );
  }
  return getApiErrorMessage(error, "Invalid email or password.");
}
