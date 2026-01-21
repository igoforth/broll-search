"use client";

import { use } from "react";
import Image from "next/image";
import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { useVideo } from "@/lib/hooks";
import { getThumbnailUrl, getDownloadUrl } from "@/lib/api";
import { ArrowLeft, Download, Loader2, Film, Clock, Layers } from "lucide-react";

export default function VideoDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const { data: video, isLoading, error } = useVideo(id);

  const formatDuration = (seconds: number | null) => {
    if (!seconds) return "Unknown";
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, "0")}`;
  };

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, "0")}`;
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12">
        <Loader2 className="h-8 w-8 animate-spin" />
      </div>
    );
  }

  if (error || !video) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" asChild>
          <Link href="/videos">
            <ArrowLeft className="mr-2 h-4 w-4" />
            Back to Videos
          </Link>
        </Button>
        <Card>
          <CardContent className="py-12 text-center">
            <p className="text-muted-foreground">Video not found</p>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Button variant="ghost" asChild>
        <Link href="/videos">
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back to Videos
        </Link>
      </Button>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-1">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Film className="h-5 w-5" />
              Video Info
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <p className="text-sm text-muted-foreground">Filename</p>
              <p className="font-medium">{video.filename}</p>
            </div>
            <Separator />
            <div className="grid grid-cols-2 gap-4">
              <div>
                <p className="text-sm text-muted-foreground">Duration</p>
                <p className="font-medium">
                  {formatDuration(video.duration_seconds)}
                </p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Resolution</p>
                <p className="font-medium">{video.resolution || "Unknown"}</p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Frame Rate</p>
                <p className="font-medium">
                  {video.frame_rate ? `${video.frame_rate} fps` : "Unknown"}
                </p>
              </div>
              <div>
                <p className="text-sm text-muted-foreground">Status</p>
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
              <>
                <Separator />
                <div>
                  <p className="text-sm text-muted-foreground">Error</p>
                  <p className="text-sm text-destructive">{video.error_message}</p>
                </div>
              </>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Layers className="h-5 w-5" />
              Scenes ({video.scenes.length})
            </CardTitle>
          </CardHeader>
          <CardContent>
            {video.scenes.length === 0 ? (
              <p className="text-muted-foreground text-center py-8">
                No scenes detected yet. Run the ingest job to detect scenes.
              </p>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2">
                {video.scenes.map((scene) => (
                  <div
                    key={scene.id}
                    className="rounded-lg border overflow-hidden"
                  >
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
                        <div className="flex items-center gap-1 text-xs text-muted-foreground">
                          <Clock className="h-3 w-3" />
                          {scene.duration.toFixed(1)}s
                        </div>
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
                          <Download className="mr-2 h-3 w-3" />
                          Download
                        </a>
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
