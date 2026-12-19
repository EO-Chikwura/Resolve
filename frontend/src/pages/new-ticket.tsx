import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

interface Option { id: number; name: string; email?: string }

export function NewTicketPage() {
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const [subject, setSubject] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState("normal");
  const [customerId, setCustomerId] = useState<number | null>(null);
  const [categoryId, setCategoryId] = useState<number | null>(null);
  const [teamId, setTeamId] = useState<number | null>(null);
  const [agentId, setAgentId] = useState<number | null>(null);

  const { data: memberships = [], isLoading: loadingOrgs } = useQuery({
    queryKey: ["memberships"],
    queryFn: async () => {
      const res = await api.get("/api/organizations/memberships/");
      return res.data.results;
    },
  });

  const orgId = memberships[0]?.id;

  const orgData = useQuery({
    queryKey: ["org-data", orgId],
    queryFn: async () => {
      const [customersRes, categoriesRes, teamsRes, membersRes] = await Promise.all([
        api.get(`/api/organizations/${orgId}/customers/`),
        api.get("/api/tickets/categories/"),
        api.get(`/api/organizations/${orgId}/teams/`),
        api.get(`/api/organizations/${orgId}/memberships/`),
      ]);
      return {
        customers: customersRes.data.results,
        categories: categoriesRes.data.results,
        teams: teamsRes.data.results,
        members: membersRes.data.results,
      };
    },
    enabled: !!orgId,
  });

  const customers: Option[] = orgData.data?.customers || [];
  const categories: Option[] = orgData.data?.categories || [];
  const teams: Option[] = orgData.data?.teams || [];
  const staff = (orgData.data?.members || [])
    .filter((m: any) => m.role !== "customer")
    .map((m: any) => ({ id: m.user.id, name: m.user.full_name, email: m.user.email }));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      if (!customerId) throw new Error("Customer is required");
      const res = await api.post("/api/tickets/", {
        subject,
        description,
        priority,
        customer_id: customerId,
        category_id: categoryId || undefined,
        team_id: teamId || undefined,
        assigned_agent_id: agentId || undefined,
      });
      navigate(`/tickets/${res.data.id}`);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to create ticket");
    } finally {
      setLoading(false);
    }
  };

  if (loadingOrgs) {
    return (
      <div className="space-y-4 animate-fade-in" aria-busy="true">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-96 rounded-xl" />
      </div>
    );
  }
  if (!orgId || memberships.length === 0) {
    return (
      <Card>
        <CardContent className="p-8 text-center">
          <h2 className="text-lg font-semibold mb-2">No organization</h2>
          <p className="text-neutral-500">You are not a member of any organization.</p>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="max-w-2xl">
      <Card>
        <CardHeader>
          <CardTitle className="text-lg font-semibold">New ticket</CardTitle>
        </CardHeader>
        <CardContent>
          {error && <div className="mb-4 p-3 rounded-md bg-rose-900/20 border border-rose-800 text-rose-400 text-sm">{error}</div>}
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-2">
                <label className="text-sm font-medium text-neutral-300">Subject</label>
                <Input value={subject} onChange={(e) => setSubject(e.target.value)} required />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-neutral-300">Priority</label>
                <Select value={priority} onValueChange={(v) => setPriority(v ?? "normal")}>
                  <SelectTrigger>
                    <SelectValue placeholder="Priority" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="low">Low</SelectItem>
                    <SelectItem value="normal">Normal</SelectItem>
                    <SelectItem value="high">High</SelectItem>
                    <SelectItem value="urgent">Urgent</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium text-neutral-300">Description</label>
              <textarea
                className="input-field h-32"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                required
              />
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-2">
                <label className="text-sm font-medium text-neutral-300">Customer</label>
                <Select
                  value={customerId != null ? String(customerId) : undefined}
                  onValueChange={(v) => setCustomerId(v ? Number(v) : null)}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="Select customer" />
                  </SelectTrigger>
                  <SelectContent>
                    {customers.map((c) => (
                      <SelectItem key={c.id} value={String(c.id)}>
                        {c.name} ({c.email})
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-neutral-300">Category</label>
                <Select value={categoryId != null ? String(categoryId) : undefined} onValueChange={(v) => setCategoryId(v ? Number(v) : null)}>
                  <SelectTrigger>
                    <SelectValue placeholder="Category" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="">None</SelectItem>
                    {categories.map((c) => (
                      <SelectItem key={c.id} value={String(c.id)}>{c.name}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-2">
                <label className="text-sm font-medium text-neutral-300">Team</label>
                <Select value={teamId != null ? String(teamId) : undefined} onValueChange={(v) => setTeamId(v ? Number(v) : null)}>
                  <SelectTrigger>
                    <SelectValue placeholder="Team" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="">Unassigned</SelectItem>
                    {teams.map((t) => (
                      <SelectItem key={t.id} value={String(t.id)}>{t.name}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-neutral-300">Assigned agent</label>
                <Select value={agentId != null ? String(agentId) : undefined} onValueChange={(v) => setAgentId(v ? Number(v) : null)}>
                  <SelectTrigger>
                    <SelectValue placeholder="Agent" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="">Unassigned</SelectItem>
                    {staff.map((s: Option) => (
                      <SelectItem key={s.id} value={String(s.id)}>{s.name}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="pt-4 flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => navigate("/tickets")}>
                Cancel
              </Button>
              <Button type="submit" disabled={loading} className="w-fit">
                Create ticket
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
