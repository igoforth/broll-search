"use client";

import { useState, useCallback } from "react";
import Image from "next/image";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { useSuggestBroll } from "@/lib/hooks";
import { getThumbnailUrl, getDownloadUrl } from "@/lib/api";
import {
  FileText,
  Loader2,
  Download,
  Clock,
  ChevronRight,
  Check,
} from "lucide-react";
import type { SearchResult, BrollSegment } from "@/lib/types";

const POOL_SIZE = 5;

function formatTime(seconds: number) {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

interface SceneCardProps {
  scene: SearchResult;
  onClick: () => void;
}

function SceneCard({ scene, onClick }: SceneCardProps) {
  return (
    <div
      className="flex items-center gap-2 p-2 rounded-lg border bg-card hover:bg-muted/50 cursor-pointer transition-colors"
      onClick={onClick}
    >
      <div className="w-20 h-12 bg-muted rounded overflow-hidden shrink-0 relative">
        <Image
          src={getThumbnailUrl(scene.scene_id)}
          alt=""
          fill
          className="object-cover"
          unoptimized
        />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm truncate">{scene.video_filename}</p>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <span className="text-primary font-medium">
            {(scene.similarity_score * 100).toFixed(0)}%
          </span>
          <Clock className="h-3 w-3" />
          <span>{scene.duration.toFixed(1)}s</span>
        </div>
      </div>
      <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
    </div>
  );
}

interface SelectedSceneCardProps {
  scene: SearchResult;
  onClick: () => void;
  onDeselect: () => void;
}

function SelectedSceneCard({
  scene,
  onClick,
  onDeselect,
}: SelectedSceneCardProps) {
  return (
    <div className="rounded-lg border-2 border-primary bg-primary/5 overflow-hidden">
      {/* Thumbnail - strictly maintains aspect-video ratio */}
      <div
        className="relative aspect-video bg-muted cursor-pointer"
        onClick={onClick}
      >
        <Image
          src={getThumbnailUrl(scene.scene_id)}
          alt=""
          fill
          className="object-cover"
          unoptimized
        />
        <div className="absolute inset-0 bg-linear-to-t from-black/60 to-transparent" />
        <div className="absolute bottom-2 left-2 right-2 flex items-end justify-between">
          <div className="text-white">
            <p className="text-sm font-medium truncate">
              {scene.video_filename}
            </p>
            <div className="flex items-center gap-2 text-xs opacity-90">
              <span className="font-semibold">
                {(scene.similarity_score * 100).toFixed(0)}% match
              </span>
              <span>·</span>
              <span>{scene.duration.toFixed(1)}s</span>
            </div>
          </div>
        </div>
      </div>
      {/* Actions */}
      <div className="flex items-center justify-between p-2 bg-primary/10 shrink-0">
        <span className="text-xs font-medium text-primary flex items-center gap-1">
          <Check className="h-3.5 w-3.5" />
          Selected
        </span>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            className="h-7 text-xs"
            onClick={onClick}
          >
            Preview
          </Button>
          <Button
            variant="outline"
            size="sm"
            className="h-7 text-xs"
            onClick={onDeselect}
          >
            Remove
          </Button>
        </div>
      </div>
    </div>
  );
}

interface PoolSceneCardProps {
  scene: SearchResult;
  onView: () => void;
  onSelect: () => void;
  onDismiss: () => void;
}

function PoolSceneCard({
  scene,
  onView,
  onSelect,
  onDismiss,
}: PoolSceneCardProps) {
  return (
    <div className="flex items-center gap-3 p-3 rounded-lg border bg-card min-h-16">
      <div
        className="w-24 h-14 bg-muted rounded overflow-hidden shrink-0 relative cursor-pointer"
        onClick={onView}
      >
        <Image
          src={getThumbnailUrl(scene.scene_id)}
          alt=""
          fill
          className="object-cover"
          unoptimized
        />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm truncate">{scene.video_filename}</p>
        <div className="flex items-center gap-2 text-xs text-muted-foreground mt-0.5">
          <span className="text-primary font-medium">
            {(scene.similarity_score * 100).toFixed(0)}%
          </span>
          <Clock className="h-3 w-3" />
          <span>{formatTime(scene.start_time)} - {formatTime(scene.end_time)}</span>
        </div>
      </div>
      <div className="flex items-center gap-2 shrink-0">
        <Button
          variant="outline"
          size="sm"
          className="h-8 px-3 text-xs"
          onClick={onView}
        >
          Preview
        </Button>
        <Button
          variant="outline"
          size="sm"
          className="h-8 px-3 text-xs"
          onClick={onDismiss}
        >
          Skip
        </Button>
        <Button
          variant="default"
          size="sm"
          className="h-8 px-3 text-xs"
          onClick={onSelect}
        >
          Use
        </Button>
      </div>
    </div>
  );
}

export function BrollToolClient() {
  const [transcript, setTranscript] = useState("");
  const [uniqueMode, setUniqueMode] = useState(false);
  const [selectedScene, setSelectedScene] = useState<SearchResult | null>(null);

  // Immutable data from API
  const [segments, setSegments] = useState<BrollSegment[]>([]);

  // Masking state - never modify the original pools
  const [chosenScenes, setChosenScenes] = useState<Map<number, string>>(
    new Map(),
  ); // segment index -> scene_id
  const [dismissedScenes, setDismissedScenes] = useState<Map<number, Set<string>>>(
    new Map(),
  ); // segment index -> set of dismissed scene_ids

  // All scenes lookup for quick access
  const [allScenes, setAllScenes] = useState<Map<string, SearchResult>>(
    new Map(),
  );

  const suggestBroll = useSuggestBroll();

  // Compute which scene IDs are chosen across all segments
  const usedSceneIds = new Set(chosenScenes.values());

  // Get visible pool for a segment (filter out used and dismissed)
  const getVisiblePool = useCallback(
    (segment: BrollSegment): SearchResult[] => {
      const dismissed = dismissedScenes.get(segment.segment_index) || new Set();
      return segment.suggestions.filter(
        (s) => !usedSceneIds.has(s.scene_id) && !dismissed.has(s.scene_id),
      );
    },
    [usedSceneIds, dismissedScenes],
  );

  // Get chosen scene for a segment
  const getChosenScene = useCallback(
    (segmentIndex: number): SearchResult | null => {
      const sceneId = chosenScenes.get(segmentIndex);
      return sceneId ? allScenes.get(sceneId) || null : null;
    },
    [chosenScenes, allScenes],
  );

  const handleSubmit = async () => {
    if (!transcript.trim()) return;

    const result = await suggestBroll.mutateAsync({
      transcript,
      suggestions_per_segment: POOL_SIZE,
      unique_scenes: uniqueMode,
    });

    setSegments(result.segments);

    // Build scene lookup
    const sceneLookup = new Map<string, SearchResult>();
    for (const segment of result.segments) {
      for (const scene of segment.suggestions) {
        sceneLookup.set(scene.scene_id, scene);
      }
    }
    setAllScenes(sceneLookup);

    // Reset masks
    setChosenScenes(new Map());
    setDismissedScenes(new Map());
  };

  const handleSelectScene = useCallback((segmentIndex: number, sceneId: string) => {
    setChosenScenes((prev) => {
      const next = new Map(prev);
      next.set(segmentIndex, sceneId);
      return next;
    });
  }, []);

  const handleDeselectScene = useCallback((segmentIndex: number) => {
    setChosenScenes((prev) => {
      const next = new Map(prev);
      next.delete(segmentIndex);
      return next;
    });
  }, []);

  const handleDismissScene = useCallback((segmentIndex: number, sceneId: string) => {
    setDismissedScenes((prev) => {
      const next = new Map(prev);
      const dismissed = new Set(next.get(segmentIndex) || []);
      dismissed.add(sceneId);
      next.set(segmentIndex, dismissed);
      return next;
    });
  }, []);

  // Render standard mode
  if (!uniqueMode) {
    return (
      <>
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center justify-between">
                <span className="flex items-center gap-2">
                  <FileText className="h-5 w-5" />
                  Transcript
                </span>
                <div className="flex items-center gap-2">
                  <Switch
                    id="unique-mode"
                    checked={uniqueMode}
                    onCheckedChange={setUniqueMode}
                  />
                  <Label htmlFor="unique-mode" className="text-sm font-normal">
                    Unique Scenes
                  </Label>
                </div>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <Textarea
                placeholder="Paste your transcript here. Each sentence will be analyzed for B-roll suggestions..."
                value={transcript}
                onChange={(e) => setTranscript(e.target.value)}
                className="min-h-75 resize-none"
              />
              <Button
                onClick={handleSubmit}
                disabled={suggestBroll.isPending || !transcript.trim()}
                className="w-full"
              >
                {suggestBroll.isPending ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : null}
                Find B-Roll
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>
                B-Roll Suggestions
                {suggestBroll.data && (
                  <span className="text-sm font-normal text-muted-foreground ml-2">
                    ({segments.length} segments,{" "}
                    {suggestBroll.data.processing_time_ms.toFixed(0)}ms)
                  </span>
                )}
              </CardTitle>
            </CardHeader>
            <CardContent>
              {suggestBroll.isPending ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="h-8 w-8 animate-spin" />
                </div>
              ) : segments.length === 0 ? (
                <div className="text-center py-12 text-muted-foreground">
                  <FileText className="h-12 w-12 mx-auto mb-4 opacity-50" />
                  <p>
                    Enter a transcript and click &quot;Find B-Roll&quot; to get
                    suggestions
                  </p>
                </div>
              ) : (
                <ScrollArea className="h-100 pr-4">
                  <div className="space-y-6">
                    {segments.map((segment, index) => (
                      <div key={index}>
                        <div className="flex items-start gap-2 mb-3">
                          <span className="bg-primary text-primary-foreground text-xs font-medium px-2 py-1 rounded shrink-0">
                            {index + 1}
                          </span>
                          <p className="text-sm font-medium">{segment.text}</p>
                        </div>
                        {segment.suggestions.length === 0 ? (
                          <p className="text-sm text-muted-foreground ml-8">
                            No matching B-roll found
                          </p>
                        ) : (
                          <div className="ml-8 space-y-2">
                            {segment.suggestions.map((suggestion) => (
                              <SceneCard
                                key={suggestion.scene_id}
                                scene={suggestion}
                                onClick={() => setSelectedScene(suggestion)}
                              />
                            ))}
                          </div>
                        )}
                        {index < segments.length - 1 && (
                          <Separator className="mt-4" />
                        )}
                      </div>
                    ))}
                  </div>
                </ScrollArea>
              )}
            </CardContent>
          </Card>
        </div>

        <Dialog
          open={!!selectedScene}
          onOpenChange={() => setSelectedScene(null)}
        >
          <DialogContent className="max-w-2xl">
            <DialogHeader>
              <DialogTitle>B-Roll Preview</DialogTitle>
            </DialogHeader>
            {selectedScene && (
              <div className="space-y-4">
                <div className="aspect-video bg-muted rounded-lg overflow-hidden">
                  <video
                    src={getDownloadUrl(selectedScene.scene_id)}
                    controls
                    className="w-full h-full"
                    poster={getThumbnailUrl(selectedScene.scene_id)}
                    autoPlay
                  />
                </div>
                <div className="grid grid-cols-2 gap-4 text-sm">
                  <div>
                    <p className="text-muted-foreground">Source Video</p>
                    <p className="font-medium">
                      {selectedScene.video_filename}
                    </p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Match Score</p>
                    <p className="font-medium">
                      {(selectedScene.similarity_score * 100).toFixed(1)}%
                    </p>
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
                    <p className="text-sm text-muted-foreground">
                      Scene Caption
                    </p>
                    <p className="text-sm">{selectedScene.caption}</p>
                  </div>
                )}
                <Button asChild className="w-full">
                  <a href={getDownloadUrl(selectedScene.scene_id)} download>
                    <Download className="mr-2 h-4 w-4" />
                    Download B-Roll Clip
                  </a>
                </Button>
              </div>
            )}
          </DialogContent>
        </Dialog>
      </>
    );
  }

  // Render unique mode
  return (
    <>
      <div className="space-y-4">
        <Card>
          <CardHeader className="pb-4">
            <CardTitle className="flex items-center justify-between">
              <span className="flex items-center gap-2">
                <FileText className="h-5 w-5" />
                Transcript
              </span>
              <div className="flex items-center gap-2">
                <Switch
                  id="unique-mode"
                  checked={uniqueMode}
                  onCheckedChange={setUniqueMode}
                />
                <Label htmlFor="unique-mode" className="text-sm font-normal">
                  Unique Scenes
                </Label>
              </div>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <Textarea
              placeholder="Paste your transcript here. Each sentence will be analyzed for B-roll suggestions..."
              value={transcript}
              onChange={(e) => setTranscript(e.target.value)}
              className="min-h-24 resize-none"
            />
            <Button
              onClick={handleSubmit}
              disabled={suggestBroll.isPending || !transcript.trim()}
              className="w-full"
            >
              {suggestBroll.isPending ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : null}
              Find B-Roll
            </Button>
          </CardContent>
        </Card>

        {(segments.length > 0 || suggestBroll.isPending) && (
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base">
                Assign B-Roll
                {suggestBroll.data && (
                  <span className="text-sm font-normal text-muted-foreground ml-2">
                    ({segments.length} segments,{" "}
                    {suggestBroll.data.processing_time_ms.toFixed(0)}ms)
                  </span>
                )}
              </CardTitle>
            </CardHeader>
            <CardContent>
              {suggestBroll.isPending ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="h-8 w-8 animate-spin" />
                </div>
              ) : (
                <ScrollArea className="h-[calc(100vh-380px)] pr-4">
                  <div className="space-y-4">
                    {segments.map((segment) => {
                      const chosen = getChosenScene(segment.segment_index);
                      const pool = getVisiblePool(segment);

                      return (
                        <div
                          key={segment.segment_index}
                          className="grid grid-cols-1 lg:grid-cols-2 gap-6 p-5 rounded-lg border bg-muted/30 items-start"
                        >
                          {/* Left: Segment + Chosen */}
                          <div className="flex flex-col gap-3">
                            <div className="flex items-start gap-2 shrink-0">
                              <span className="bg-primary text-primary-foreground text-xs font-medium px-2 py-1 rounded shrink-0">
                                {segment.segment_index + 1}
                              </span>
                              <p className="text-sm font-medium leading-relaxed">
                                {segment.text}
                              </p>
                            </div>

                            {chosen ? (
                              <SelectedSceneCard
                                scene={chosen}
                                onClick={() => setSelectedScene(chosen)}
                                onDeselect={() =>
                                  handleDeselectScene(segment.segment_index)
                                }
                              />
                            ) : (
                              <div className="flex items-center justify-center h-32 rounded-lg border-2 border-dashed border-muted-foreground/25 text-muted-foreground text-sm">
                                Select a scene from the options
                              </div>
                            )}
                          </div>

                          {/* Right: Options */}
                          <div className="flex flex-col">
                            <p className="text-xs text-muted-foreground font-medium mb-2">
                              Options ({pool.length})
                            </p>
                            {pool.length > 0 ? (
                              <div className="space-y-2 overflow-y-auto pr-1 max-h-64">
                                {pool.map((scene) => (
                                  <PoolSceneCard
                                    key={scene.scene_id}
                                    scene={scene}
                                    onView={() => setSelectedScene(scene)}
                                    onSelect={() =>
                                      handleSelectScene(
                                        segment.segment_index,
                                        scene.scene_id,
                                      )
                                    }
                                    onDismiss={() =>
                                      handleDismissScene(
                                        segment.segment_index,
                                        scene.scene_id,
                                      )
                                    }
                                  />
                                ))}
                              </div>
                            ) : (
                              <p className="text-sm text-muted-foreground py-4 text-center">
                                No more options available
                              </p>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </ScrollArea>
              )}
            </CardContent>
          </Card>
        )}
      </div>

      <Dialog
        open={!!selectedScene}
        onOpenChange={() => setSelectedScene(null)}
      >
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>B-Roll Preview</DialogTitle>
          </DialogHeader>
          {selectedScene && (
            <div className="space-y-4">
              <div className="aspect-video bg-muted rounded-lg overflow-hidden">
                <video
                  src={getDownloadUrl(selectedScene.scene_id)}
                  controls
                  className="w-full h-full"
                  poster={getThumbnailUrl(selectedScene.scene_id)}
                  autoPlay
                />
              </div>
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <p className="text-muted-foreground">Source Video</p>
                  <p className="font-medium">{selectedScene.video_filename}</p>
                </div>
                <div>
                  <p className="text-muted-foreground">Match Score</p>
                  <p className="font-medium">
                    {(selectedScene.similarity_score * 100).toFixed(1)}%
                  </p>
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
                  <p className="text-sm text-muted-foreground">Scene Caption</p>
                  <p className="text-sm">{selectedScene.caption}</p>
                </div>
              )}
              <Button asChild className="w-full">
                <a href={getDownloadUrl(selectedScene.scene_id)} download>
                  <Download className="mr-2 h-4 w-4" />
                  Download B-Roll Clip
                </a>
              </Button>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}
