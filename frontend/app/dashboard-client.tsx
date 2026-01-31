"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { useStats, useStartIngest, useStartTranscribe, useStartCaption, useStartEmbed, useCancelJob } from "@/lib/hooks";
import { Film, Layers, Clock, CheckCircle, Play, Loader2, RefreshCw, Mic, X } from "lucide-react";
import type { Stats } from "@/lib/types";

export function PipelineActions() {
  const startIngest = useStartIngest();
  const startTranscribe = useStartTranscribe();
  const startCaption = useStartCaption();
  const startEmbed = useStartEmbed();

  const steps = [
    { label: "Ingest", icon: RefreshCw, mutation: startIngest },
    { label: "Transcribe", icon: Mic, mutation: startTranscribe },
    { label: "Caption", icon: Play, mutation: startCaption },
    { label: "Embed", icon: Layers, mutation: startEmbed },
  ];

  return (
    <div className="grid grid-cols-2 gap-2">
      {steps.map(({ label, icon: Icon, mutation }) => (
        <Button
          key={label}
          variant="outline"
          className="justify-start"
          onClick={() => mutation.mutate({})}
          disabled={mutation.isPending}
        >
          {mutation.isPending ? (
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
          ) : (
            <Icon className="mr-2 h-4 w-4" />
          )}
          {label}
        </Button>
      ))}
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
        <Loader2 className="h-4 w-4 animate-spin" />
      ) : (
        <X className="h-4 w-4" />
      )}
    </Button>
  );
}
