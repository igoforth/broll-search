"use client";

import { useState, useRef, useEffect } from "react";
import Link from "next/link";
import Image from "next/image";
import { useRouter, useSearchParams } from "next/navigation";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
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
import {
  useVideos,
  useVideoFilters,
  useDeleteVideos,
  useSelection,
} from "@/lib/hooks";
import {
  revalidateVideos,
  revalidateStats,
  revalidateScenes,
} from "@/app/actions";
import { getVideoThumbnailUrl } from "@/lib/api";
import {
  Loader2,
  Trash2,
  Film,
  Clock,
  Search,
  CheckSquare,
  Square,
  X,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import { timeAgo } from "@/lib/utils";
import type { VideoList } from "@/lib/types";

function formatDuration(seconds: number | null) {
  if (!seconds) return "Unknown";
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

const STATUSES = ["pending", "processing", "completed", "failed"];
const PAGE_SIZE = 24;

export function VideosClient({ initialData }: { initialData: VideoList }) {
  const router = useRouter();
  const searchParams = useSearchParams();

  // Read filters from URL
  const statusFilter = searchParams.get("status") || "";
  const genreFilter = searchParams.get("genre") || "";
  const yearFilter = searchParams.get("year") || "";
  const showNameFilter = searchParams.get("show_name") || "";
  const searchFilter = searchParams.get("search") || "";

  const [page, setPage] = useState(0);
  const [searchInput, setSearchInput] = useState(searchFilter);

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
    router.push(`/videos?${params.toString()}`);
  };

  const { data: filtersData } = useVideoFilters();

  const { data, isLoading, isFetching } = useVideos(
    {
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
      status: statusFilter || undefined,
      genre: genreFilter || undefined,
      year: yearFilter ? Number(yearFilter) : undefined,
      show_name: showNameFilter || undefined,
      search: searchFilter || undefined,
    },
    { initialData },
  );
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
  const showLoading =
    isLoading || (isFetching && loadedPageRef.current !== page);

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

  const hasFilters =
    statusFilter || genreFilter || yearFilter || showNameFilter || searchFilter;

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
                <X className="mr-2 size-4" />
                Clear ({selection.selectedCount})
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
          <Button asChild>
            <Link href="/videos/upload">Upload Videos</Link>
          </Button>
        </div>
      </div>

      {/* Filter bar */}
      <div className="space-y-3">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 size-4 text-muted-foreground" />
          <Input
            placeholder="Search by title or filename..."
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            className="pl-9"
          />
        </div>

        <div className="flex gap-2 flex-wrap items-center">
          {/* Status buttons */}
          <Button
            variant={statusFilter === "" ? "default" : "outline"}
            size="sm"
            onClick={() => setFilter("status", "")}
          >
            All
          </Button>
          {STATUSES.map((s) => (
            <Button
              key={s}
              variant={statusFilter === s ? "default" : "outline"}
              size="sm"
              onClick={() => setFilter("status", s)}
            >
              {s.charAt(0).toUpperCase() + s.slice(1)}
            </Button>
          ))}

          {/* Metadata dropdowns */}
          {filtersData && filtersData.genres.length > 0 && (
            <select
              value={genreFilter}
              onChange={(e) => setFilter("genre", e.target.value)}
              className="h-8 rounded-md border border-input bg-background px-2 text-sm"
            >
              <option value="">All genres</option>
              {filtersData.genres.map((g) => (
                <option key={g} value={g}>
                  {g}
                </option>
              ))}
            </select>
          )}

          {filtersData && filtersData.years.length > 0 && (
            <select
              value={yearFilter}
              onChange={(e) => setFilter("year", e.target.value)}
              className="h-8 rounded-md border border-input bg-background px-2 text-sm"
            >
              <option value="">All years</option>
              {filtersData.years.map((y) => (
                <option key={y} value={String(y)}>
                  {y}
                </option>
              ))}
            </select>
          )}

          {filtersData && filtersData.show_names.length > 0 && (
            <select
              value={showNameFilter}
              onChange={(e) => setFilter("show_name", e.target.value)}
              className="h-8 rounded-md border border-input bg-background px-2 text-sm"
            >
              <option value="">All shows</option>
              {filtersData.show_names.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          )}

          {hasFilters && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => router.push("/videos")}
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
      ) : videos.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-12">
            <Film className="h-12 w-12 text-muted-foreground mb-4" />
            <p className="text-muted-foreground">
              {hasFilters ? "No videos match your filters" : "No videos yet"}
            </p>
            {!hasFilters && (
              <Button asChild className="mt-4">
                <Link href="/videos/upload">Upload your first video</Link>
              </Button>
            )}
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="flex items-center justify-between gap-4 flex-wrap">
            <div className="flex items-center gap-2">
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

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {videos.map((video) => (
              <Card
                key={video.id}
                className={`gap-2 py-2 overflow-hidden transition-all ${
                  selection.isSelected(video.id) ? "ring-2 ring-primary" : ""
                }`}
              >
                <div className="px-3 pt-2">
                  <Checkbox
                    checked={selection.isSelected(video.id)}
                    onCheckedChange={() => selection.toggle(video.id)}
                    className="size-5"
                  />
                </div>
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
                <CardContent className="p-4">
                  <Link href={`/videos/${video.id}`} className="block min-w-0">
                    <h3 className="font-medium truncate">
                      {video.title || video.filename}
                    </h3>
                  </Link>
                  {video.title && (
                    <p className="text-xs text-muted-foreground truncate">
                      {video.filename}
                    </p>
                  )}
                  <div className="mt-2 flex items-center gap-2 text-sm text-muted-foreground">
                    <Clock className="size-3" />
                    {formatDuration(video.duration_seconds)}
                    <span className="mx-1">-</span>
                    {video.scene_count} scenes
                  </div>
                  {(video.genre || video.year) && (
                    <div className="mt-1 text-xs text-muted-foreground truncate">
                      {[video.genre, video.year].filter(Boolean).join(" · ")}
                    </div>
                  )}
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
                      {timeAgo(video.created_at)}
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
            <Button
              variant="outline"
              onClick={() => setShowDeleteDialog(false)}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={handleDelete}
              disabled={deleteVideos.isPending}
            >
              {deleteVideos.isPending ? (
                <Loader2 className="mr-2 size-4 animate-spin" />
              ) : null}
              Delete {selection.selectedCount} Video
              {selection.selectedCount !== 1 ? "s" : ""}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
