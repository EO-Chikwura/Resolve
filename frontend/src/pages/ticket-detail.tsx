import { useState, useRef } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import {
  ATTACHMENT_ACCEPT,
  downloadAttachment,
  uploadAttachment,
} from "@/lib/attachments";
import { formatDateTime, relativeTime, priorityColor, statusColor } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Ticket, Search, Paperclip, X } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

type TicketStatus = "new" | "open" | "pending" | "resolved" | "closed";

interface TicketDetailData {
  id: number;
  reference: string;
  subject: string;
  description: string;
  status: TicketStatus;
  priority: string;
  category: { name: string } | null;
  customer: { name: string; email: string } | null;
  team: { name: string } | null;
  assigned_agent: { full_name: string; id: number } | null;
  requested_by: { full_name: string } | null;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
}

interface MessageData {
  id: number;
  author: { full_name: string; email: string } | null;
  customer: { name: string; email: string } | null;
  body: string;
  message_type: "public" | "internal";
  is_internal: boolean;
  created_at: string;
  attachments: Array<{ id: number; filename: string; file_url: string; size: number }>;
}

export function TicketDetailPage() {
  const { ticketId } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  // Accept both numeric ids (/tickets/3) and human references (/tickets/DEMO-0001)
  // — notification links historically used the reference form.
  const isNumericId = /^\d+$/.test(ticketId ?? "");

  const { data: resolvedId, isLoading: resolving } = useQuery<number | null>({
    queryKey: ["ticket-resolve", ticketId],
    queryFn: async () => {
      const res = await api.get("/api/tickets/", { params: { search: ticketId, page: "1" } });
      const match = (res.data.results ?? []).find((t: any) => t.reference === ticketId);
      return match ? match.id : null;
    },
    enabled: !!ticketId && !isNumericId,
    staleTime: 60_000,
  });

  const id = isNumericId ? Number(ticketId) : resolvedId ?? 0;
  const ready = id > 0;

  const { data: ticket, isLoading: ticketLoading } = useQuery<TicketDetailData>({
    queryKey: ["ticket", id],
    queryFn: async () => {
      const res = await api.get(`/api/tickets/${id}/`);
      return res.data;
    },
    enabled: ready,
  });

  const { data: messages = [], refetch } = useQuery<MessageData[]>({
    queryKey: ["messages", id],
    queryFn: async () => {
      const res = await api.get(`/api/tickets/${id}/messages/`);
      return res.data.results;
    },
    enabled: ready,
  });

  const [newMessage, setNewMessage] = useState("");
  const [messageType, setMessageType] = useState<"public" | "internal">("public");
  const [messageError, setMessageError] = useState("");
  const [attachmentFile, setAttachmentFile] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const clearAttachment = () => {
    setAttachmentFile(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const sendMessage = useMutation({
    mutationFn: async ({
      body,
      file,
      type,
    }: {
      body: string;
      file: File | null;
      type: "public" | "internal";
    }) => {
      const res = await api.post(`/api/tickets/${id}/messages/`, {
        body,
        message_type: type,
      });
      const created = res.data;
      if (file && created?.id) {
        await uploadAttachment(created.id, file);
      }
      return created;
    },
    onSuccess: () => {
      setNewMessage("");
      setMessageType("public");
      setMessageError("");
      clearAttachment();
      refetch();
      queryClient.invalidateQueries({ queryKey: ["ticket", id] });
    },
    onError: (e: any) => {
      setMessageError(
        e.response?.data?.detail ||
          e.response?.data?.file?.[0] ||
          "Failed to send message",
      );
      // The message may have been created before the attachment upload failed.
      refetch();
    },
  });

  const handleDownload = async (fileUrl: string, filename: string) => {
    try {
      setMessageError("");
      await downloadAttachment(fileUrl, filename);
    } catch {
      setMessageError("Failed to download attachment");
    }
  };

  const updateStatus = useMutation({
    mutationFn: async (status: TicketStatus) => {
      const res = await api.patch(`/api/tickets/${id}/`, { status });
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["ticket", id] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-stats"] });
    },
  });

  const updatePriority = useMutation({
    mutationFn: async (priority: string) => {
      const res = await api.patch(`/api/tickets/${id}/`, { priority });
      return res.data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["ticket", id] }),
  });

  if (ticketLoading || resolving) {
    return (
      <div className="space-y-6 animate-fade-in" aria-busy="true">
        <div className="flex items-center gap-3">
          <Skeleton className="h-10 w-10 rounded-lg" />
          <div className="space-y-2">
            <Skeleton className="h-6 w-72" />
            <Skeleton className="h-4 w-28" />
          </div>
        </div>
        <div className="grid gap-6 md:grid-cols-3">
          <Skeleton className="h-96 rounded-xl md:col-span-2" />
          <Skeleton className="h-96 rounded-xl" />
        </div>
      </div>
    );
  }
  if (!ticket)
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-neutral-800 bg-neutral-900 p-12 text-center animate-fade-in">
        <div className="mb-3 rounded-full bg-neutral-800 p-3">
          <Search className="h-6 w-6 text-neutral-500" />
        </div>
        <h2 className="text-lg font-semibold">Ticket not found</h2>
        <p className="mt-1 text-sm text-neutral-500">
          It may have been deleted, or you don't have access to it.
        </p>
        <Button variant="outline" className="mt-4" onClick={() => navigate("/tickets")}>
          Back to tickets
        </Button>
      </div>
    );

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-600/20 text-brand-400">
            <Ticket className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-semibold tracking-tight">{ticket.subject}</h1>
            <p className="text-sm text-neutral-500 font-mono">{ticket.reference}</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Badge className={statusColor(ticket.status)}>{ticket.status}</Badge>
          <Badge className={priorityColor(ticket.priority)}>{ticket.priority}</Badge>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-12">
        <div className="md:col-span-8 lg:col-span-9">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-sm font-semibold">Conversation</CardTitle>
            </CardHeader>
            <CardContent className="p-0">
              <div className="border-t border-neutral-800 max-h-[60vh] overflow-y-auto">
                {messages.map((m) => (
                  <div key={m.id} className={cn("p-4 border-b border-neutral-800 flex gap-3", m.is_internal ? "bg-neutral-800/30" : "")}>
                    <div className="flex h-8 w-8 items-center justify-center rounded-full bg-neutral-800 text-xs font-medium shrink-0">
                      {m.author?.full_name?.charAt(0) || m.customer?.name?.charAt(0) || "?"}
                    </div>
                    <div className="flex-1">
                      <div className="flex items-center gap-2 text-xs">
                        <span className={cn("font-medium", m.is_internal ? "text-rose-400" : "text-neutral-300")}>
                          {m.author?.full_name || m.customer?.name || "Unknown"}
                        </span>
                        {m.is_internal && <span className="text-rose-500 bg-rose-900/20 px-1.5 rounded">INTERNAL NOTE</span>}
                        <span className="text-neutral-600">{relativeTime(m.created_at)}</span>
                      </div>
                      <p className="mt-1 text-sm text-neutral-200 whitespace-pre-wrap">{m.body}</p>
                      {(m.attachments ?? []).length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-2">
                          {(m.attachments ?? []).map((a) => (
                            <button
                              key={a.id}
                              type="button"
                              onClick={() => void handleDownload(a.file_url, a.filename)}
                              className="inline-flex max-w-full items-center gap-1 truncate text-xs text-brand-400 underline underline-offset-4 hover:text-brand-300"
                              title={`Download ${a.filename}`}
                            >
                              <Paperclip className="h-3 w-3 shrink-0" />
                              <span className="truncate">{a.filename}</span>
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
                {messages.length === 0 && (
                  <div className="p-8 text-center text-neutral-500">No messages yet.</div>
                )}
              </div>
              <div className="border-t border-neutral-800 p-4">
                <div className="flex flex-wrap gap-2">
                  <Input
                    value={newMessage}
                    onChange={(e) => setNewMessage(e.target.value)}
                    placeholder="Write a reply…"
                    className="min-w-[12rem] flex-1"
                  />
                  <input
                    ref={fileInputRef}
                    type="file"
                    className="hidden"
                    accept={ATTACHMENT_ACCEPT}
                    onChange={(e) => {
                      setMessageError("");
                      setAttachmentFile(e.target.files?.[0] ?? null);
                    }}
                  />
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={sendMessage.isPending}
                    title="Attach a file (max 10 MB)"
                    aria-label="Attach a file"
                  >
                    <Paperclip className="h-4 w-4" />
                  </Button>
                  <Button
                    disabled={sendMessage.isPending || !newMessage.trim()}
                    onClick={() =>
                      sendMessage.mutate({
                        body: newMessage.trim(),
                        file: attachmentFile,
                        type: messageType,
                      })
                    }
                  >
                    {messageType === "internal" ? "Add note" : "Reply"}
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    onClick={() => setMessageType((p) => (p === "public" ? "internal" : "public"))}
                    variant="outline"
                  >
                    {messageType === "public" ? "Internal note" : "Public reply"}
                  </Button>
                </div>
                {attachmentFile && (
                  <div className="mt-2 flex items-center gap-2 text-xs text-neutral-400">
                    <Paperclip className="h-3 w-3 shrink-0" />
                    <span className="min-w-0 truncate" title={attachmentFile.name}>
                      {attachmentFile.name}
                    </span>
                    <button
                      type="button"
                      onClick={clearAttachment}
                      className="shrink-0 rounded p-0.5 text-neutral-400 hover:bg-neutral-800 hover:text-white"
                      aria-label="Remove attachment"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </div>
                )}
                {messageType === "internal" && (
                  <p className="text-xs text-rose-400 mt-2">Visible to staff only.</p>
                )}
                {messageError && (
                  <p className="text-xs text-rose-400 mt-2">{messageError}</p>
                )}
              </div>
            </CardContent>
          </Card>
        </div>

        <div className="md:col-span-4 lg:col-span-3">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm font-semibold">Ticket details</CardTitle>
            </CardHeader>
            <CardContent>
              <dl className="space-y-3 text-sm">
                <div className="flex justify-between border-b border-neutral-800 pb-2">
                  <dt className="text-neutral-500">Customer</dt>
                  <dd className="min-w-0 break-words text-right text-neutral-200">{ticket.customer?.name || "—"}</dd>
                </div>
                <div className="flex justify-between border-b border-neutral-800 pb-2">
                  <dt className="text-neutral-500">Email</dt>
                  <dd className="min-w-0 break-words text-right text-neutral-200">{ticket.customer?.email || "—"}</dd>
                </div>
                <div className="flex justify-between border-b border-neutral-800 pb-2">
                  <dt className="text-neutral-500">Category</dt>
                  <dd className="min-w-0 break-words text-right text-neutral-200">{ticket.category?.name || "—"}</dd>
                </div>
                <div className="flex justify-between border-b border-neutral-800 pb-2">
                  <dt className="text-neutral-500">Team</dt>
                  <dd className="min-w-0 break-words text-right text-neutral-200">{ticket.team?.name || "Unassigned"}</dd>
                </div>
                <div className="flex justify-between border-b border-neutral-800 pb-2">
                  <dt className="text-neutral-500">Assigned agent</dt>
                  <dd className="min-w-0 break-words text-right text-neutral-200">{ticket.assigned_agent?.full_name || "Unassigned"}</dd>
                </div>
                <div className="flex justify-between border-b border-neutral-800 pb-2">
                  <dt className="text-neutral-500">Created</dt>
                  <dd className="min-w-0 break-words text-right text-neutral-200">{formatDateTime(ticket.created_at)}</dd>
                </div>
                {ticket.resolved_at && (
                  <div className="flex justify-between border-b border-neutral-800 pb-2">
                    <dt className="text-neutral-500">Resolved</dt>
                    <dd className="min-w-0 break-words text-right text-neutral-200">{formatDateTime(ticket.resolved_at)}</dd>
                  </div>
                )}
              </dl>
            </CardContent>
            <CardFooter className="border-t border-neutral-800">
              <div className="space-y-2">
                <Select
                  onValueChange={(v) => {
                    if (v) updateStatus.mutate(v as TicketStatus);
                  }}
                >
                  <SelectTrigger className="w-full">
                    <SelectValue placeholder="Change status" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="open">Open</SelectItem>
                    <SelectItem value="pending">Pending</SelectItem>
                    <SelectItem value="resolved">Resolved</SelectItem>
                    <SelectItem value="closed">Closed</SelectItem>
                  </SelectContent>
                </Select>
                <Select
                  onValueChange={(v) => { if (v) updatePriority.mutate(v); }}
                >
                  <SelectTrigger className="w-full">
                    <SelectValue placeholder="Change priority" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="low">Low</SelectItem>
                    <SelectItem value="normal">Normal</SelectItem>
                    <SelectItem value="high">High</SelectItem>
                    <SelectItem value="urgent">Urgent</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </CardFooter>
          </Card>
        </div>
      </div>
    </div>
  );
}
