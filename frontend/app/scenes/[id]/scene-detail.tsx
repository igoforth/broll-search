"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { useScene, useDeleteScenes } from "@/lib/hooks";
import { revalidateScenes, revalidateStats } from "@/app/actions";
import { getThumbnailUrl, getDownloadUrl } from "@/lib/api";
import { Download, Trash2, Loader2 } from "lucide-react";
import type { SceneDetail as SceneDetailType } from "@/lib/types";

function formatTime(seconds: number) {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

export function SceneDetail({ initialData }: { initialData: SceneDetailType }) {
  const { data: scene } = useScene(initialData.id);
  const deleteScenes = useDeleteScenes();
  const [confirmDelete, setConfirmDelete] = useState(false);

  const display = scene ?? initialData;

  const handleDelete = async () => {
    if (!confirmDelete) {
      setConfirmDelete(true);
      return;
    }
    await deleteScenes.mutateAsync([display.id]);
    setConfirmDelete(false);
    await revalidateScenes([display.id]);
    await revalidateStats();
  };

  return (
    <div className="space-y-4">
      <div className="aspect-video bg-muted rounded-lg overflow-hidden">
        <video
          src={getDownloadUrl(display.id)}
          controls
          className="w-full h-full"
          poster={getThumbnailUrl(display.id)}
        />
      </div>

      <div className="grid grid-cols-2 gap-4 text-sm">
        <div>
          <p className="text-muted-foreground">Video</p>
          <p className="font-medium">{display.video_filename}</p>
        </div>
        <div>
          <p className="text-muted-foreground">Scene Index</p>
          <p className="font-medium">{display.scene_index + 1}</p>
        </div>
        <div>
          <p className="text-muted-foreground">Time Range</p>
          <p className="font-medium">
            {formatTime(display.start_time)} - {formatTime(display.end_time)}
          </p>
        </div>
        <div>
          <p className="text-muted-foreground">Duration</p>
          <p className="font-medium">{display.duration.toFixed(2)}s</p>
        </div>
      </div>

      {display.transcript && (
        <div>
          <p className="text-sm text-muted-foreground">Transcript</p>
          <p className="text-sm">{display.transcript}</p>
        </div>
      )}

      {display.caption && (
        <div>
          <p className="text-sm text-muted-foreground">Caption</p>
          <p className="text-sm">{display.caption}</p>
        </div>
      )}

      <div className="flex gap-2">
        <Button asChild className="flex-1">
          <a href={getDownloadUrl(display.id)} download>
            <Download className="mr-2 h-4 w-4" />
            Download
          </a>
        </Button>
        <Button
          variant={confirmDelete ? "destructive" : "outline"}
          onClick={handleDelete}
          disabled={deleteScenes.isPending}
          className="min-w-25"
        >
          {deleteScenes.isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : confirmDelete ? (
            "Confirm?"
          ) : (
            <Trash2 className="h-4 w-4" />
          )}
        </Button>
      </div>
    </div>
  );
}
