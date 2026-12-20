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
