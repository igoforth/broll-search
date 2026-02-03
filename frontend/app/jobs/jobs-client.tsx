"use client";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { useCancelJob, useJobCompletionNotifier, useJobs } from "@/lib/hooks";
import type { JobList } from "@/lib/types";
import { estimateTimeRemaining, statusVariant, timeAgo } from "@/lib/utils";
import { Loader2, X } from "lucide-react";
import Link from "next/link";
import { getProcessedCount } from "./utils";

export function JobsList({ initialData }: { initialData: JobList | null }) {
  const { data: jobsData } = useJobs(undefined, initialData);
  const cancelJob = useCancelJob();
  const jobs = jobsData?.jobs || [];
  useJobCompletionNotifier(jobsData?.jobs);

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
              <Badge variant={statusVariant(job.status)}>{job.status}</Badge>
              <span className="text-sm font-medium">{job.type}</span>
            </div>
            <div className="flex items-center gap-3">
              {job.status === "running" && (
                <>
                  <span className="text-xs text-muted-foreground tabular-nums">
                    {Math.round(job.progress * (job.result?.total || 100))}/
                    {job.result?.total || "?"}
                  </span>
                  <Progress value={job.progress * 100} className="w-24" />
                  {(job.result?.total ?? 0) > 1 &&
                    estimateTimeRemaining(job.started_at, job.progress) && (
                      <span className="text-xs text-muted-foreground whitespace-nowrap">
                        {estimateTimeRemaining(job.started_at, job.progress)}
                      </span>
                    )}
                </>
              )}
              {(job.status === "completed" || job.status === "failed") &&
                job.result?.total && (
                  <span className="text-xs text-muted-foreground tabular-nums">
                    {getProcessedCount(job.type, job.result)}/{job.result.total}
                  </span>
                )}
              {timeAgo(job.completed_at) && (
                <span className="text-xs text-muted-foreground">
                  {timeAgo(job.completed_at)}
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
                    <Loader2 className="size-4 animate-spin" />
                  ) : (
                    <X className="size-4" />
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
