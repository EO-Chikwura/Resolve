import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { ArrowLeft, AlertCircle } from "lucide-react";

export function ForgotPasswordPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const request = useMutation({
    mutationFn: async () => {
      const res = await api.post("/api/auth/password-reset/request/", { email });
      return res.data;
    },
    onSuccess: () => setSent(true),
    onError: () => setError("Request failed. Please try again."),
    onSettled: () => setLoading(false),
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    request.mutate();
  };

  if (sent) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-neutral-950 px-4">
        <Card className="w-full md:w-[420px] shadow-xl">
          <CardHeader className="text-center">
            <CardTitle className="text-2xl font-semibold">Check your email</CardTitle>
            <CardDescription>A password reset link has been sent if an account exists for that address.</CardDescription>
          </CardHeader>
          <CardContent className="text-center pt-12 pb-8">
            <Button className="w-full" onClick={() => navigate("/login")}>
              <ArrowLeft className="mr-2 h-4 w-4" /> Back to sign in
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-neutral-950 px-4">
      <Card className="w-full md:w-[420px] shadow-xl">
        <CardHeader className="text-center">
          <CardTitle className="text-2xl font-semibold">Forgot password?</CardTitle>
          <CardDescription>Enter your email and we&rsquo;ll send a reset link.</CardDescription>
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
              <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <Button type="submit" className="w-full" disabled={loading}>
              {loading ? "Sending…" : "Send reset link"}
            </Button>
          </form>
        </CardContent>
        <CardFooter className="flex justify-center text-xs text-neutral-500">
          Remembered your password?{" "}
          <a href="/login" className="text-brand-400 hover:underline">Sign in</a>
        </CardFooter>
      </Card>
    </div>
  );
}
