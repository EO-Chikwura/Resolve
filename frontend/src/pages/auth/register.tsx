import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { getApiErrorMessage } from "@/lib/errors";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { AlertCircle, ArrowRight } from "lucide-react";

export function RegisterPage() {
  const navigate = useNavigate();
  const { login: authLogin } = useAuth();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const register = useMutation({
    mutationFn: async () => {
      const res = await api.post("/api/auth/register/", {
        full_name: fullName,
        email,
        password,
      });
      return res.data;
    },
    onSuccess: (data) => {
      authLogin(data.token, data.user);
      navigate("/organizations");
    },
    onError: (e: unknown) => {
      setLoading(false);
      setError(getApiErrorMessage(e, "Registration failed"));
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    register.mutate();
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-neutral-950 px-4">
      <Card className="w-full md:w-[420px] shadow-xl">
        <CardHeader className="text-center">
          <CardTitle className="text-2xl font-semibold">Create your account</CardTitle>
          <CardDescription>Set up your organization on Resolve</CardDescription>
        </CardHeader>
        <CardContent>
          {error && (
            <div className="mb-4 p-3 rounded-md bg-rose-900/30 border border-rose-800 text-rose-400 text-sm flex items-center gap-2">
              <AlertCircle className="h-4 w-4" /> {error}
            </div>
          )}
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="full_name">Full name</Label>
              <Input id="full_name" autoComplete="name" required value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="email">Email address</Label>
              <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">Password</Label>
              <Input id="password" type="password" autoComplete="new-password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} />
              <p className="text-xs text-neutral-500">Minimum 8 characters</p>
            </div>
            <Button type="submit" className="w-full" disabled={loading}>
              {loading ? <span>Creating account…</span> : <span className="flex items-center gap-2">Create account <ArrowRight className="h-4 w-4" /></span>}
            </Button>
          </form>
          <p className="mt-6 text-xs text-center text-neutral-500">
            Already have an account?{" "}
            <a href="/login" className="text-brand-400 hover:underline">
              Sign in
            </a>
          </p>
        </CardContent>
        <CardFooter className="flex flex-col items-center gap-2 text-xs text-neutral-500 p-4">
          <p>After registering, you&rsquo;ll create your first organization.</p>
          <div className="w-full border-t border-neutral-800 pt-3 text-center">
            <p className="text-neutral-400">
              Looking for customer support?{" "}
              <a href="/portal/register" className="text-brand-400 hover:underline">
                Create a customer account
              </a>
              {" or "}
              <a href="/portal/login" className="text-brand-400 hover:underline">
                customer sign in
              </a>
            </p>
          </div>
        </CardFooter>
      </Card>
    </div>
  );
}
