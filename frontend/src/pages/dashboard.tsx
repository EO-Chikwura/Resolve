import { useMemo } from "react";
import type { ElementType } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import {
  Card, CardContent, CardDescription, CardHeader, CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Reveal } from "@/components/Reveal";
import { useCountUp } from "@/lib/useCountUp";
import { relativeTime, cn } from "@/lib/utils";
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, BarChart, Bar, Cell,
} from "recharts";
import {
  Ticket, Inbox, Clock, CheckCircle2, Circle, AlertCircle,
  RefreshCw, Activity, ArrowRight,
} from "lucide-react";
import { useNavigate } from "react-router-dom";

/* ---------------------------------------------------------------------------
 * Static style maps (full class names so Tailwind can see them)
 * ------------------------------------------------------------------------ */
const STAT_META: Record<
  string,
  { label: string; icon: ElementType; chip: string; bar: string }
> = {
  total_tickets: {
    label: "Total tickets",
    icon: Ticket,
    chip: "bg-indigo-500/10 text-indigo-400",
    bar: "from-indigo-500 via-indigo-400 to-indigo-300",
  },
  open_tickets: {
    label: "Open tickets",
    icon: Inbox,
    chip: "bg-sky-500/10 text-sky-400",
    bar: "from-sky-500 via-sky-400 to-sky-300",
  },
  pending_tickets: {
    label: "Pending tickets",
    icon: Clock,
    chip: "bg-amber-500/10 text-amber-400",
    bar: "from-amber-500 via-amber-400 to-amber-300",
  },
  resolved_tickets: {
    label: "Resolved tickets",
    icon: CheckCircle2,
    chip: "bg-emerald-500/10 text-emerald-400",
    bar: "from-emerald-500 via-emerald-400 to-emerald-300",
  },
  closed_tickets: {
    label: "Closed tickets",
    icon: Circle,
    chip: "bg-neutral-500/10 text-neutral-400",
    bar: "from-neutral-500 via-neutral-400 to-neutral-300",
  },
  unassigned_tickets: {
    label: "Unassigned",
    icon: AlertCircle,
    chip: "bg-rose-500/10 text-rose-400",
    bar: "from-rose-500 via-rose-400 to-rose-300",
  },
};

const PRIORITY_COLORS: Record<string, string> = {
  urgent: "#f43f5e",
  high: "#f59e0b",
  normal: "#6366f1",
  low: "#10b981",
};

const STATUS_COLORS: Record<string, string> = {
  new: "#6366f1",
  open: "#3b82f6",
  pending: "#f59e0b",
  resolved: "#10b981",
  closed: "#71717a",
};

/* ---------------------------------------------------------------------------
 * Helpers
 * ------------------------------------------------------------------------ */

/** Fill gaps so the volume graph is continuous across the last 30 days. */
function buildDailySeries(
  rows: Array<{ date: string; count: number }>,
  days = 30,
): Array<{ date: string; count: number }> {
  const byDate = new Map(rows.map((r) => [r.date, r.count]));
  const out: Array<{ date: string; count: number }> = [];
  const today = new Date();
  for (let i = days - 1; i >= 0; i--) {
    const d = new Date(today);
    d.setDate(today.getDate() - i);
    const key = [
      d.getFullYear(),
      String(d.getMonth() + 1).padStart(2, "0"),
      String(d.getDate()).padStart(2, "0"),
    ].join("-");
    out.push({ date: key, count: byDate.get(key) ?? 0 });
  }
  return out;
}

function ChartTooltip({
  active,
  payload,
  label,
  unit = "tickets",
}: {
  active?: boolean;
  payload?: Array<{ value?: number | string }>;
  label?: string;
  unit?: string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-neutral-700 bg-neutral-950/95 px-3 py-2 text-xs shadow-xl backdrop-blur">
      <p className="mb-1 text-neutral-400">{label}</p>
      <p className="font-semibold text-indigo-400">
        {payload[0]?.value} {unit}
      </p>
    </div>
  );
}

/* ---------------------------------------------------------------------------
 * Stat card with count-up animation
 * ------------------------------------------------------------------------ */
