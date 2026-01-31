import Image from "next/image";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { getThumbnailUrl, getDownloadUrl } from "@/lib/api";
import { Download, Clock } from "lucide-react";
import type { VideoDetail as VideoDetailType } from "@/lib/types";

function formatDuration(seconds: number | null) {
  if (!seconds) return "Unknown";
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

const STANDARD_FRAME_RATES: [number, string][] = [
  [23.976023976, "23.976"],
  [24, "24"],
  [25, "25"],
  [29.97002997, "29.97"],
  [30, "30"],
  [47.952047952, "47.952"],
  [48, "48"],
  [50, "50"],
  [59.94005994, "59.94"],
  [60, "60"],
  [119.88011988, "119.88"],
  [120, "120"],
];

function formatFrameRate(fps: number): string {
  for (const [standard, label] of STANDARD_FRAME_RATES) {
    if (Math.abs(fps - standard) < 0.01) return label;
  }
  return parseFloat(fps.toFixed(3)).toString();
}

function formatTime(seconds: number) {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

export function VideoDetail({ video }: { video: VideoDetailType }) {
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
        <div>
          <p className="text-muted-foreground">Duration</p>
          <p className="font-medium">{formatDuration(video.duration_seconds)}</p>
        </div>
        <div>
          <p className="text-muted-foreground">Resolution</p>
          <p className="font-medium">{video.resolution || "Unknown"}</p>
        </div>
        <div>
          <p className="text-muted-foreground">Frame Rate</p>
          <p className="font-medium">
            {video.frame_rate
              ? `${formatFrameRate(video.frame_rate)} fps`
              : "Unknown"}
          </p>
        </div>
        <div>
          <p className="text-muted-foreground">Status</p>
          <Badge
            variant={
              video.status === "completed"
                ? "default"
                : video.status === "failed"
                  ? "destructive"
                  : "secondary"
            }
          >
            {video.status}
          </Badge>
        </div>
      </div>

      {video.error_message && (
        <div className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">
          {video.error_message}
        </div>
      )}

      <Separator />

      <div>
        <h3 className="font-medium mb-3">Scenes ({video.scenes.length})</h3>
        {video.scenes.length === 0 ? (
          <p className="text-muted-foreground text-center py-8">
            No scenes detected yet. Run the ingest job to detect scenes.
          </p>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            {video.scenes.map((scene) => (
              <div key={scene.id} className="rounded-lg border overflow-hidden">
                <div className="aspect-video bg-muted relative">
                  <Image
                    src={getThumbnailUrl(scene.id)}
                    alt={`Scene ${scene.scene_index}`}
                    fill
                    className="object-cover"
                    unoptimized
                  />
                  <div className="absolute bottom-2 right-2 bg-black/70 text-white text-xs px-2 py-1 rounded">
                    {formatTime(scene.start_time)} - {formatTime(scene.end_time)}
                  </div>
                </div>
                <div className="p-3">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium">
                      Scene {scene.scene_index + 1}
                    </span>
                    <span className="flex items-center gap-1 text-xs text-muted-foreground">
                      <Clock className="h-3 w-3" />
                      {scene.duration.toFixed(1)}s
                    </span>
                  </div>
                  {scene.caption && (
                    <p className="text-sm text-muted-foreground line-clamp-2">
                      {scene.caption}
                    </p>
                  )}
                  <Button variant="outline" size="sm" className="mt-2 w-full" asChild>
                    <a href={getDownloadUrl(scene.id)} download>
                      <Download className="mr-2 h-3 w-3" />
                      Download
                    </a>
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
