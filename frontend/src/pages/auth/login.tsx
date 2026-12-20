import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { resolveStaffPostLoginPath } from "@/lib/session";
import {
  getLoginErrorMessage,
  getPortalMismatch,
  type PortalMismatch,
} from "@/lib/errors";
import { portalLoginPath } from "@/lib/portal";
import { PortalLoginError } from "@/components/auth/PortalLoginError";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { ArrowRight } from "lucide-react";

export function LoginPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const { login: authLogin } = useAuth();
  const [error, setError] = useState("");
  const [mismatch, setMismatch] = useState<PortalMismatch | null>(null);
  const [loading, setLoading] = useState(false);

  const [email, setEmail] = useState(() => searchParams.get("email") ?? "");
  const [password, setPassword] = useState("");

  const login = useMutation({
    mutationFn: async () => {
      const res = await api.post("/api/auth/login/", {
        email,
        password,
        portal: "staff",
      });
      return res.data;
    },
    onSuccess: async (data) => {
      authLogin(data.token, data.user);
      // Staff credentials stay in the staff workspace; the backend rejects
      // customer-only accounts before a token is issued.
      const destination = await resolveStaffPostLoginPath(
        queryClient,
        data.user,
        "/organizations",
      );
      navigate(destination);
    },
    onError: (err) => {
      const portalMismatch = getPortalMismatch(err);
      setMismatch(portalMismatch);
      setError(
        portalMismatch ? "" : getLoginErrorMessage(err),
      );
    },
    onSettled: () => {
      setLoading(false);
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMismatch(null);
    setLoading(true);
    login.mutate();
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-neutral-950 px-4">
      <Card className="w-full md:w-[420px] shadow-xl">
        <CardHeader className="text-center">
          <CardTitle className="text-2xl font-semibold">Sign in to Resolve</CardTitle>
          <CardDescription>Access your support workspace</CardDescription>
        </CardHeader>
        <CardContent>
          <PortalLoginError
            message={mismatch?.message ?? error}
            email={email}
            suggestedPortal={mismatch?.suggestedPortal ?? null}
          />
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="email">Email address</Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">Password</Label>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            <Button
              type="submit"
              className="w-full"
              disabled={loading}
            >
              {loading ? (
                <span className="flex items-center gap-2">Signing in…</span>
              ) : (
                <span className="flex items-center gap-2">Sign in <ArrowRight className="h-4 w-4" /></span>
              )}
            </Button>
          </form>
          <p className="mt-6 text-xs text-center text-neutral-500">
            Don't have an account?{" "}
            <a href="/register" className="text-brand-400 hover:underline">
              Create one
            </a>
          </p>
        </CardContent>
        <CardFooter className="flex flex-col items-center gap-3 text-xs text-neutral-500">
          <p>
            Forgot password?{" "}
            <a href="/forgot-password" className="text-brand-400 hover:underline">
              Reset it
            </a>
          </p>
          <div className="w-full border-t border-neutral-800 pt-3 text-center">
            <p className="text-neutral-400">Are you a customer?</p>
            <p className="mt-1">
              <a
                href={portalLoginPath("customer", email)}
                className="text-brand-400 hover:underline"
              >
                Customer sign in
              </a>
              {" · "}
              <a href="/portal/register" className="text-brand-400 hover:underline">
                Create a customer account
              </a>
            </p>
          </div>
        </CardFooter>
      </Card>
    </div>
  );
}
