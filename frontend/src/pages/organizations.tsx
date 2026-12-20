import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { getApiErrorMessage } from "@/lib/errors";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Settings, Plus } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";

export function OrganizationsPage() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");

  const { data: memberships = [], isLoading } = useQuery({
    queryKey: ["memberships"],
    queryFn: async () => {
      const res = await api.get("/api/organizations/memberships/");
      return res.data.results;
    },
  });

  const createOrg = useMutation({
    mutationFn: async () => {
      const res = await api.post("/api/organizations/", { name, slug });
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["memberships"] });
      setName("");
      setSlug("");
      setCreating(false);
      setError("");
    },
    onError: (e: unknown) => {
      setCreating(false);
      setError(getApiErrorMessage(e, "Failed to create organization"));
    },
  });

  if (isLoading)
    return (
      <div className="space-y-4 animate-fade-in" aria-busy="true">
        <Skeleton className="h-8 w-44" />
        <Skeleton className="h-64 rounded-xl" />
      </div>
    );

  return (
    <div className="space-y-4">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <Settings className="h-5 w-5 text-brand-400" />
          <h1 className="text-xl font-semibold tracking-tight">Organizations</h1>
        </div>
        <div className="flex items-center gap-2">
          <div className="relative flex-1 md:w-64">
            <Plus className="absolute left-3 top-3 h-4 w-4 text-neutral-500" />
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Organization name" className="pl-10" />
          </div>
          <div className="relative flex-1 md:w-48">
            <Input value={slug} onChange={(e) => setSlug(e.target.value)} placeholder="slug" />
          </div>
          <Button disabled={creating || !name.trim() || !slug.trim()} onClick={() => createOrg.mutate()}>
            Create
          </Button>
          {error && <span className="text-xs text-rose-400">{error}</span>}
        </div>
      </div>

      <h2 className="text-sm font-semibold text-neutral-400 uppercase tracking-wider">Your organizations</h2>
      <div className="rounded-xl border border-neutral-800 bg-neutral-900 shadow overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Name</TableHead>
              <TableHead className="w-32">Slug</TableHead>
              <TableHead className="w-32">Your role</TableHead>
              <TableHead className="w-24">Members</TableHead>
              <TableHead>Status</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {memberships.map((m: any) => {
              const org = m;
              return (
                <TableRow key={org.id}>
                  <TableCell className="font-medium">{org.name}</TableCell>
                  <TableCell className="text-sm font-mono text-neutral-400">{org.slug}</TableCell>
                  <TableCell className="text-sm">
                    <Badge variant="secondary">{m.user_membership_role}</Badge>
                  </TableCell>
                  <TableCell className="text-sm text-right">{m.member_count || "—"}</TableCell>
                  <TableCell className="text-sm">
                    <Badge variant={org.is_active ? "secondary" : "outline"}>
                      {org.is_active ? "Active" : "Inactive"}
                    </Badge>
                  </TableCell>
                </TableRow>
              );
            })}
            {memberships.length === 0 && (
              <TableRow>
                <TableCell colSpan={5} className="text-center text-neutral-500 py-8">
                  You are not a member of any organization yet.
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
