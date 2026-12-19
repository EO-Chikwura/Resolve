import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Users, Search, Plus } from "lucide-react";
import { Skeleton, SkeletonRows } from "@/components/ui/skeleton";

export function CustomersPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");

  const { data: memberships = [] } = useQuery({
    queryKey: ["memberships"],
    queryFn: async () => {
      const res = await api.get("/api/organizations/memberships/");
      return res.data.results;
    },
  });

  const orgId = memberships[0]?.id;

  const { data: customers = [], isLoading } = useQuery({
    queryKey: ["customers", orgId, search],
    queryFn: async () => {
      const params: Record<string, string> = {};
      if (search) params.search = search;
      const res = await api.get(`/api/organizations/${orgId}/customers/`, { params });
      return res.data.results;
    },
    enabled: !!orgId,
  });

  const createCustomer = useMutation({
    mutationFn: async (data: any) => {
      const res = await api.post(`/api/organizations/${orgId}/customers/`, data);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["customers"] });
      setError("");
      setNewCustomer({ name: "", email: "", phone: "", company: "" });
      setDialogOpen(false);
    },
    onError: (e: any) => {
      setError(e.response?.data?.detail || "Failed to create customer");
    },
  });

  const [newCustomer, setNewCustomer] = useState({ name: "", email: "", phone: "", company: "" });
  const [dialogOpen, setDialogOpen] = useState(false);

  if (isLoading)
    return (
      <div className="space-y-4 animate-fade-in" aria-busy="true">
        <Skeleton className="h-8 w-40" />
        <div className="rounded-xl border border-neutral-800 bg-neutral-900 p-2">
          <SkeletonRows rows={6} />
        </div>
      </div>
    );
  if (!orgId) return <div className="text-neutral-500">No organization selected.</div>;

  const filtered = customers.filter((c: any) =>
    c.name.toLowerCase().includes(search.toLowerCase()) ||
    c.email.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <Users className="h-5 w-5 text-brand-400" />
          <h1 className="text-xl font-semibold tracking-tight">Customers</h1>
        </div>
        <div className="relative flex-1 md:w-80">
          <Search className="absolute left-3 top-3 h-4 w-4 text-neutral-500" />
          <Input
            placeholder="Search name or email…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-10"
          />
        </div>
        <Button onClick={() => navigate("/tickets/new")}>Back to tickets</Button>
        <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
          <DialogTrigger asChild>
            <Button>
              <Plus className="h-4 w-4 mr-2" /> Add customer
            </Button>
          </DialogTrigger>
          <DialogContent className="bg-neutral-900 border-neutral-800">
            <DialogHeader>
              <DialogTitle>Add customer</DialogTitle>
            </DialogHeader>
            <form
              className="space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                createCustomer.mutate(newCustomer);
              }}
            >
              <Input
                placeholder="Full name"
                value={newCustomer.name}
                onChange={(e) => setNewCustomer({ ...newCustomer, name: e.target.value })}
                required
              />
              <Input
                type="email"
                placeholder="Email"
                value={newCustomer.email}
                onChange={(e) => setNewCustomer({ ...newCustomer, email: e.target.value })}
                required
              />
              <Input
                placeholder="Phone (optional)"
                value={newCustomer.phone}
                onChange={(e) => setNewCustomer({ ...newCustomer, phone: e.target.value })}
              />
              <Input
                placeholder="Company (optional)"
                value={newCustomer.company}
                onChange={(e) => setNewCustomer({ ...newCustomer, company: e.target.value })}
              />
              <Button type="submit" disabled={createCustomer.isPending} className="w-full">
                {createCustomer.isPending ? "Creating…" : "Create customer"}
              </Button>
            </form>
          </DialogContent>
        </Dialog>
      </div>

      {error && <div className="p-3 rounded-md bg-rose-900/20 border border-rose-800 text-rose-400 text-sm">{error}</div>}

      <div className="rounded-xl border border-neutral-800 bg-neutral-900 shadow overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Name</TableHead>
              <TableHead className="w-48">Email</TableHead>
              <TableHead className="w-32">Phone</TableHead>
              <TableHead className="w-32">Company</TableHead>
              <TableHead className="w-24">Tickets</TableHead>
              <TableHead className="w-20">Open</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {filtered.map((c: any) => (
              <TableRow key={c.id}>
                <TableCell className="font-medium">
                  <Link to={`/customers/${c.id}`}>{c.name}</Link>
                </TableCell>
                <TableCell className="text-sm text-neutral-400">{c.email}</TableCell>
                <TableCell className="text-sm">{c.phone || "—"}</TableCell>
                <TableCell className="text-sm">{c.company || "—"}</TableCell>
                <TableCell className="text-sm text-right">{c.ticket_count}</TableCell>
                <TableCell className="text-sm text-right">
                  <Badge variant={c.open_ticket_count > 0 ? "default" : "secondary"}>{c.open_ticket_count}</Badge>
                </TableCell>
              </TableRow>
            ))}
            {filtered.length === 0 && (
              <TableRow>
                <TableCell colSpan={6} className="text-center text-neutral-500 py-8">
                  No customers found
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
