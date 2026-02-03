import { clsx, type ClassValue } from "clsx";
import { formatDistanceToNow } from "date-fns";
import { twMerge } from "tailwind-merge";

export function formatTime(seconds: number) {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const statusVariant = (status: string) =>
  status === "completed"
    ? "default"
    : status === "failed"
      ? "destructive"
      : status === "running"
        ? "secondary"
        : "outline";

export function timeAgo(value: string | null | undefined): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (isNaN(date.getTime())) return null;
  return formatDistanceToNow(date, { addSuffix: true });
}

export function estimateTimeRemaining(
  startedAt: string | null | undefined,
  progress: number,
): string | null {
  if (!startedAt || progress >= 1.0) return null;
  const start = new Date(startedAt).getTime();
  if (isNaN(start)) return null;
  const elapsed = Date.now() - start;
  if (elapsed < 1000 || progress <= 0.02) return "Estimating\u2026";
  const remaining = elapsed * (1 - progress) / progress;
  const totalSeconds = Math.round(remaining / 1000);
  if (totalSeconds < 60) return "< 1m remaining";
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.ceil((totalSeconds % 3600) / 60);
  if (hours > 0) return `~${hours}h ${minutes}m remaining`;
  return `~${minutes}m remaining`;
}
