import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { resolvePostLoginPath } from "@/lib/session";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { AlertCircle, ArrowRight } from "lucide-react";

export function LoginPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { login: authLogin } = useAuth();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const login = useMutation({
    mutationFn: async () => {
      const res = await api.post("/api/auth/login/", { email, password });
      return res.data;
    },
    onSuccess: async (data) => {
      authLogin(data.token, data.user);
      // Staff land in the workspace; customer accounts are sent to the portal
      // instead of the staff dashboard.
      const destination = await resolvePostLoginPath(
        queryClient,
        data.user,
        "/dashboard",
      );
      navigate(destination);
    },
    onError: () => {
      setError("Invalid email or password.");
      setLoading(false);
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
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
          {error && (
            <div className="mb-4 p-3 rounded-md bg-rose-900/30 border border-rose-800 text-rose-400 text-sm flex items-center gap-2">
              <AlertCircle className="h-4 w-4" /> {error}
            </div>
          )}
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
              <a href="/portal/login" className="text-brand-400 hover:underline">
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
