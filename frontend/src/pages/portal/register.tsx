import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { AlertCircle, ArrowRight } from "lucide-react";

export function PortalRegister() {
  const navigate = useNavigate();
  const { login: authLogin } = useAuth();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [step, setStep] = useState<"account" | "org" | "done">("account");

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [orgName, setOrgName] = useState("");

  const register = useMutation({
    mutationFn: async () => {
      const res = await api.post("/api/auth/register/", {
        full_name: fullName,
        email,
        password,
      });
      return res.data;
    },
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const { token, user } = await register.mutateAsync();
      authLogin(token, user);
      const orgRes = await api.post("/api/organizations/", {
        name: orgName || fullName,
        slug: (orgName || fullName).toLowerCase().replace(/\s+/g, "-"),
      });
      await api.post(`/api/organizations/${orgRes.data.id}/customers/`, {
        name: fullName,
        email,
        user_id: orgRes.data.owner,
      });
      setStep("done");
    } catch (err: any) {
      setLoading(false);
      setError(err.response?.data?.email?.[0] || err.response?.data?.detail || "Registration failed");
    }
  };

  if (step === "done") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-neutral-950 px-4">
        <Card className="w-full md:w-[420px] shadow-xl">
          <CardHeader className="text-center">
            <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-emerald-900/30 text-emerald-400 mb-4">
              <svg className="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" /></svg>
            </div>
            <CardTitle className="text-2xl font-semibold">Account created</CardTitle>
            <CardDescription>Your organization and customer profile are ready.</CardDescription>
          </CardHeader>
          <CardContent className="text-center pt-12 pb-8">
            <Button className="w-full" onClick={() => navigate("/portal/tickets")}>
              Go to my tickets <ArrowRight className="ml-2 h-4 w-4" />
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
          <CardTitle className="text-2xl font-semibold">Create customer account</CardTitle>
          <CardDescription>{step === "account" ? "Set up your login details." : "Create your organization."}</CardDescription>
        </CardHeader>
        <CardContent>
          {error && (
            <div className="mb-4 p-3 rounded-md bg-rose-900/30 border border-rose-800 text-rose-400 text-sm flex items-center gap-2">
              <AlertCircle className="h-4 w-4" /> {error}
            </div>
          )}
          <form onSubmit={handleSubmit} className="space-y-4">
            {step === "account" && (
              <>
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
                </div>
              </>
            )}
            {step === "org" && (
              <div className="space-y-2">
                <Label htmlFor="org_name">Organization name</Label>
                <Input id="org_name" required value={orgName} onChange={(e) => setOrgName(e.target.value)} />
              </div>
            )}
            <Button type="submit" className="w-full" disabled={loading}>
              {loading ? "Processing…" : step === "account" ? "Continue" : "Finish setup"}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
