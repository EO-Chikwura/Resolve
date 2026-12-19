import { api } from "./api";

// Keep in sync with backend/conversations/models.py ALLOWED_ATTACHMENT_EXTENSIONS.
export const ATTACHMENT_ACCEPT =
  ".pdf,.png,.jpg,.jpeg,.gif,.webp,.txt,.csv,.doc,.docx,.xls,.xlsx,.zip,.msg";

/** Fetch a private attachment with the auth token and save it as a blob. */
export async function downloadAttachment(
  fileUrl: string,
  filename: string,
): Promise<void> {
  const res = await api.get(fileUrl, { responseType: "blob" });
  const objectUrl = URL.createObjectURL(res.data);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename || "attachment";
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
}

/** Upload a file to a message via multipart/form-data. */
export async function uploadAttachment(messageId: number, file: File) {
  const form = new FormData();
  form.append("file", file);
  const res = await api.post(
    `/api/conversations/messages/${messageId}/attachments/`,
    form,
  );
  return res.data;
}
