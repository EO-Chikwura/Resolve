import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

export function formatDate(value: string | Date): string {
  const d = new Date(value);
  return d.toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

export function formatDateTime(value: string | Date): string {
  const d = new Date(value);
  return d.toLocaleString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function relativeTime(value: string | Date): string {
  const d = new Date(value);
  const now = new Date();
  const seconds = Math.floor((now.getTime() - d.getTime()) / 1000);
  if (seconds < 60) return "just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 30) return `${days}d ago`;
  return formatDate(d);
}

export function priorityColor(priority: string): string {
  switch (priority) {
    case "urgent":
      return "border-rose-500 text-rose-400 bg-rose-900/20";
    case "high":
      return "border-orange-500 text-orange-400 bg-orange-900/20";
    case "normal":
      return "border-blue-500 text-blue-400 bg-blue-900/20";
    case "low":
      return "border-emerald-500 text-emerald-400 bg-emerald-900/20";
    default:
      return "border-neutral-700 text-neutral-400 bg-neutral-900/50";
  }
}

export function statusColor(status: string): string {
  switch (status) {
    case "new":
      return "border-neutral-500 text-neutral-400 bg-neutral-900/50";
    case "open":
      return "border-blue-500 text-blue-400 bg-blue-900/20";
    case "pending":
      return "border-amber-500 text-amber-400 bg-amber-900/20";
    case "resolved":
      return "border-emerald-500 text-emerald-400 bg-emerald-900/20";
    case "closed":
      return "border-neutral-600 text-neutral-400 bg-neutral-800/50";
    default:
      return "border-neutral-700 text-neutral-400 bg-neutral-900/50";
  }
}
