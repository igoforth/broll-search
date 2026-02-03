"use client";

import { useState, useRef, useEffect } from "react";
import Image from "next/image";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Card, CardContent } from "@/components/ui/card";
import { SceneCardMeta } from "@/components/scene-card-meta";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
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
  Search,
  CheckSquare,
  Square,
  X,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import type { SceneList } from "@/lib/types";

const TAGS = ["transcript", "caption", "image"];
const PAGE_SIZE = 24;

import { formatTime } from "@/lib/utils";

export function ScenesClient({ initialData }: { initialData: SceneList }) {
  const router = useRouter();
  const searchParams = useSearchParams();

  // Read filters from URL
  const tagsParam = searchParams.get("tags") || "";
  const activeTags = tagsParam ? tagsParam.split(",").filter(Boolean) : [];
  const searchFilter = searchParams.get("search") || "";
  const minDurationFilter = searchParams.get("min_duration") || "";
  const maxDurationFilter = searchParams.get("max_duration") || "";

  const [page, setPage] = useState(0);
  const [searchInput, setSearchInput] = useState(searchFilter);

  const [showDeleteDialog, setShowDeleteDialog] = useState(false);

  // Debounce search input
  const searchTimerRef = useRef<ReturnType<typeof setTimeout>>();
  useEffect(() => {
    if (searchInput === searchFilter) return;
    searchTimerRef.current = setTimeout(() => {
      setFilter("search", searchInput);
    }, 300);
    return () => clearTimeout(searchTimerRef.current);
  }, [searchInput]); // eslint-disable-line react-hooks/exhaustive-deps

  const setFilter = (key: string, value: string) => {
    const params = new URLSearchParams(searchParams.toString());
    if (value) {
      params.set(key, value);
    } else {
      params.delete(key);
    }
    setPage(0);
    router.push(`/scenes?${params.toString()}`);
  };

  const toggleTag = (tag: string) => {
    const next = activeTags.includes(tag)
      ? activeTags.filter((t) => t !== tag)
      : [...activeTags, tag];
    setFilter("tags", next.join(","));
  };

  const { data, isLoading, isFetching } = useScenes(
    {
      processing_tags: activeTags.length > 0 ? activeTags.join(",") : undefined,
      search: searchFilter || undefined,
      min_duration: minDurationFilter ? Number(minDurationFilter) : undefined,
      max_duration: maxDurationFilter ? Number(maxDurationFilter) : undefined,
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

  const hasFilters =
    activeTags.length > 0 ||
    searchFilter ||
    minDurationFilter ||
    maxDurationFilter;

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
                <X className="mr-2 size-4" />
                Clear ({selection.selectedCount})
              </Button>
              <Button variant="outline" size="sm" onClick={handleBulkDownload}>
                <Download className="mr-2 size-4" />
                Download Selected
              </Button>
              <Button
                variant="destructive"
                size="sm"
                onClick={() => setShowDeleteDialog(true)}
              >
                <Trash2 className="mr-2 size-4" />
                Delete Selected
              </Button>
            </>
          )}
        </div>
      </div>

      {/* Filter bar */}
      <div className="space-y-3">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 size-4 text-muted-foreground" />
          <Input
            placeholder="Search captions and transcripts..."
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            className="pl-9"
          />
        </div>

        <div className="flex gap-2 flex-wrap items-center">
          {/* Tag filter toggles (multi-select) */}
          <Button
            variant={activeTags.length === 0 ? "default" : "outline"}
            size="sm"
            onClick={() => setFilter("tags", "")}
          >
            All
          </Button>
          {TAGS.map((tag) => (
            <Button
              key={tag}
              variant={activeTags.includes(tag) ? "default" : "outline"}
              size="sm"
              onClick={() => toggleTag(tag)}
            >
              {tag.charAt(0).toUpperCase() + tag.slice(1)}
            </Button>
          ))}

          {/* Duration filters */}
          <div className="flex items-center gap-1 ml-2">
            <Clock className="h-3.5 w-3.5 text-muted-foreground" />
            <Input
              type="number"
              placeholder="Min"
              value={minDurationFilter}
              onChange={(e) => setFilter("min_duration", e.target.value)}
              className="h-8 w-20 text-sm"
              min={0}
              step={0.5}
            />
            <span className="text-muted-foreground text-sm">-</span>
            <Input
              type="number"
              placeholder="Max"
              value={maxDurationFilter}
              onChange={(e) => setFilter("max_duration", e.target.value)}
              className="h-8 w-20 text-sm"
              min={0}
              step={0.5}
            />
            <span className="text-xs text-muted-foreground">sec</span>
          </div>

          {hasFilters && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setSearchInput("");
                router.push("/scenes");
              }}
            >
              <X className="mr-1 size-3" />
              Clear filters
            </Button>
          )}
        </div>
      </div>

      {showLoading ? (
        <div className="flex items-center justify-center py-12">
          <Loader2 className="h-8 w-8 animate-spin" />
        </div>
      ) : scenes.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-12">
            <Film className="h-12 w-12 text-muted-foreground mb-4" />
            <p className="text-muted-foreground">
              {hasFilters ? "No scenes match your filters" : "No scenes found"}
            </p>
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
                    <CheckSquare className="mr-2 size-4" />
                    Deselect All
                  </>
                ) : (
                  <>
                    <Square className="mr-2 size-4" />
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
                  <ChevronLeft className="size-4" />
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
                  <ChevronRight className="size-4" />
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
                    className="size-5"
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
                    <Clock className="size-3" />
                    {scene.duration.toFixed(1)}s
                  </div>
                </Link>
                <CardContent className="p-3">
                  <SceneCardMeta
                    videoFilename={scene.video_filename}
                    sceneIndex={scene.scene_index}
                    startTime={scene.start_time}
                    processingTags={scene.processing_tags}
                    caption={scene.caption}
                  />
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
                <Loader2 className="mr-2 size-4 animate-spin" />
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
