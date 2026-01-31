"use client";

import { useState, useRef, useEffect } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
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
import { useScenes, useDeleteScenes, useSelection } from "@/lib/hooks";
import { revalidateScenes, revalidateStats } from "@/app/actions";
import { getThumbnailUrl, getDownloadUrl } from "@/lib/api";
import {
  Loader2,
  Download,
  Trash2,
  Clock,
  Film,
  CheckSquare,
  Square,
  X,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import type { SceneList } from "@/lib/types";

const STATUSES = ["pending", "transcribed", "captioned", "complete"];
const PAGE_SIZE = 24;

function formatTime(seconds: number) {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

export function ScenesClient({ initialData }: { initialData: SceneList }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const statusFilter = searchParams.get("status") || "";
  const [page, setPage] = useState(0);

  const [showDeleteDialog, setShowDeleteDialog] = useState(false);

  const { data, isLoading, isFetching } = useScenes(
    {
      processing_status: statusFilter || undefined,
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
    },
    { initialData },
  );

  // Track the last successfully loaded page to detect page transitions
  const loadedPageRef = useRef(0);
  useEffect(() => {
    if (!isFetching && data) {
      loadedPageRef.current = page;
    }
  }, [isFetching, data, page]);

  // Show loading state on initial load or when navigating to a different page
  const showLoading =
    isLoading || (isFetching && loadedPageRef.current !== page);

  const deleteScenes = useDeleteScenes();
  const selection = useSelection(data?.scenes);

  const setStatusFilter = (status: string) => {
    const params = new URLSearchParams(searchParams.toString());
    if (status) {
      params.set("status", status);
    } else {
      params.delete("status");
    }
    setPage(0); // Reset to first page on filter change
    router.push(`/scenes?${params.toString()}`);
  };

  const handleBulkDelete = async () => {
    if (selection.selectedCount > 0) {
      const idsToDelete = selection.selectedIds;
      await deleteScenes.mutateAsync(idsToDelete);
      selection.clearSelection();
      setShowDeleteDialog(false);
      await revalidateScenes(idsToDelete);
      await revalidateStats();
    }
  };

  const handleBulkDownload = () => {
    selection.selectedIds.forEach((id) => {
      const link = document.createElement("a");
      link.href = getDownloadUrl(id);
      link.download = "";
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    });
  };

  const scenes = data?.scenes || [];
  const total = data?.total || 0;
  const totalPages = Math.ceil(total / PAGE_SIZE);

  return (
    <>
      <div className="flex items-center justify-between flex-wrap gap-4">
        <h1 className="text-2xl font-bold">Scene Browser</h1>
        <div className="flex gap-2 flex-wrap">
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
              <Button variant="outline" size="sm" onClick={handleBulkDownload}>
                <Download className="mr-2 h-4 w-4" />
                Download Selected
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
        </div>
      </div>

      <div className="flex gap-2 flex-wrap">
        <Button
          variant={statusFilter === "" ? "default" : "outline"}
          size="sm"
          onClick={() => setStatusFilter("")}
        >
          All
        </Button>
        {STATUSES.map((status) => (
          <Button
            key={status}
            variant={statusFilter === status ? "default" : "outline"}
            size="sm"
            onClick={() => setStatusFilter(status)}
          >
            {status.charAt(0).toUpperCase() + status.slice(1)}
          </Button>
        ))}
      </div>

      {showLoading ? (
        <div className="flex items-center justify-center py-12">
          <Loader2 className="h-8 w-8 animate-spin" />
        </div>
      ) : scenes.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-12">
            <Film className="h-12 w-12 text-muted-foreground mb-4" />
            <p className="text-muted-foreground">No scenes found</p>
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="flex items-center justify-between gap-4 flex-wrap">
            <div className="flex items-center gap-4">
              <Button
                variant="outline"
                size="sm"
                onClick={
                  selection.isAllSelected
                    ? selection.clearSelection
                    : selection.selectAll
                }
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
                Showing {scenes.length} of {total} scenes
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
                <span className="text-sm text-muted-foreground min-w-20 text-center">
                  Page {page + 1} of {totalPages}
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    setPage((p) => Math.min(totalPages - 1, p + 1))
                  }
                  disabled={page >= totalPages - 1}
                >
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            )}
          </div>

          <div className="grid gap-4 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
            {scenes.map((scene) => (
              <Card
                key={scene.id}
                className={`gap-2 py-2 overflow-hidden transition-all ${
                  selection.isSelected(scene.id) ? "ring-2 ring-primary" : ""
                }`}
              >
                <div className="px-3 pt-2">
                  <Checkbox
                    checked={selection.isSelected(scene.id)}
                    onCheckedChange={() => selection.toggle(scene.id)}
                    className="h-5 w-5"
                  />
                </div>
                <Link
                  href={`/scenes/${scene.id}`}
                  className="aspect-video bg-muted cursor-pointer relative block"
                >
                  <Image
                    src={getThumbnailUrl(scene.id)}
                    alt={`Scene ${scene.scene_index}`}
                    fill
                    className="object-cover"
                    unoptimized
                  />
                  <div className="absolute bottom-2 right-2 bg-black/70 text-white text-xs px-2 py-1 rounded flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    {scene.duration.toFixed(1)}s
                  </div>
                </Link>
                <CardContent className="p-3">
                  <p className="text-sm font-medium truncate">
                    {scene.video_filename}
                  </p>
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <span>
                      Scene {scene.scene_index + 1} -{" "}
                      {formatTime(scene.start_time)}
                    </span>
                    <Badge
                      variant={
                        scene.processing_status === "complete"
                          ? "default"
                          : scene.processing_status === "pending"
                            ? "outline"
                            : "secondary"
                      }
                    >
                      {scene.processing_status.charAt(0).toUpperCase() +
                        scene.processing_status.slice(1)}
                    </Badge>
                  </div>
                  {scene.caption && (
                    <p className="text-xs text-muted-foreground mt-1 line-clamp-2">
                      {scene.caption}
                    </p>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        </>
      )}

      <Dialog open={showDeleteDialog} onOpenChange={setShowDeleteDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete Scenes</DialogTitle>
            <DialogDescription>
              Are you sure you want to delete {selection.selectedCount} scene
              {selection.selectedCount !== 1 ? "s" : ""}? This action cannot be
              undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setShowDeleteDialog(false)}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={handleBulkDelete}
              disabled={deleteScenes.isPending}
            >
              {deleteScenes.isPending ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : null}
              Delete {selection.selectedCount} Scene
              {selection.selectedCount !== 1 ? "s" : ""}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
