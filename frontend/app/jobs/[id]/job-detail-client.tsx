"use client";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { useJob, useCancelJob } from "@/lib/hooks";
import { Loader2, X, AlertCircle } from "lucide-react";
import { formatDistanceToNow } from "date-fns";
import type { Job, JobResult } from "@/lib/types";

function getProcessedCount(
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

const statusVariant = (status: string) =>
  status === "completed"
    ? "default"
    : status === "failed"
      ? "destructive"
      : status === "running"
        ? "secondary"
        : "outline";

export function JobDetail({ initialData }: { initialData: Job }) {
  const { data: job } = useJob(initialData.job_id);
  const cancelJob = useCancelJob();

  const display = job ?? initialData;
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
        {display.started_at && (
          <div>
            <p className="text-muted-foreground">Started</p>
            <p className="font-medium">
              {formatDistanceToNow(new Date(display.started_at), {
                addSuffix: true,
              })}
            </p>
          </div>
        )}
        {display.completed_at && (
          <div>
            <p className="text-muted-foreground">Completed</p>
            <p className="font-medium">
              {formatDistanceToNow(new Date(display.completed_at), {
                addSuffix: true,
              })}
            </p>
          </div>
        )}
      </div>
      {display.status === "running" && (
        <Progress value={display.progress * 100} className="w-full" />
      )}
      {display.error && (
        <div className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">
          <div className="flex items-start gap-2">
            <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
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
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
          ) : (
            <X className="mr-2 h-4 w-4" />
          )}
          Cancel Job
        </Button>
      )}
    </div>
  );
}
