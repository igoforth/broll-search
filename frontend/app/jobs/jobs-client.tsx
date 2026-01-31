"use client";

import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { useJobs, useCancelJob } from "@/lib/hooks";
import { Loader2, X } from "lucide-react";
import { formatDistanceToNow } from "date-fns";
import type { JobList, JobResult } from "@/lib/types";

function getProcessedCount(type: string, result: JobResult | null): number | null {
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

const statusVariant = (status: string) =>
  status === "completed"
    ? "default"
    : status === "failed"
    ? "destructive"
    : status === "running"
    ? "secondary"
    : "outline";

export function JobsList({ initialData }: { initialData: JobList | null }) {
  const { data: jobsData } = useJobs(undefined, initialData);
  const cancelJob = useCancelJob();
  const jobs = jobsData?.jobs || [];

  if (jobs.length === 0) {
    return <p className="text-sm text-muted-foreground">No jobs yet</p>;
  }

  return (
    <div className="space-y-3">
      {jobs.map((job) => {
        const canCancel = job.status === "running" || job.status === "queued";
        return (
          <Link
            key={job.job_id}
            href={`/jobs/${job.job_id}`}
            className="flex items-center justify-between rounded-md border p-3 hover:bg-muted/50 transition-colors"
          >
            <div className="flex items-center gap-3">
              <Badge variant={statusVariant(job.status)}>
                {job.status}
              </Badge>
              <span className="text-sm font-medium">{job.type}</span>
            </div>
            <div className="flex items-center gap-3">
              {job.status === "running" && (
                <>
                  <span className="text-xs text-muted-foreground tabular-nums">
                    {Math.round(job.progress * (job.result?.total || 100))}/{job.result?.total || "?"}
                  </span>
                  <Progress value={job.progress * 100} className="w-24" />
                </>
              )}
              {(job.status === "completed" || job.status === "failed") && job.result?.total && (
                <span className="text-xs text-muted-foreground tabular-nums">
                  {getProcessedCount(job.type, job.result)}/{job.result.total}
                </span>
              )}
              {job.completed_at && (
                <span className="text-xs text-muted-foreground">
                  {formatDistanceToNow(new Date(job.completed_at), { addSuffix: true })}
                </span>
              )}
              {canCancel && (
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7"
                  onClick={(e) => {
                    e.preventDefault();
                    cancelJob.mutate(job.job_id);
                  }}
                  disabled={cancelJob.isPending}
                >
                  {cancelJob.isPending ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <X className="h-4 w-4" />
                  )}
                </Button>
              )}
            </div>
          </Link>
        );
      })}
    </div>
  );
}
