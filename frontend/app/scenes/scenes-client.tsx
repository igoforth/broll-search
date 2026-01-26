"use client";

import { useState, useRef, useEffect } from "react";
import Image from "next/image";
import { useRouter, useSearchParams } from "next/navigation";
import { Card, CardContent } from "@/components/ui/card";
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
import { revalidateScenes } from "@/app/actions";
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
import type { Scene, SceneList } from "@/lib/types";

const STATUSES = ["pending", "captioned", "embedded", "complete"];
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

  const [selectedScene, setSelectedScene] = useState<Scene | null>(null);
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const { data, isLoading, isFetching } = useScenes(
    {
      processing_status: statusFilter || undefined,
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
    },
    { initialData }
  );

  // Track the last successfully loaded page to detect page transitions
  const loadedPageRef = useRef(0);
  useEffect(() => {
    if (!isFetching && data) {
      loadedPageRef.current = page;
    }
  }, [isFetching, data, page]);

  // Show loading state on initial load or when navigating to a different page
  const showLoading = isLoading || (isFetching && loadedPageRef.current !== page);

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
      await revalidateScenes();
    }
  };

  const handleSingleDelete = async (scene: Scene) => {
    if (!confirmDelete) {
      setConfirmDelete(true);
      return;
    }
    await deleteScenes.mutateAsync([scene.id]);
    setSelectedScene(null);
    setConfirmDelete(false);
    await revalidateScenes();
  };

  const handleClosePreview = () => {
    setSelectedScene(null);
    setConfirmDelete(false);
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
            {status}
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

          <div className="grid gap-4 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
            {scenes.map((scene) => (
              <Card
                key={scene.id}
                className={`overflow-hidden transition-all ${
                  selection.isSelected(scene.id) ? "ring-2 ring-primary" : ""
                }`}
              >
                <div className="relative">
                  <div
                    className="aspect-video bg-muted cursor-pointer relative"
                    onClick={() => setSelectedScene(scene)}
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
                  </div>
                  <div className="absolute top-2 left-2">
                    <Checkbox
                      checked={selection.isSelected(scene.id)}
                      onCheckedChange={() => selection.toggle(scene.id)}
                      className="h-5 w-5 bg-background/80 backdrop-blur-sm"
                    />
                  </div>
                </div>
                <CardContent className="p-3">
                  <p className="text-sm font-medium truncate">
                    {scene.video_filename}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Scene {scene.scene_index + 1} - {formatTime(scene.start_time)}
                  </p>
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

      <Dialog open={!!selectedScene} onOpenChange={handleClosePreview}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Scene Preview</DialogTitle>
          </DialogHeader>
          {selectedScene && (
            <div className="space-y-4">
              <div className="aspect-video bg-muted rounded-lg overflow-hidden">
                <video
                  src={getDownloadUrl(selectedScene.id)}
                  controls
                  className="w-full h-full"
                  poster={getThumbnailUrl(selectedScene.id)}
                />
              </div>
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <p className="text-muted-foreground">Video</p>
                  <p className="font-medium">{selectedScene.video_filename}</p>
                </div>
                <div>
                  <p className="text-muted-foreground">Scene Index</p>
                  <p className="font-medium">{selectedScene.scene_index + 1}</p>
                </div>
                <div>
                  <p className="text-muted-foreground">Time Range</p>
                  <p className="font-medium">
                    {formatTime(selectedScene.start_time)} -{" "}
                    {formatTime(selectedScene.end_time)}
                  </p>
                </div>
                <div>
                  <p className="text-muted-foreground">Duration</p>
                  <p className="font-medium">
                    {selectedScene.duration.toFixed(2)}s
                  </p>
                </div>
              </div>
              {selectedScene.caption && (
                <div>
                  <p className="text-sm text-muted-foreground">Caption</p>
                  <p className="text-sm">{selectedScene.caption}</p>
                </div>
              )}
              <div className="flex gap-2">
                <Button asChild className="flex-1">
                  <a href={getDownloadUrl(selectedScene.id)} download>
                    <Download className="mr-2 h-4 w-4" />
                    Download
                  </a>
                </Button>
                <Button
                  variant={confirmDelete ? "destructive" : "outline"}
                  onClick={() => handleSingleDelete(selectedScene)}
                  disabled={deleteScenes.isPending}
                  className="min-w-[100px]"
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
          )}
        </DialogContent>
      </Dialog>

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
            <Button variant="outline" onClick={() => setShowDeleteDialog(false)}>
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
