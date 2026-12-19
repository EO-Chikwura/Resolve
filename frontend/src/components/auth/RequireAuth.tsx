import { useEffect } from "react";
import { navigate } from "@/lib/navigator";
import { useAuth } from "@/context/AuthContext";
import { getToken } from "@/lib/api";
import { Skeleton } from "@/components/ui/skeleton";

export function RequireAuth({
  children,
  redirectTo = "/login",
}: {
  children: React.ReactNode;
  redirectTo?: string;
}) {
  const { isLoading } = useAuth();
  // Read the token fresh from storage so a login that just happened
  // (before AuthProvider re-renders) is never mistaken for a session loss.
  const token = getToken();

  useEffect(() => {
    if (!isLoading && !token) {
      navigate(redirectTo);
    }
  }, [isLoading, token, redirectTo]);

  if (isLoading) return <Skeleton className="h-24 w-24" />;
  if (!token) return null;
  return <>{children}</>;
}
