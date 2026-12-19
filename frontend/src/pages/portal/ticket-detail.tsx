import { useState, useRef } from "react";
import { useParams } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import {
  ATTACHMENT_ACCEPT,
  downloadAttachment,
  uploadAttachment,
} from "@/lib/attachments";
import { formatDateTime, relativeTime, statusColor, priorityColor } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Ticket, Paperclip, X } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

export function PortalTicketDetail() {
  const { ticketId } = useParams();
  const queryClient = useQueryClient();
  const id = Number(ticketId);

  const { data: ticket, isLoading } = useQuery({
    queryKey: ["portal-ticket", id],
    queryFn: async () => {
      const res = await api.get(`/api/tickets/${id}/`);
      return res.data;
    },
    enabled: !!ticketId,
  });

  const { data: messages = [], refetch } = useQuery({
    queryKey: ["portal-messages", id],
    queryFn: async () => {
      const res = await api.get(`/api/tickets/${id}/messages/`);
      return res.data.results;
    },
    enabled: !!ticketId,
  });

  const [body, setBody] = useState("");
  const [error, setError] = useState("");
  const [attachmentFile, setAttachmentFile] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const clearAttachment = () => {
    setAttachmentFile(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const reply = useMutation({
    mutationFn: async ({ body, file }: { body: string; file: File | null }) => {
      const res = await api.post(`/api/tickets/${id}/messages/`, {
        body,
        message_type: "public",
      });
      const created = res.data;
      if (file && created?.id) {
        await uploadAttachment(created.id, file);
      }
      return created;
    },
    onSuccess: () => {
      setBody("");
      setError("");
      clearAttachment();
      refetch();
      queryClient.invalidateQueries({ queryKey: ["portal-ticket", id] });
    },
    onError: (e: any) => {
      setError(
        e.response?.data?.detail ||
          e.response?.data?.file?.[0] ||
          "Failed to send reply",
      );
      refetch();
    },
  });

  const handleDownload = async (fileUrl: string, filename: string) => {
    try {
      setError("");
      await downloadAttachment(fileUrl, filename);
    } catch {
      setError("Failed to download attachment");
    }
  };

  const closeTicket = useMutation({
    mutationFn: async () => {
      const res = await api.patch(`/api/tickets/${id}/`, { status: "closed" });
      return res.data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["portal-ticket", id] }),
  });

  if (isLoading)
    return (
      <div className="space-y-6 animate-fade-in" aria-busy="true">
        <div className="space-y-2">
          <Skeleton className="h-7 w-80" />
          <Skeleton className="h-4 w-32" />
        </div>
        <Skeleton className="h-64 rounded-xl" />
        <Skeleton className="h-40 rounded-xl" />
      </div>
    );
  if (!ticket) return <div>Ticket not found.</div>;

  // Defense in depth: even if the API ever leaks an internal note,
  // never render it in the customer portal.
  const visibleMessages = messages.filter(
    (m: any) => !m.is_internal && m.message_type !== "internal",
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
        <Badge className={cn(statusColor(ticket.status))}>{ticket.status}</Badge>
      </div>

      <div className="grid gap-6 md:grid-cols-12">
        <div className="md:col-span-8">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm font-semibold">Conversation</CardTitle>
            </CardHeader>
            <CardContent className="p-0">
              <div className="border-t border-neutral-800 max-h-[60vh] overflow-y-auto">
                {visibleMessages.map((m: any) => (
                  <div key={m.id} className="p-4 border-b border-neutral-800 flex gap-3">
                    <div className="flex h-8 w-8 items-center justify-center rounded-full bg-neutral-800 text-xs font-medium shrink-0">
                      {(m.author?.full_name || m.customer?.name || "?").charAt(0)}
                    </div>
                    <div className="flex-1">
                      <div className="flex items-center gap-2 text-xs">
                        <span className="font-medium text-neutral-300">
                          {m.author?.full_name || m.customer?.name || "Unknown"}
                        </span>
                        <span className="text-neutral-600">{relativeTime(m.created_at)}</span>
                      </div>
                      <p className="mt-1 text-sm text-neutral-200 whitespace-pre-wrap">{m.body}</p>
                      {(m.attachments ?? []).length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-2">
                          {(m.attachments ?? []).map((a: any) => (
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
                {visibleMessages.length === 0 && (
                  <div className="p-8 text-center text-neutral-500">No messages yet.</div>
                )}
              </div>
              <div className="border-t border-neutral-800 p-4">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    reply.mutate({ body, file: attachmentFile });
                  }}
                  className="flex flex-wrap gap-2"
                >
                  <Input
                    value={body}
                    onChange={(e) => setBody(e.target.value)}
                    placeholder="Write a reply…"
                    className="min-w-[12rem] flex-1"
                  />
                  <input
                    ref={fileInputRef}
                    type="file"
                    className="hidden"
                    accept={ATTACHMENT_ACCEPT}
                    onChange={(e) => {
                      setError("");
                      setAttachmentFile(e.target.files?.[0] ?? null);
                    }}
                  />
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={reply.isPending}
                    title="Attach a file (max 10 MB)"
                    aria-label="Attach a file"
                  >
                    <Paperclip className="h-4 w-4" />
                  </Button>
                  <Button type="submit" disabled={reply.isPending || !body.trim()}>
                    Send
                  </Button>
                </form>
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
                {error && <p className="text-xs text-rose-400 mt-2">{error}</p>}
              </div>
            </CardContent>
          </Card>
        </div>

        <div className="md:col-span-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm font-semibold">Ticket details</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div className="flex justify-between border-b border-neutral-800 pb-2">
                <span className="text-neutral-500">Status</span>
                <Badge className={cn(statusColor(ticket.status))}>{ticket.status}</Badge>
              </div>
              <div className="flex justify-between border-b border-neutral-800 pb-2">
                <span className="text-neutral-500">Priority</span>
                <Badge className={cn(priorityColor(ticket.priority))}>{ticket.priority}</Badge>
              </div>
              <div className="flex justify-between border-b border-neutral-800 pb-2">
                <span className="text-neutral-500">Created</span>
                <span className="text-neutral-200">{formatDateTime(ticket.created_at)}</span>
              </div>
              {ticket.resolved_at && (
                <div className="flex justify-between border-b border-neutral-800 pb-2">
                  <span className="text-neutral-500">Resolved</span>
                  <span className="text-neutral-200">{formatDateTime(ticket.resolved_at)}</span>
                </div>
              )}
            </CardContent>
            <CardContent>
              {ticket.status !== "closed" && (
                <Button onClick={() => closeTicket.mutate()} disabled={closeTicket.isPending} variant="outline">
                  Close ticket
                </Button>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
