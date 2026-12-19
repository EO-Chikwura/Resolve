import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Settings, User, Lock } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";

export function SettingsPage() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState("organization");

  const { data: memberships = [], isLoading } = useQuery({
    queryKey: ["memberships"],
    queryFn: async () => {
      const res = await api.get("/api/organizations/memberships/");
      return res.data.results;
    },
  });

  const org = memberships[0];
  const role = memberships[0]?.user_membership_role;

  const [orgName, setOrgName] = useState(org?.name || "");
  const [orgEmail, setOrgEmail] = useState(org?.email || "");

  const updateOrg = useMutation({
    mutationFn: async () => {
      const res = await api.patch(`/api/organizations/${org?.id}/`, { name: orgName, email: orgEmail });
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["memberships"] });
    },
  });

  // Profile
  const [pName, setPName] = useState(user?.full_name || "");
  const pEmail = user?.email || "";
  const updateProfile = useMutation({
    mutationFn: async () => {
      const res = await api.patch("/api/auth/me/", { full_name: pName });
      return res.data;
    },
    onSuccess: (data) => {
      queryClient.setQueryData(["user"], data);
    },
  });

  // Password
  const [oldPwd, setOldPwd] = useState("");
  const [newPwd, setNewPwd] = useState("");
  const changePwd = useMutation({
    mutationFn: async () => {
      const res = await api.post("/api/auth/change-password/", { old_password: oldPwd, new_password: newPwd });
      return res.data;
    },
  });

  if (isLoading)
    return (
      <div className="space-y-4 animate-fade-in" aria-busy="true">
        <Skeleton className="h-8 w-44" />
        <Skeleton className="h-72 rounded-xl" />
      </div>
    );

  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex items-center gap-2">
        <Settings className="h-5 w-5 text-brand-400" />
        <h1 className="text-xl font-semibold tracking-tight">Settings</h1>
      </div>

      <Tabs
        value={activeTab}
        onValueChange={setActiveTab}
        className="w-full max-w-xl"
      >
        <TabsList>
          <TabsTrigger value="organization">Organization</TabsTrigger>
          <TabsTrigger value="profile">Profile</TabsTrigger>
          <TabsTrigger value="password">Password</TabsTrigger>
        </TabsList>

        <TabsContent value="organization" className="mt-4">
          <Card>
            <CardHeader>
              <CardTitle>Organization settings</CardTitle>
              {role === "customer" && (
                <p className="text-sm text-neutral-500">View-only: you are a customer of this organization.</p>
              )}
            </CardHeader>
            <CardContent className="space-y-4">
              {!role || role === "customer" ? null : (
                <>
                  <div className="space-y-2">
                    <label className="text-sm font-medium text-neutral-300">Organization name</label>
                    <Input
                      disabled={role !== "owner" && role !== "manager"}
                      value={orgName}
                      onChange={(e) => setOrgName(e.target.value)}
                    />
                  </div>
                  <div className="space-y-2">
                    <label className="text-sm font-medium text-neutral-300">Email</label>
                    <Input
                      disabled={role !== "owner" && role !== "manager"}
                      value={orgEmail}
                      onChange={(e) => setOrgEmail(e.target.value)}
                    />
                  </div>
                  <Button
                    disabled={updateOrg.isPending || role === "customer"}
                    onClick={() => updateOrg.mutate()}
                  >
                    Save changes
                  </Button>
                </>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="profile" className="mt-4">
          <Card>
            <CardHeader>
              <CardTitle>Profile settings</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <label className="text-sm font-medium text-neutral-300">Full name</label>
                <Input value={pName} onChange={(e) => setPName(e.target.value)} />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-neutral-300">Email</label>
                <Input value={pEmail} disabled readOnly className="bg-neutral-900/50" />
                <p className="text-xs text-neutral-500">Email cannot be changed from here.</p>
              </div>
              <Button onClick={() => updateProfile.mutate()} disabled={updateProfile.isPending}>
                <User className="mr-2 h-4 w-4" /> Save profile
              </Button>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="password" className="mt-4">
          <Card>
            <CardHeader>
              <CardTitle>Password management</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <label className="text-sm font-medium text-neutral-300">Current password</label>
                <Input type="password" value={oldPwd} onChange={(e) => setOldPwd(e.target.value)} />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-neutral-300">New password</label>
                <Input type="password" value={newPwd} onChange={(e) => setNewPwd(e.target.value)} />
              </div>
              <Button onClick={() => changePwd.mutate()} disabled={changePwd.isPending}>
                <Lock className="mr-2 h-4 w-4" /> Change password
              </Button>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
