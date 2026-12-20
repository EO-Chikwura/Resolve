import { AlertCircle, ArrowRight } from "lucide-react";
import { portalLoginPath, type PortalName } from "@/lib/portal";

interface PortalLoginErrorProps {
  message: string;
  email: string;
  suggestedPortal: PortalName | null;
}

export function PortalLoginError({
  message,
  email,
  suggestedPortal,
}: PortalLoginErrorProps) {
  if (!message) return null;

  const isMismatch = suggestedPortal !== null;
  return (
    <div
      role="alert"
      className={
        isMismatch
          ? "mb-4 rounded-md border border-amber-800 bg-amber-900/30 p-3 text-sm text-amber-200"
          : "mb-4 rounded-md border border-rose-800 bg-rose-900/30 p-3 text-sm text-rose-400"
      }
    >
      <div className="flex items-start gap-2">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
        <div className={isMismatch ? "space-y-2" : undefined}>
          <p>{message}</p>
          {suggestedPortal && (
            <a
              href={portalLoginPath(suggestedPortal, email)}
              className="inline-flex items-center gap-1 font-medium text-brand-400 underline underline-offset-4 hover:text-brand-300"
            >
              {suggestedPortal === "staff"
                ? "Go to staff sign in"
                : "Go to customer sign in"}
              <ArrowRight className="h-3.5 w-3.5" />
            </a>
          )}
        </div>
      </div>
    </div>
  );
}
