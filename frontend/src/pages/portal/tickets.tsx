import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Skeleton, SkeletonRows } from "@/components/ui/skeleton";
import { relativeTime, priorityColor, statusColor, cn } from "@/lib/utils";

export function PortalTickets() {
  const navigate = useNavigate();

  const { data: tickets = [], isLoading } = useQuery({
    queryKey: ["portal-tickets"],
    queryFn: async () => {
      const res = await api.get("/api/tickets/");
      return res.data.results;
    },
  });

  if (isLoading)
    return (
      <div className="space-y-4 animate-fade-in" aria-busy="true">
        <Skeleton className="h-8 w-40" />
        <div className="rounded-xl border border-neutral-800 bg-neutral-900 p-2">
          <SkeletonRows rows={5} />
        </div>
      </div>
    );

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold tracking-tight">My tickets</h1>
        <Button onClick={() => navigate("/portal/tickets/new")}>
          New ticket
        </Button>
      </div>

      {tickets.length === 0 && (
        <div className="p-8 text-center text-neutral-500">
          You don&rsquo;t have any tickets yet.
        </div>
      )}

      <div className="rounded-xl border border-neutral-800 bg-neutral-900 shadow overflow-hidden">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="w-20">Reference</TableHead>
              <TableHead>Subject</TableHead>
              <TableHead className="w-24">Status</TableHead>
              <TableHead className="w-24">Priority</TableHead>
              <TableHead className="w-20">Updated</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {tickets.map((t: any) => (
              <TableRow key={t.id}>
                <TableCell className="font-mono text-sm text-brand-400">
                  <Link to={`/portal/tickets/${t.id}`}>{t.reference}</Link>
                </TableCell>
                <TableCell className="text-sm">{t.subject}</TableCell>
                <TableCell className="text-sm">
                  <Badge className={cn("h-8 w-auto", statusColor(t.status))}>
                    {t.status}
                  </Badge>
                </TableCell>
                <TableCell className="text-sm">
                  <Badge className={cn("h-8 w-auto", priorityColor(t.priority))}>
                    {t.priority}
                  </Badge>
                </TableCell>
                <TableCell className="text-sm text-neutral-500">
                  {relativeTime(t.updated_at)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
