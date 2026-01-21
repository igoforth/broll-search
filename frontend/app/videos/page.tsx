"use client";

import { useState } from "react";
import Link from "next/link";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useVideos, useDeleteVideos, useSelection } from "@/lib/hooks";
import { Loader2, Trash2, Film, Clock, CheckSquare, Square, X } from "lucide-react";
import { formatDistanceToNow } from "date-fns";

export default function VideosPage() {
  const { data: videos, isLoading } = useVideos();
  const deleteVideos = useDeleteVideos();
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const selection = useSelection(videos);

  const handleDelete = async () => {
    if (selection.selectedCount > 0) {
      await deleteVideos.mutateAsync(selection.selectedIds);
      selection.clearSelection();
      setShowDeleteDialog(false);
    }
  };

  const formatDuration = (seconds: number | null) => {
    if (!seconds) return "Unknown";
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, "0")}`;
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Video Library</h1>
        <div className="flex gap-2">
          {selection.isSomeSelected && (
            <>
              <Button
                variant="outline"
                size="sm"
                onClick={selection.clearSelection}
              >
                <X className="mr-2 h-4 w-4" />
                Clear ({selection.selectedCount})
              </Button>
              <Button
                variant="destructive"
                size="sm"
                onClick={() => setShowDeleteDialog(true)}
              >
                <Trash2 className="mr-2 h-4 w-4" />
                Delete Selected
              </Button>
            </>
          )}
          <Button asChild>
            <Link href="/upload">Upload Videos</Link>
          </Button>
        </div>
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center py-12">
          <Loader2 className="h-8 w-8 animate-spin" />
        </div>
      ) : !videos || videos.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-12">
            <Film className="h-12 w-12 text-muted-foreground mb-4" />
            <p className="text-muted-foreground">No videos yet</p>
            <Button asChild className="mt-4">
              <Link href="/upload">Upload your first video</Link>
            </Button>
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={selection.isAllSelected ? selection.clearSelection : selection.selectAll}
            >
              {selection.isAllSelected ? (
                <>
                  <CheckSquare className="mr-2 h-4 w-4" />
                  Deselect All
                </>
              ) : (
                <>
                  <Square className="mr-2 h-4 w-4" />
                  Select All
                </>
              )}
            </Button>
            <span className="text-sm text-muted-foreground">
              {videos.length} video{videos.length !== 1 ? "s" : ""}
            </span>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {videos.map((video) => (
              <Card
                key={video.id}
                className={`overflow-hidden transition-all ${
                  selection.isSelected(video.id)
                    ? "ring-2 ring-primary"
                    : ""
                }`}
              >
                <div className="relative">
                  <Link href={`/videos/${video.id}`}>
                    <div className="aspect-video bg-muted flex items-center justify-center">
                      <Film className="h-12 w-12 text-muted-foreground" />
                    </div>
                  </Link>
                  <div className="absolute top-2 left-2">
                    <Checkbox
                      checked={selection.isSelected(video.id)}
                      onCheckedChange={() => selection.toggle(video.id)}
                      className="h-5 w-5 bg-background/80 backdrop-blur-sm"
                    />
                  </div>
                </div>
                <CardContent className="p-4">
                  <div className="flex items-start justify-between gap-2">
                    <Link href={`/videos/${video.id}`} className="flex-1 min-w-0">
                      <h3 className="font-medium truncate">{video.filename}</h3>
                    </Link>
                  </div>
                  <div className="mt-2 flex items-center gap-2 text-sm text-muted-foreground">
                    <Clock className="h-3 w-3" />
                    {formatDuration(video.duration_seconds)}
                    <span className="mx-1">-</span>
                    {video.scene_count} scenes
                  </div>
                  <div className="mt-2 flex items-center gap-2">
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
                    <span className="text-xs text-muted-foreground">
                      {formatDistanceToNow(new Date(video.created_at), {
                        addSuffix: true,
                      })}
                    </span>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </>
      )}

      <Dialog open={showDeleteDialog} onOpenChange={setShowDeleteDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete Videos</DialogTitle>
            <DialogDescription>
              Are you sure you want to delete {selection.selectedCount} video
              {selection.selectedCount !== 1 ? "s" : ""}? This will also delete
              all associated scenes and files.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowDeleteDialog(false)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={handleDelete}
              disabled={deleteVideos.isPending}
            >
              {deleteVideos.isPending ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : null}
              Delete {selection.selectedCount} Video{selection.selectedCount !== 1 ? "s" : ""}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
