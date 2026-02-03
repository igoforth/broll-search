import type { JobResult } from "@/lib/types";

export function getProcessedCount(
  type: string,
  result: JobResult | null,
): number | null {
  if (!result) return null;
  switch (type) {
    case "ingest":
      return result.videos_processed ?? null;
    case "transcribe":
      return result.scenes_transcribed ?? null;
    case "caption":
      return result.scenes_captioned ?? null;
    case "embed":
      return result.scenes_embedded ?? null;
    default:
      return null;
  }
}
