import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { User, ShieldCheck, Building, Mail } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";

export function ProfilePage() {
  const { data: user, isLoading } = useQuery({
    queryKey: ["user"],
    queryFn: async () => {
      const res = await api.get("/api/auth/me/");
      return res.data;
    },
  });

  if (isLoading)
    return (
      <div className="space-y-4 animate-fade-in" aria-busy="true">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-48 rounded-xl" />
      </div>
    );
  if (!user) return null;

  return (
    <div className="max-w-2xl space-y-6">
      <div className="flex items-center gap-2">
        <User className="h-5 w-5 text-brand-400" />
        <h1 className="text-xl font-semibold tracking-tight">Profile</h1>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Account</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center gap-4 text-sm">
            <div className="h-10 w-10 rounded-full bg-neutral-800 flex items-center justify-center text-lg font-medium">
              {user.full_name.charAt(0)}
            </div>
            <div>
              <div className="font-medium text-neutral-200">{user.full_name}</div>
              <div className="text-sm text-neutral-500 font-mono">{user.email}</div>
            </div>
            <Badge variant="secondary">{user.is_platform_admin ? "Platform administrator" : "Organization member"}</Badge>
          </div>
          <div className="border-t border-neutral-800 pt-4 space-y-3">
            <div className="flex items-center gap-3">
              <ShieldCheck className="h-5 w-5 text-neutral-500" />
              <div>
                <div className="text-sm font-medium text-neutral-300">Account status</div>
                <div className="text-sm text-emerald-400">{user.is_active ? "Active" : "Inactive"}</div>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <Mail className="h-5 w-5 text-neutral-500" />
              <div>
                <div className="text-sm font-medium text-neutral-300">Email</div>
                <div className="text-sm text-neutral-200 font-mono">{user.email}</div>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <Building className="h-5 w-5 text-neutral-500" />
              <div>
                <div className="text-sm font-medium text-neutral-300">Organizations</div>
                <div className="text-sm text-neutral-200">{user.organization_ids.length} organization(s)</div>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
