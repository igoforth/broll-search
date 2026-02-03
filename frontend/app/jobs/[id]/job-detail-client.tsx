"use client";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { useCancelJob, useJob, useJobCompletionNotifier } from "@/lib/hooks";
import type { Job } from "@/lib/types";
import { estimateTimeRemaining, statusVariant, timeAgo } from "@/lib/utils";
import { AlertCircle, Loader2, X } from "lucide-react";
import { use } from "react";
import { getProcessedCount } from "../utils";
import { JobDetailSkeleton } from "./skeleton";

export function JobDetail({
  initialData,
}: {
  initialData: Promise<Job | string>;
}) {
  const resolved = use(initialData);
  const jobId = typeof resolved === "string" ? resolved : resolved.job_id;
  const initial = typeof resolved === "string" ? undefined : resolved;
  const { data: job } = useJob(jobId, initial);
  const cancelJob = useCancelJob();

  const display = job ?? initial;
  useJobCompletionNotifier(display ? [display] : undefined);

  if (!display) return <JobDetailSkeleton />;

  const canCancel = display.status === "running" || display.status === "queued";

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 text-sm">
        <div>
          <p className="text-muted-foreground">Type</p>
          <p className="font-medium capitalize">{display.type}</p>
        </div>
        <div>
          <p className="text-muted-foreground">Status</p>
          <Badge variant={statusVariant(display.status)}>
            {display.status}
          </Badge>
        </div>
        <div>
          <p className="text-muted-foreground">Progress</p>
          <p className="font-medium">
            {display.result?.total
              ? `${getProcessedCount(display.type, display.result) ?? Math.round(display.progress * display.result.total)}/${display.result.total}`
              : `${Math.round(display.progress * 100)}%`}
          </p>
        </div>
        <div>
          <p className="text-muted-foreground">Job ID</p>
          <p className="font-mono text-xs truncate">{display.job_id}</p>
        </div>
        {timeAgo(display.started_at) && (
          <div>
            <p className="text-muted-foreground">Started</p>
            <p className="font-medium">{timeAgo(display.started_at)}</p>
          </div>
        )}
        {display.status === "running" &&
          (display.result?.total ?? 0) > 1 &&
          estimateTimeRemaining(display.started_at, display.progress) && (
            <div>
              <p className="text-muted-foreground">Estimated remaining</p>
              <p className="font-medium">
                {estimateTimeRemaining(display.started_at, display.progress)}
              </p>
            </div>
          )}
        {timeAgo(display.completed_at) && (
          <div>
            <p className="text-muted-foreground">Completed</p>
            <p className="font-medium">{timeAgo(display.completed_at)}</p>
          </div>
        )}
      </div>
      {display.status === "running" && (
        <Progress value={display.progress * 100} className="w-full" />
      )}
      {display.error && (
        <div className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">
          <div className="flex items-start gap-2">
            <AlertCircle className="size-4 mt-0.5 shrink-0" />
            <p>{display.error}</p>
          </div>
        </div>
      )}
      {canCancel && (
        <Button
          variant="destructive"
          onClick={() => cancelJob.mutate(display.job_id)}
          disabled={cancelJob.isPending}
          className="w-full"
        >
          {cancelJob.isPending ? (
            <Loader2 className="mr-2 size-4 animate-spin" />
          ) : (
            <X className="mr-2 size-4" />
          )}
          Cancel Job
        </Button>
      )}
    </div>
  );
}
