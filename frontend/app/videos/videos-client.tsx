"use client";

import { useState, useRef, useEffect } from "react";
import Link from "next/link";
import Image from "next/image";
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
import { revalidateVideos, revalidateStats, revalidateScenes } from "@/app/actions";
import { getVideoThumbnailUrl } from "@/lib/api";
import { Loader2, Trash2, Film, Clock, CheckSquare, Square, X, ChevronLeft, ChevronRight } from "lucide-react";
import { formatDistanceToNow } from "date-fns";
import type { Video, VideoList } from "@/lib/types";

function formatDuration(seconds: number | null) {
  if (!seconds) return "Unknown";
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

const PAGE_SIZE = 24;

export function VideosClient({ initialData }: { initialData: VideoList }) {
  const [page, setPage] = useState(0);
  const { data, isLoading, isFetching } = useVideos(PAGE_SIZE, page * PAGE_SIZE, { initialData });
  const videos = data?.videos || initialData.videos;
  const total = data?.total ?? initialData.total;
  const totalPages = Math.ceil(total / PAGE_SIZE);

  // Track the last successfully loaded page to detect page transitions
  const loadedPageRef = useRef(0);
  useEffect(() => {
    if (!isFetching && data) {
      loadedPageRef.current = page;
    }
  }, [isFetching, data, page]);

  // Show loading state on initial load or when navigating to a different page
  const showLoading = isLoading || (isFetching && loadedPageRef.current !== page);

  const deleteVideos = useDeleteVideos();
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const selection = useSelection(videos);

  const handleDelete = async () => {
    if (selection.selectedCount > 0) {
      const idsToDelete = selection.selectedIds;
      await deleteVideos.mutateAsync(idsToDelete);
      selection.clearSelection();
      setShowDeleteDialog(false);
      await revalidateVideos(idsToDelete);
      await revalidateScenes();
      await revalidateStats();
    }
  };

  return (
    <>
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
            <Link href="/videos/upload">Upload Videos</Link>
          </Button>
        </div>
      </div>

      {showLoading ? (
        <div className="flex items-center justify-center py-12">
          <Loader2 className="h-8 w-8 animate-spin" />
        </div>
      ) : videos.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-12">
            <Film className="h-12 w-12 text-muted-foreground mb-4" />
            <p className="text-muted-foreground">No videos yet</p>
            <Button asChild className="mt-4">
              <Link href="/videos/upload">Upload your first video</Link>
            </Button>
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="flex items-center justify-between gap-4 flex-wrap">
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
                Showing {videos.length} of {total} video{total !== 1 ? "s" : ""}
              </span>
            </div>
            {totalPages > 1 && (
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                  disabled={page === 0}
                >
                  <ChevronLeft className="h-4 w-4" />
                </Button>
                <span className="text-sm text-muted-foreground min-w-[80px] text-center">
                  Page {page + 1} of {totalPages}
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                  disabled={page >= totalPages - 1}
                >
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            )}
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
                    <div className="aspect-video bg-muted relative">
                      {video.scene_count > 0 ? (
                        <Image
                          src={getVideoThumbnailUrl(video.id)}
                          alt={video.filename}
                          fill
                          className="object-cover"
                          unoptimized
                        />
                      ) : (
                        <div className="flex h-full items-center justify-center">
                          <Film className="h-12 w-12 text-muted-foreground" />
                        </div>
                      )}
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
    </>
  );
}
