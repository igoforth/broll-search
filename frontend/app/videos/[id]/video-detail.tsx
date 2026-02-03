import Image from "next/image";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { getThumbnailUrl, getDownloadUrl } from "@/lib/api";
import {
  Download,
  Clock,
  Tv,
  Film as FilmIcon,
  Calendar,
  Tag,
} from "lucide-react";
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

import { formatTime } from "@/lib/utils";

function formatEpisodeLabel(video: VideoDetailType): string | null {
  const parts: string[] = [];
  if (video.show_name) parts.push(video.show_name);
  const ep: string[] = [];
  if (video.season_number != null) ep.push(`S${video.season_number}`);
  if (video.episode_number != null) ep.push(`E${video.episode_number}`);
  if (ep.length > 0) parts.push(ep.join(""));
  return parts.length > 0 ? parts.join(" — ") : null;
}

export function VideoDetail({ video }: { video: VideoDetailType }) {
  const episodeLabel = formatEpisodeLabel(video);
  const hasMetadata =
    video.title ||
    episodeLabel ||
    video.genre ||
    video.year ||
    video.description;

  return (
    <div className="space-y-6">
      {hasMetadata && (
        <>
          <div className="space-y-2">
            {video.title && (
              <h2 className="text-lg font-semibold">{video.title}</h2>
            )}
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted-foreground">
              {episodeLabel && (
                <span className="flex items-center gap-1">
                  <Tv className="h-3.5 w-3.5" />
                  {episodeLabel}
                </span>
              )}
              {video.genre && (
                <span className="flex items-center gap-1">
                  <Tag className="h-3.5 w-3.5" />
                  {video.genre}
                </span>
              )}
              {video.year && (
                <span className="flex items-center gap-1">
                  <Calendar className="h-3.5 w-3.5" />
                  {video.year}
                </span>
              )}
            </div>
            {video.description && (
              <p className="text-sm text-muted-foreground">
                {video.description}
              </p>
            )}
          </div>
          <Separator />
        </>
      )}

      <div className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
        <div>
          <p className="text-muted-foreground">Duration</p>
          <p className="font-medium">
            {formatDuration(video.duration_seconds)}
          </p>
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
                    {formatTime(scene.start_time)} -{" "}
                    {formatTime(scene.end_time)}
                  </div>
                </div>
                <div className="p-3">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium">
                      Scene {scene.scene_index + 1}
                    </span>
                    <span className="flex items-center gap-1 text-xs text-muted-foreground">
                      <Clock className="size-3" />
                      {scene.duration.toFixed(1)}s
                    </span>
                  </div>
                  {scene.caption && (
                    <p className="text-sm text-muted-foreground line-clamp-2">
                      {scene.caption}
                    </p>
                  )}
                  <Button
                    variant="outline"
                    size="sm"
                    className="mt-2 w-full"
                    asChild
                  >
                    <a href={getDownloadUrl(scene.id)} download>
                      <Download className="mr-2 size-3" />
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
