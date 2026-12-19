import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Briefcase, Plus, UserMinus } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

export function TeamsPage() {
  const queryClient = useQueryClient();

  const { data: memberships = [], isLoading: loadingOrgs } = useQuery({
    queryKey: ["memberships"],
    queryFn: async () => {
      const res = await api.get("/api/organizations/memberships/");
      return res.data.results;
    },
  });

  const orgId = memberships[0]?.id;
  const userRole = memberships[0]?.user_membership_role;

  const { data: teams = [], isLoading } = useQuery({
    queryKey: ["teams", orgId],
    queryFn: async () => {
      const res = await api.get(`/api/organizations/${orgId}/teams/`);
      return res.data.results;
    },
    enabled: !!orgId,
  });

  const { data: members = [] } = useQuery({
    queryKey: ["org-members", orgId],
    queryFn: async () => {
      const res = await api.get(`/api/organizations/${orgId}/memberships/`);
      return res.data.results;
    },
    enabled: !!orgId,
  });

  const { data: teamMembers = {} } = useQuery({
    queryKey: ["team-members", orgId, teams.map((t: any) => t.id).join(",")],
    queryFn: async () => {
      const entries = await Promise.all(
        teams.map(async (t: any) => {
          const res = await api.get(`/api/organizations/${orgId}/teams/${t.id}/members/`);
          return [t.id, res.data.results] as const;
        }),
      );
      return Object.fromEntries(entries) as Record<number, any[]>;
    },
    enabled: !!orgId && teams.length > 0,
  });

  const staff = members.filter((m: any) => m.role !== "customer");

  const [newTeamName, setNewTeamName] = useState("");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState("");

  const createTeam = useMutation({
    mutationFn: async () => {
      const res = await api.post(`/api/organizations/${orgId}/teams/`, {
        name: newTeamName,
      });
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["teams"] });
      setNewTeamName("");
      setCreating(false);
      setCreateError("");
    },
    onError: (e: any) => {
      setCreating(false);
      setCreateError(e.response?.data?.detail || "Failed to create team");
    },
  });

  const addMember = useMutation({
    mutationFn: async ({ teamId, userId }: { teamId: number; userId: number }) => {
      const res = await api.post(
        `/api/organizations/${orgId}/teams/${teamId}/members/`,
        { user_id: userId, role: "member" }
      );
      return res.data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["teams"] }),
  });

  const removeMember = useMutation({
    mutationFn: async ({ teamId, membershipId }: { teamId: number; membershipId: number }) => {
      await api.delete(`/api/organizations/${orgId}/teams/${teamId}/members/${membershipId}/`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["teams"] }),
  });

  if (loadingOrgs)
    return (
      <div className="space-y-3 animate-fade-in" aria-busy="true">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-4 w-64" />
      </div>
    );
  if (!orgId) return <div className="text-neutral-500">No organization selected.</div>;
  if (isLoading)
    return (
      <div className="grid gap-4 md:grid-cols-2 animate-fade-in" aria-busy="true">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-44 rounded-xl" style={{ animationDelay: `${i * 80}ms` }} />
        ))}
      </div>
    );

  const canManage = userRole === "owner" || userRole === "manager";

  return (
    <div className="space-y-4">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <Briefcase className="h-5 w-5 text-brand-400" />
          <h1 className="text-xl font-semibold tracking-tight">Teams</h1>
        </div>
        <div className="flex items-center gap-2">
          {canManage && (
            <div className="relative flex-1 md:w-64">
              <Plus className="absolute left-3 top-3 h-4 w-4 text-neutral-500" />
              <Input
                value={newTeamName}
                onChange={(e) => setNewTeamName(e.target.value)}
                placeholder="New team name"
                className="pl-10"
              />
            </div>
          )}
          {canManage && (
            <Button
              disabled={creating || !newTeamName.trim()}
              onClick={() => createTeam.mutate()}
            >
              Create team
            </Button>
          )}
          {createError && (
            <span className="text-xs text-rose-400">{createError}</span>
          )}
        </div>
      </div>

      {teams.length === 0 && (
        <div className="p-8 text-center text-neutral-500">
          No teams yet. {canManage && "Create your first team above."}
        </div>
      )}

      <div className="space-y-3">
        {teams.map((team: any) => (
          <div key={team.id} className="rounded-xl border border-neutral-800 bg-neutral-900 shadow overflow-hidden">
            <div className="flex items-center justify-between gap-2 border-b border-neutral-800 bg-neutral-800/50 p-4">
              <div className="flex min-w-0 flex-wrap items-center gap-2">
                <span className="min-w-0 truncate font-semibold" title={team.name}>
                  {team.name}
                </span>
                <Badge variant="secondary" className="shrink-0">{team.member_count} members</Badge>
                <Badge variant={team.open_ticket_count > 0 ? "default" : "secondary"} className="shrink-0">{team.open_ticket_count} open</Badge>
              </div>
            </div>
            <div className="p-4">
              <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3 items-center">
                {(teamMembers[team.id] || []).map((m: any) => (
                  <div
                    key={m.id}
                    className="flex min-w-0 items-center gap-2.5 rounded-md border border-neutral-800/60 bg-neutral-800/40 px-3 py-2 text-sm"
                  >
                    <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-neutral-700 text-[10px] font-semibold">
                      {m.user.full_name.charAt(0)}
                    </div>
                    <div className="min-w-0 flex-1 leading-tight">
                      <div className="truncate font-medium text-neutral-200" title={m.user.full_name}>
                        {m.user.full_name}
                      </div>
                      <div className="truncate text-[11px] capitalize text-neutral-500">{m.role}</div>
                    </div>
                    {canManage && (
                      <button
                        onClick={() => removeMember.mutate({ teamId: team.id, membershipId: m.id })}
                        className="shrink-0 rounded p-1 text-rose-400 transition-colors hover:bg-rose-500/10 hover:text-rose-300"
                        title="Remove from team"
                        aria-label={`Remove ${m.user.full_name} from ${team.name}`}
                      >
                        <UserMinus className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                ))}
                {canManage && staff.length > 0 && (
                  <div className="flex items-center gap-2">
                    <Select
                      value=""
                      onValueChange={(v) => {
                        if (v) addMember.mutate({ teamId: team.id, userId: Number(v) });
                      }}
                    >
                      <SelectTrigger className="w-full">
                        <SelectValue placeholder="Add member" />
                      </SelectTrigger>
                      <SelectContent>
                        {staff
                          .filter((s: any) => !(teamMembers[team.id] || []).some((tm: any) => tm.user.id === s.user.id))
                          .map((s: any) => (
                            <SelectItem key={s.user.id} value={String(s.user.id)}>
                              {s.user.full_name}
                            </SelectItem>
                          ))}
                      </SelectContent>
                    </Select>
                  </div>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
