import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "@/lib/api";
import { relativeTime, priorityColor, statusColor } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow, TableCaption } from "@/components/ui/table";
import { SkeletonRows } from "@/components/ui/skeleton";
import { Reveal } from "@/components/Reveal";
import { Ticket, RefreshCw, Search, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

const STATUS_OPTIONS = [
  { value: "new", label: "New" },
  { value: "open", label: "Open" },
  { value: "pending", label: "Pending" },
  { value: "resolved", label: "Resolved" },
  { value: "closed", label: "Closed" },
];

const PRIORITY_OPTIONS = [
  { value: "low", label: "Low" },
  { value: "normal", label: "Normal" },
  { value: "high", label: "High" },
  { value: "urgent", label: "Urgent" },
];

export function TicketsPage() {
  const navigate = useNavigate();
  // The top-bar search navigates here with ?search=… — keep URL and input in sync.
  const [searchParams, setSearchParams] = useSearchParams();
  const search = searchParams.get("search") ?? "";
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [page, setPage] = useState(1);

  const setSearch = (value: string) => {
    const next = new URLSearchParams(searchParams);
    if (value) next.set("search", value);
    else next.delete("search");
    setSearchParams(next, { replace: true });
  };

  const { data, isLoading, isFetching, refetch } = useQuery({
    queryKey: ["tickets", search, status, priority, page],
    queryFn: async () => {
      const params: Record<string, string> = {};
      if (search) params.search = search;
      if (status) params.status = status;
      if (priority) params.priority = priority;
      params.page = String(page);
      const res = await api.get("/api/tickets/", { params });
      return res.data;
    },
  });

  const createTicket = () => navigate("/tickets/new");

  return (
    <div className="space-y-4">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <Ticket className="h-5 w-5 text-brand-400" />
          <h1 className="text-xl font-semibold tracking-tight">Tickets</h1>
        </div>
        <div className="flex items-center gap-2">
          <Button onClick={createTicket}>
            <svg className="mr-2 h-4 w-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" /></svg>
            New ticket
          </Button>
          <Button onClick={() => refetch()} size="sm" disabled={isFetching}>
            <RefreshCw className={cn("mr-2 h-4 w-4", isFetching && "animate-spin")} /> Refresh
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-3 h-4 w-4 text-neutral-500" />
          <Input
            placeholder="Search reference, subject, customer…"
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            className="pl-10"
          />
        </div>
        <Select onValueChange={(v) => { setStatus(v ?? ""); setPage(1); }}>
          <SelectTrigger className="w-48">
            <SelectValue placeholder="Status" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All statuses</SelectItem>
            {STATUS_OPTIONS.map((s) => (
              <SelectItem key={s.value} value={s.value}>{s.label}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select onValueChange={(v) => { setPriority(v ?? ""); setPage(1); }}>
          <SelectTrigger className="w-48">
            <SelectValue placeholder="Priority" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All priorities</SelectItem>
            {PRIORITY_OPTIONS.map((s) => (
              <SelectItem key={s.value} value={s.value}>{s.label}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        <div className="md:col-span-1 flex items-end gap-2">
          <Button size="sm" onClick={() => { setSearch(""); setStatus(""); setPriority(""); setPage(1); }} variant="outline">Clear filters</Button>
        </div>
      </div>

      <Reveal>
        <div className="rounded-xl border border-neutral-800 bg-neutral-900 shadow">
          {isLoading ? (
            <div className="p-2">
              <div className="flex items-center gap-3 px-2 pb-3 pt-2">
                <span className="text-sm font-medium text-neutral-400">Loading tickets…</span>
              </div>
              <SkeletonRows rows={6} />
            </div>
          ) : data?.results && data.results.length === 0 ? (
            <div className="p-12 text-center text-neutral-500">No tickets found</div>
          ) : (
          <>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-20">Reference</TableHead>
                  <TableHead>Subject</TableHead>
                  <TableHead className="w-32">Customer</TableHead>
                  <TableHead className="w-24">Priority</TableHead>
                  <TableHead className="w-24">Status</TableHead>
                  <TableHead className="w-24">Team</TableHead>
                  <TableHead className="w-24">Agent</TableHead>
                  <TableHead className="w-20">Updated</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.results.map((ticket: any) => (
                  <TableRow key={ticket.id}>
                    <TableCell className="font-mono text-sm text-brand-400">
                      <Link to={`/tickets/${ticket.id}`}>{ticket.reference}</Link>
                    </TableCell>
                    <TableCell className="text-sm">{ticket.subject}</TableCell>
                    <TableCell className="text-sm">{ticket.customer?.name}</TableCell>
                    <TableCell className="text-sm">
                      <Badge className={cn("h-8 w-auto", priorityColor(ticket.priority))}>
                        {ticket.priority}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-sm">
                      <Badge className={cn("h-8 w-auto", statusColor(ticket.status))}>
                        {ticket.status}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-sm">{ticket.team?.name || "—"}</TableCell>
                    <TableCell className="text-sm">{ticket.assigned_agent?.full_name || "Unassigned"}</TableCell>
                    <TableCell className="text-sm text-neutral-500">
                      {relativeTime(ticket.updated_at)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <TableCaption>
              Showing page {page} of {Math.ceil(data.count / 20)} ({data.count} tickets)
            </TableCaption>
          </>
        )}
        </div>
      </Reveal>

      {data && data.count > 20 && (
        <div className="flex items-center justify-between">
          <Button
            size="sm"
            disabled={page === 1}
            onClick={() => setPage(page - 1)}
            variant="outline"
          >
            <ChevronRight className="h-4 w-4 rotate-180 mr-2" /> Prev
          </Button>
          <Button
            size="sm"
            disabled={!data.next}
            onClick={() => setPage(page + 1)}
            variant="outline"
          >
            Next <ChevronRight className="h-4 w-4 ml-2" />
          </Button>
        </div>
      )}
    </div>
  );
}
