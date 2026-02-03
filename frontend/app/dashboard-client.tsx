"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  useStats,
  useJobs,
  useStartIngest,
  useStartTranscribe,
  useStartCaption,
  useStartEmbed,
  useCancelJob,
  useJobCompletionNotifier,
} from "@/lib/hooks";
import {
  Film,
  Layers,
  Clock,
  CheckCircle,
  Play,
  Loader2,
  RefreshCw,
  Mic,
  X,
} from "lucide-react";
import type { Stats } from "@/lib/types";

export function PipelineActions() {
  const startIngest = useStartIngest();
  const startTranscribe = useStartTranscribe();
  const startCaption = useStartCaption();
  const startEmbed = useStartEmbed();

  const processors = [
    {
      label: "Transcribe",
      icon: Mic,
      mutation: startTranscribe,
      estimate: "~45min / 20min video",
    },
    {
      label: "Caption",
      icon: Play,
      mutation: startCaption,
      estimate: "~1hr / 20min video",
    },
    {
      label: "Embed",
      icon: Layers,
      mutation: startEmbed,
      estimate: "~3min / 20min video",
    },
  ];

  return (
    <div className="space-y-3">
      <div>
        <p className="text-xs text-muted-foreground mb-1.5">
          Detect scenes from videos
        </p>
        <Button
          variant="outline"
          className="justify-start w-full h-auto flex-col items-start py-2"
          onClick={() => startIngest.mutate({})}
          disabled={startIngest.isPending}
        >
          <span className="flex items-center">
            {startIngest.isPending ? (
              <Loader2 className="mr-2 size-4 animate-spin" />
            ) : (
              <RefreshCw className="mr-2 size-4" />
            )}
            Ingest
          </span>
          <span className="text-[10px] text-muted-foreground font-normal">
            (~1min / 20min video)
          </span>
        </Button>
      </div>
      <div>
        <p className="text-xs text-muted-foreground mb-1.5">
          Run any combination to make scenes searchable
        </p>
        <div className="grid grid-cols-3 gap-2">
          {processors.map(({ label, icon: Icon, mutation, estimate }) => (
            <Button
              key={label}
              variant="outline"
              className="justify-start h-auto flex-col items-start py-2"
              onClick={() => mutation.mutate({})}
              disabled={mutation.isPending}
            >
              <span className="flex items-center">
                {mutation.isPending ? (
                  <Loader2 className="mr-2 size-4 animate-spin" />
                ) : (
                  <Icon className="mr-2 size-4" />
                )}
                {label}
              </span>
              <span className="text-[10px] text-muted-foreground font-normal">
                ({estimate})
              </span>
            </Button>
          ))}
        </div>
      </div>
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
          <Film className="size-4 text-muted-foreground" />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">{stats?.total_videos ?? 0}</div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">Total Scenes</CardTitle>
          <Layers className="size-4 text-muted-foreground" />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">{stats?.total_scenes ?? 0}</div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">Unprocessed</CardTitle>
          <Clock className="size-4 text-muted-foreground" />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">
            {stats?.scenes_unprocessed ?? 0}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">Searchable</CardTitle>
          <CheckCircle className="size-4 text-muted-foreground" />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">
            {stats?.scenes_searchable ?? 0}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

export function JobNotifier() {
  const { data: jobsData } = useJobs();
  useJobCompletionNotifier(jobsData?.jobs);
  return null;
}

export function CancelJobButton({ jobId }: { jobId: string }) {
  const cancelJob = useCancelJob();

  return (
    <Button
      variant="ghost"
      size="icon"
      className="h-7 w-7"
      onClick={(e) => {
        e.preventDefault();
        cancelJob.mutate(jobId);
      }}
      disabled={cancelJob.isPending}
    >
      {cancelJob.isPending ? (
        <Loader2 className="size-4 animate-spin" />
      ) : (
        <X className="size-4" />
      )}
    </Button>
  );
}