function StatCard({
  statKey,
  value,
  sub,
  delay,
}: {
  statKey: string;
  value: number;
  sub?: string;
  delay: number;
}) {
  const meta = STAT_META[statKey];
  const animated = useCountUp(value);
  const Icon = meta.icon;

  return (
    <div className="animate-fade-in-up" style={{ animationDelay: `${delay}ms` }}>
      <Card className="hover-lift relative overflow-hidden">
        <div className={cn("absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r", meta.bar)} />
        <CardContent className="p-4 pt-5">
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <p className="min-h-[2rem] text-xs font-medium uppercase leading-tight tracking-wide text-neutral-500">
                {meta.label}
              </p>
              <p className="mt-1.5 text-3xl font-bold tabular-nums tracking-tight text-neutral-100">
                {animated}
              </p>
              {sub && <p className="mt-1 text-xs text-neutral-500">{sub}</p>}
            </div>
            <span
              className={cn(
                "rounded-lg p-2.5 transition-transform duration-300",
                meta.chip,
              )}
            >
              <Icon className="h-4 w-4" />
            </span>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

/* ---------------------------------------------------------------------------
 * Dashboard
 * ------------------------------------------------------------------------ */
export function DashboardPage() {
  const navigate = useNavigate();
  const {
    data,
    isLoading,
    isError,
    isFetching,
    refetch,
    dataUpdatedAt,
  } = useQuery({
    queryKey: ["dashboard-stats"],
    queryFn: async () => {
      const res = await api.get("/api/tickets/dashboard/stats/");
      return res.data;
    },
    // Live sync: revalidate on an interval and whenever the tab regains focus,
    // so every widget on the page updates together from one source of truth.
    refetchInterval: 15_000,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: true,
    staleTime: 10_000,
  });

  const volumeSeries = useMemo(
    () => buildDailySeries(data?.tickets_over_time ?? []),
    [data?.tickets_over_time],
  );

  const priorityData = useMemo(
    () =>
      Object.entries((data?.tickets_by_priority ?? {}) as Record<string, number>)
        .map(([name, value]) => ({ name, value }))
        .sort((a, b) => b.value - a.value),
    [data?.tickets_by_priority],
  );

  /* ----- loading skeleton ----- */
  if (isLoading) {
    return (
      <div className="space-y-6" aria-busy="true" aria-label="Loading dashboard">
        <div className="space-y-2">
          <Skeleton className="h-8 w-44" />
          <Skeleton className="h-4 w-64" />
        </div>
        <div className="grid gap-4 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-6">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-24 rounded-xl" style={{ animationDelay: `${i * 80}ms` }} />
          ))}
        </div>
        <div className="grid gap-4 md:grid-cols-12">
          <Skeleton className="h-80 rounded-xl md:col-span-7" />
          <Skeleton className="h-80 rounded-xl md:col-span-5" />
        </div>
        <div className="grid gap-4 md:grid-cols-12">
          <Skeleton className="h-64 rounded-xl md:col-span-7" />
          <Skeleton className="h-64 rounded-xl md:col-span-5" />
        </div>
      </div>
    );
  }

  /* ----- error state ----- */
  if (isError || !data) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-rose-900/50 bg-rose-950/20 p-12 text-center animate-fade-in">
        <AlertCircle className="mb-3 h-8 w-8 text-rose-400" />
        <h2 className="text-lg font-semibold">Couldn't load the dashboard</h2>
        <p className="mt-1 text-sm text-neutral-500">
          The stats service didn't respond. Check your connection and try again.
        </p>
        <Button className="mt-4" onClick={() => refetch()}>
          <RefreshCw className="mr-2 h-4 w-4" /> Retry
        </Button>
      </div>
    );
  }

  const total = data.total_tickets || 1;
  const statusEntries = Object.entries(
    (data.tickets_by_status ?? {}) as Record<string, number>,
  );
  const avgHours =
    data.average_resolution_time !== null && data.average_resolution_time !== undefined
      ? Math.round(data.average_resolution_time / 3600)
      : null;

  const stats: Array<[string, number, string?]> = [
    ["total_tickets", data.total_tickets],
    ["open_tickets", data.open_tickets],
    ["pending_tickets", data.pending_tickets],
    ["resolved_tickets", data.resolved_tickets, avgHours !== null ? `Avg. resolution ${avgHours}h` : undefined],
    ["closed_tickets", data.closed_tickets],
    ["unassigned_tickets", data.unassigned_tickets],
  ];

  return (
    <div
      className={cn(
        "space-y-6 transition-opacity duration-300",
        isFetching && "opacity-70",
      )}
    >
      {/* ----- header with live indicator ----- */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between animate-fade-in-up">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Dashboard</h1>
          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs">
            <span className="relative flex h-2 w-2">
              <span className="absolute inline-flex h-full w-full animate-glow-pulse rounded-full bg-emerald-400" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" />
            </span>
            <span className="text-emerald-400">Live</span>
            <span className="text-neutral-700">·</span>
            <span className="text-neutral-500">auto-syncs every 15s</span>
            <span className="text-neutral-700">·</span>
            <span className="text-neutral-500">
              Updated {relativeTime(new Date(dataUpdatedAt))}
            </span>
          </div>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => refetch()}
          disabled={isFetching}
        >
          <RefreshCw className={cn("mr-2 h-4 w-4", isFetching && "animate-spin")} />
          {isFetching ? "Syncing…" : "Refresh now"}
        </Button>
      </div>

      {/* ----- stat cards ----- */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-6">
        {stats.map(([key, value, sub], i) => (
          <StatCard
            key={key}
            statKey={key}
            value={value}
            sub={sub}
            delay={i * 70}
          />
        ))}
      </div>

      {/* ----- charts row ----- */}
      <div className="grid gap-4 md:grid-cols-12">
        <Reveal className="md:col-span-7">
          <Card className="h-full">
            <CardHeader>
              <div className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-indigo-400" />
                <CardTitle className="text-sm font-semibold">Ticket volume over time</CardTitle>
              </div>
              <CardDescription>Last 30 days · updates live</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={volumeSeries} margin={{ top: 4, right: 8, left: -18, bottom: 0 }}>
                    <defs>
                      <linearGradient id="volumeGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#6366f1" stopOpacity={0.45} />
                        <stop offset="100%" stopColor="#6366f1" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#27272a" vertical={false} />
                    <XAxis
                      dataKey="date"
                      stroke="#cbd5e1"
                      tick={{ fontSize: 13, fill: "#cbd5e1" }}
                      tickLine={false}
                      axisLine={false}
                      minTickGap={28}
                      tickFormatter={(d: string) => d.slice(5)}
                    />
                    <YAxis
                      stroke="#cbd5e1"
                      tick={{ fontSize: 13, fill: "#cbd5e1" }}
                      tickLine={false}
                      axisLine={false}
                      allowDecimals={false}
                      width={44}
                    />
                    <Tooltip
                      content={<ChartTooltip />}
                      cursor={{ stroke: "#6366f1", strokeDasharray: "3 3" }}
                    />
                    <Area
                      type="monotone"
                      dataKey="count"
                      stroke="#818cf8"
                      strokeWidth={2.5}
                      fill="url(#volumeGrad)"
                      animationDuration={700}
                      dot={{ r: 2, fill: "#818cf8", strokeWidth: 0 }}
                      activeDot={{ r: 4, stroke: "#0a0a0a", strokeWidth: 2 }}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </CardContent>
          </Card>
        </Reveal>

        <Reveal delay={80} className="md:col-span-5">
          <Card className="h-full">
            <CardHeader>
              <CardTitle className="text-sm font-semibold">Tickets by priority</CardTitle>
              <CardDescription>Current backlog by urgency</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="h-64 w-full">
                {priorityData.length === 0 ? (
                  <div className="flex h-full items-center justify-center text-sm text-neutral-600">
                    No tickets yet
                  </div>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={priorityData}
                      layout="vertical"
                      margin={{ top: 4, right: 28, left: 4, bottom: 0 }}
                      barCategoryGap={14}
                    >
                      <CartesianGrid horizontal={false} strokeDasharray="3 3" stroke="#27272a" />
                      <XAxis type="number" hide allowDecimals={false} />
                      <YAxis
                        type="category"
                        dataKey="name"
                        stroke="#e2e8f0"
                        tick={{ fontSize: 13, fill: "#e2e8f0" }}
                        tickLine={false}
                        axisLine={false}
                        width={64}
                        tickFormatter={(v: string) =>
                          v.charAt(0).toUpperCase() + v.slice(1)
                        }
                      />
                      <Tooltip
                        content={<ChartTooltip />}
                        cursor={{ fill: "rgba(63,63,70,0.35)" }}
                      />
                      <Bar dataKey="value" radius={[0, 6, 6, 0]} animationDuration={700}>
                        {priorityData.map((p) => (
                          <Cell
                            key={p.name}
                            fill={PRIORITY_COLORS[p.name] ?? "#6366f1"}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </CardContent>
          </Card>
        </Reveal>
      </div>

      {/* ----- workload + status row ----- */}
      <div className="grid gap-4 md:grid-cols-12">
        <Reveal className="md:col-span-7">
          <Card className="h-full">
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="text-sm font-semibold">Team workload</CardTitle>
                  <CardDescription>Open vs total tickets per team</CardDescription>
                </div>
                <button
                  onClick={() => navigate("/teams")}
                  className="flex items-center gap-1 rounded-md px-2 py-1 text-xs text-brand-400 hover:bg-neutral-800 transition-colors"
                >
                  Manage teams <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {(data.team_workload || []).length === 0 && (
                <p className="py-6 text-center text-sm text-neutral-600">
                  No teams yet — create one to track workload.
                </p>
              )}
              {(data.team_workload || []).map((t: any, i: number) => {
                const pct = t.total > 0 ? Math.round((t.open / t.total) * 100) : 0;
                return (
                  <div
                    key={t.team}
                    className="group rounded-lg p-2 -mx-2 transition-colors hover:bg-neutral-800/40 animate-fade-in-up"
                    style={{ animationDelay: `${i * 60}ms` }}
                  >
                    <div className="mb-1.5 flex items-center justify-between text-sm">
                      <span className="font-medium text-neutral-200 group-hover:text-white transition-colors">
                        {t.team}
                      </span>
                      <span className="tabular-nums text-xs text-neutral-500">
                        <span className="text-brand-400 font-semibold">{t.open}</span> open
                        <span className="mx-1 text-neutral-700">/</span>
                        {t.total} total
                      </span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-neutral-800">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-brand-500 to-brand-400 transition-all duration-1000 ease-out"
                        style={{ width: `${pct}%`, transitionDelay: `${i * 80}ms` }}
                      />
                    </div>
                  </div>
                );
              })}
            </CardContent>
          </Card>
        </Reveal>

        <Reveal delay={80} className="md:col-span-5">
          <Card className="h-full">
            <CardHeader>
              <CardTitle className="text-sm font-semibold">Tickets by status</CardTitle>
              <CardDescription>Distribution across the pipeline</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {statusEntries.length === 0 && (
                <p className="py-6 text-center text-sm text-neutral-600">No data</p>
              )}
              {statusEntries.map(([status, count], i) => {
                const pct = Math.round((count / total) * 100);
                return (
                  <div key={status} className="space-y-1.5">
                    <div className="flex items-center justify-between text-sm">
                      <span className="flex items-center gap-2 capitalize text-neutral-300">
                        <span
                          className="h-2 w-2 rounded-full"
                          style={{ backgroundColor: STATUS_COLORS[status] ?? "#6366f1" }}
                        />
                        {status}
                      </span>
                      <span className="tabular-nums text-xs text-neutral-500">
                        <span className="font-semibold text-neutral-300">{count}</span>
                        <span className="mx-1 text-neutral-600">·</span>
                        {pct}%
                      </span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-neutral-800">
                      <div
                        className="h-full rounded-full transition-all duration-1000 ease-out"
                        style={{
                          width: `${pct}%`,
                          backgroundColor: STATUS_COLORS[status] ?? "#6366f1",
                          transitionDelay: `${i * 80}ms`,
                        }}
                      />
                    </div>
                  </div>
                );
              })}
            </CardContent>
          </Card>
        </Reveal>
      </div>

      {/* ----- resolution performance ----- */}
      {avgHours !== null && (
        <Reveal>
          <Card>
            <CardContent className="flex items-center gap-5 p-6">
              <span className="rounded-xl bg-brand-500/10 p-3.5 text-brand-400">
                <Clock className="h-7 w-7" />
              </span>
              <div>
                <div className="text-3xl font-bold tracking-tight">
                  {avgHours}
                  <span className="text-lg font-semibold text-neutral-500">h</span>
                  <span className="ml-2 align-middle text-xs font-normal text-neutral-500">
                    avg. resolution
                  </span>
                </div>
                <div className="text-sm text-neutral-500">
                  Average time from ticket creation to resolution — measured from real records
                </div>
              </div>
            </CardContent>
          </Card>
        </Reveal>
      )}
    </div>
  );
}
