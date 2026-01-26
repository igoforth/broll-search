"use client";

import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useStats, useJobs, useJob, useCancelJob, useStartIngest, useStartTranscribe, useStartCaption, useStartEmbed } from "@/lib/hooks";
import { Film, Layers, Clock, CheckCircle, Play, Loader2, RefreshCw, Mic, X, AlertCircle } from "lucide-react";
import { formatDistanceToNow } from "date-fns";
import type { Stats, JobList, Job, JobResult } from "@/lib/types";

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

export function JobActions() {
  const startIngest = useStartIngest();
  const startTranscribe = useStartTranscribe();
  const startCaption = useStartCaption();
  const startEmbed = useStartEmbed();

  return (
    <div className="flex gap-2 flex-wrap">
      <Button
        variant="outline"
        size="sm"
        onClick={() => startIngest.mutate({})}
        disabled={startIngest.isPending}
      >
        {startIngest.isPending ? (
          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
        ) : (
          <RefreshCw className="mr-2 h-4 w-4" />
        )}
        Ingest Videos
      </Button>
      <Button
        variant="outline"
        size="sm"
        onClick={() => startTranscribe.mutate({})}
        disabled={startTranscribe.isPending}
      >
        {startTranscribe.isPending ? (
          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
        ) : (
          <Mic className="mr-2 h-4 w-4" />
        )}
        Transcribe
      </Button>
      <Button
        variant="outline"
        size="sm"
        onClick={() => startCaption.mutate({})}
        disabled={startCaption.isPending}
      >
        {startCaption.isPending ? (
          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
        ) : (
          <Play className="mr-2 h-4 w-4" />
        )}
        Caption
      </Button>
      <Button
        variant="outline"
        size="sm"
        onClick={() => startEmbed.mutate({})}
        disabled={startEmbed.isPending}
      >
        {startEmbed.isPending ? (
          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
        ) : (
          <Play className="mr-2 h-4 w-4" />
        )}
        Embed
      </Button>
    </div>
  );
}

export function StatsCards({ initialData }: { initialData: Stats | null }) {
  const { data: stats } = useStats(initialData);

  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">Total Videos</CardTitle>
          <Film className="h-4 w-4 text-muted-foreground" />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">
            {stats?.total_videos ?? 0}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">Total Scenes</CardTitle>
          <Layers className="h-4 w-4 text-muted-foreground" />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">
            {stats?.total_scenes ?? 0}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">Pending</CardTitle>
          <Clock className="h-4 w-4 text-muted-foreground" />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">
            {stats?.scenes_pending ?? 0}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">Complete</CardTitle>
          <CheckCircle className="h-4 w-4 text-muted-foreground" />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">
            {stats?.scenes_complete ?? 0}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function JobDetailsModal({ job, open, onClose }: { job: Job | null; open: boolean; onClose: () => void }) {
  const { data: liveJob } = useJob(job?.job_id || "");
  const cancelJob = useCancelJob();

  const displayJob = liveJob || job;
  if (!displayJob) return null;

  const canCancel = displayJob.status === "running" || displayJob.status === "queued";

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Job Details</DialogTitle>
        </DialogHeader>
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <p className="text-muted-foreground">Type</p>
              <p className="font-medium capitalize">{displayJob.type}</p>
            </div>
            <div>
              <p className="text-muted-foreground">Status</p>
              <Badge
                variant={
                  displayJob.status === "completed"
                    ? "default"
                    : displayJob.status === "failed"
                    ? "destructive"
                    : displayJob.status === "cancelled"
                    ? "outline"
                    : displayJob.status === "running"
                    ? "secondary"
                    : "outline"
                }
              >
                {displayJob.status}
              </Badge>
            </div>
            <div>
              <p className="text-muted-foreground">Progress</p>
              <p className="font-medium">
                {displayJob.result?.total
                  ? `${getProcessedCount(displayJob.type, displayJob.result) ?? Math.round(displayJob.progress * displayJob.result.total)}/${displayJob.result.total}`
                  : `${Math.round(displayJob.progress * 100)}%`
                }
              </p>
            </div>
            <div>
              <p className="text-muted-foreground">Job ID</p>
              <p className="font-mono text-xs truncate">{displayJob.job_id}</p>
            </div>
            {displayJob.started_at && (
              <div>
                <p className="text-muted-foreground">Started</p>
                <p className="font-medium">
                  {formatDistanceToNow(new Date(displayJob.started_at), { addSuffix: true })}
                </p>
              </div>
            )}
            {displayJob.completed_at && (
              <div>
                <p className="text-muted-foreground">Completed</p>
                <p className="font-medium">
                  {formatDistanceToNow(new Date(displayJob.completed_at), { addSuffix: true })}
                </p>
              </div>
            )}
          </div>
          {displayJob.status === "running" && (
            <Progress value={displayJob.progress * 100} className="w-full" />
          )}
          {displayJob.error && (
            <div className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">
              <div className="flex items-start gap-2">
                <AlertCircle className="h-4 w-4 mt-0.5 flex-shrink-0" />
                <p>{displayJob.error}</p>
              </div>
            </div>
          )}
          {canCancel && (
            <Button
              variant="destructive"
              onClick={() => cancelJob.mutate(displayJob.job_id)}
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
      </DialogContent>
    </Dialog>
  );
}

export function JobsFeed({ initialData }: { initialData: JobList | null }) {
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const { data: jobsData } = useJobs(undefined, initialData);
  const cancelJob = useCancelJob();
  const recentJobs = jobsData?.jobs.slice(0, 5) || [];

  return (
    <>
      <Card>
        <CardHeader>
          <CardTitle>Recent Jobs</CardTitle>
        </CardHeader>
        <CardContent>
          {recentJobs.length === 0 ? (
            <p className="text-sm text-muted-foreground">No jobs yet</p>
          ) : (
            <div className="space-y-3">
              {recentJobs.map((job) => {
                const canCancel = job.status === "running" || job.status === "queued";
                return (
                  <div
                    key={job.job_id}
                    className="flex items-center justify-between rounded-md border p-3 cursor-pointer hover:bg-muted/50 transition-colors"
                    onClick={() => setSelectedJob(job)}
                  >
                    <div className="flex items-center gap-3">
                      <Badge
                        variant={
                          job.status === "completed"
                            ? "default"
                            : job.status === "failed"
                            ? "destructive"
                            : job.status === "cancelled"
                            ? "outline"
                            : job.status === "running"
                            ? "secondary"
                            : "outline"
                        }
                      >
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
                            e.stopPropagation();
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
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>
      <JobDetailsModal
        job={selectedJob}
        open={!!selectedJob}
        onClose={() => setSelectedJob(null)}
      />
    </>
  );
}
