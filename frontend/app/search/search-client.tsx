"use client";

import { useState, useCallback, useRef, useEffect } from "react";
import NextImage from "next/image";
import { useEditor, EditorContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Image from "@tiptap/extension-image";
import Placeholder from "@tiptap/extension-placeholder";
import { Badge } from "@/components/ui/badge";
import { SceneCardMeta } from "@/components/scene-card-meta";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { useSmartSearch } from "@/lib/hooks";
import { getThumbnailUrl, getDownloadUrl } from "@/lib/api";
import { formatTime } from "@/lib/utils";
import {
  Search,
  Loader2,
  Download,
  Clock,
  ChevronRight,
  Check,
} from "lucide-react";
import type { SearchResult, SearchSegment, QueryItem } from "@/lib/types";

// --- Scene Cards ---

function SceneCard({
  scene,
  onClick,
}: {
  scene: SearchResult;
  onClick: () => void;
}) {
  return (
    <div
      className="flex items-center gap-2 p-2 rounded-lg border bg-card hover:bg-muted/50 cursor-pointer transition-colors"
      onClick={onClick}
    >
      <div className="w-20 h-12 bg-muted rounded overflow-hidden shrink-0 relative">
        <NextImage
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
          <span className="inline-flex items-center gap-1">
            <Clock className="size-3" />
            {formatTime(scene.start_time)} · {scene.duration.toFixed(1)}s
          </span>
          {scene.processing_tags.map((tag) => (
            <Badge key={tag} variant="secondary" className="text-[10px] px-1.5 py-0">
              {tag.charAt(0).toUpperCase() + tag.slice(1)}
            </Badge>
          ))}
        </div>
      </div>
      <ChevronRight className="size-4 text-muted-foreground shrink-0" />
    </div>
  );
}

function SelectedSceneCard({
  scene,
  onClick,
  onDeselect,
}: {
  scene: SearchResult;
  onClick: () => void;
  onDeselect: () => void;
}) {
  return (
    <div className="rounded-lg border-2 border-primary bg-primary/5 overflow-hidden">
      <div
        className="relative aspect-video bg-muted cursor-pointer"
        onClick={onClick}
      >
        <NextImage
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
              <span>{formatTime(scene.start_time)}</span>
              <span>·</span>
              <span>{scene.duration.toFixed(1)}s</span>
            </div>
          </div>
        </div>
      </div>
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

function PoolSceneCard({
  scene,
  onView,
  onSelect,
  onDismiss,
}: {
  scene: SearchResult;
  onView: () => void;
  onSelect: () => void;
  onDismiss: () => void;
}) {
  return (
    <div className="flex items-center gap-3 p-3 rounded-lg border bg-card min-h-16">
      <div
        className="w-24 h-14 bg-muted rounded overflow-hidden shrink-0 relative cursor-pointer"
        onClick={onView}
      >
        <NextImage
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
          <span className="inline-flex items-center gap-1">
            <Clock className="size-3" />
            {formatTime(scene.start_time)} - {formatTime(scene.end_time)}
          </span>
          {scene.processing_tags.map((tag) => (
            <Badge key={tag} variant="secondary" className="text-[10px] px-1.5 py-0">
              {tag.charAt(0).toUpperCase() + tag.slice(1)}
            </Badge>
          ))}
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

// --- Preview Dialog ---

function PreviewDialog({
  scene,
  onClose,
}: {
  scene: SearchResult | null;
  onClose: () => void;
}) {
  return (
    <Dialog open={!!scene} onOpenChange={() => onClose()}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Scene Preview</DialogTitle>
          <DialogDescription className="sr-only">
            Preview the selected scene with video playback and metadata
          </DialogDescription>
        </DialogHeader>
        {scene && (
          <div className="space-y-4">
            <div className="aspect-video bg-muted rounded-lg overflow-hidden">
              <video
                src={getDownloadUrl(scene.scene_id)}
                controls
                className="w-full h-full"
                poster={getThumbnailUrl(scene.scene_id)}
                autoPlay
              />
            </div>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <p className="text-muted-foreground">Video</p>
                <p className="font-medium">{scene.video_filename}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Similarity</p>
                <p className="font-medium">
                  {(scene.similarity_score * 100).toFixed(1)}%
                </p>
              </div>
              <div>
                <p className="text-muted-foreground">Time Range</p>
                <p className="font-medium">
                  {formatTime(scene.start_time)} - {formatTime(scene.end_time)}
                </p>
              </div>
              <div>
                <p className="text-muted-foreground">Duration</p>
                <p className="font-medium">{scene.duration.toFixed(2)}s</p>
              </div>
            </div>
            {scene.caption && (
              <div>
                <p className="text-sm text-muted-foreground">Caption</p>
                <p className="text-sm">{scene.caption}</p>
              </div>
            )}
            <Button asChild className="w-full">
              <a href={getDownloadUrl(scene.scene_id)} download>
                <Download className="mr-2 size-4" />
                Download Clip
              </a>
            </Button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

// --- Editor Helpers ---

function serializeEditor(
  editor: ReturnType<typeof useEditor>,
  imageFileMap: Map<string, File>,
): { queries: QueryItem[]; images: File[] } {
  if (!editor) return { queries: [], images: [] };

  const queries: QueryItem[] = [];
  const images: File[] = [];

  for (const node of editor.getJSON().content ?? []) {
    if (node.type === "paragraph" && node.content) {
      const text = node.content
        .map((c) => (c as { text?: string }).text ?? "")
        .join("")
        .trim();
      if (text) queries.push({ type: "text", text });
    } else if (node.type === "image") {
      queries.push({ type: "image" });
      const file = imageFileMap.get(node.attrs?.src ?? "");
      if (file) images.push(file);
    }
  }
  return { queries, images };
}

function countEditorContent(editor: ReturnType<typeof useEditor>): {
  hasText: boolean;
  hasImages: boolean;
} {
  if (!editor) return { hasText: false, hasImages: false };
  let hasText = false;
  let hasImages = false;
  for (const node of editor.getJSON().content ?? []) {
    if (node.type === "paragraph" && node.content) {
      const text = node.content
        .map((c) => (c as { text?: string }).text ?? "")
        .join("")
        .trim();
      if (text) hasText = true;
    } else if (node.type === "image") {
      hasImages = true;
    }
  }
  return { hasText, hasImages };
}

// --- Main Component ---

export function SearchClient() {
  const imageFileMapRef = useRef(new Map<string, File>());

  // Toggles
  const [segmentInput, setSegmentInput] = useState(false);
  const [uniqueScenes, setUniqueScenes] = useState(false);
  const [visualize, setVisualize] = useState(false);

  // Editor content tracking
  const [editorHasText, setEditorHasText] = useState(false);
  const [editorHasImages, setEditorHasImages] = useState(false);

  // Results
  const smartSearch = useSmartSearch();
  const segments = smartSearch.data?.segments ?? [];
  const isSegmented = smartSearch.data?.segmented ?? false;
  const isUniqueMode = smartSearch.data?.unique_mode ?? false;

  // Unique mode state
  const [chosenScenes, setChosenScenes] = useState<Map<number, string>>(
    new Map(),
  );
  const [dismissedScenes, setDismissedScenes] = useState<
    Map<number, Set<string>>
  >(new Map());
  const [allScenes, setAllScenes] = useState<Map<string, SearchResult>>(
    new Map(),
  );

  // Preview
  const [selectedScene, setSelectedScene] = useState<SearchResult | null>(null);

  // Auto-segment
  const effectiveSegment = (editorHasImages && editorHasText) || segmentInput;

  // Computed unique state
  const usedSceneIds = new Set(chosenScenes.values());

  const getVisiblePool = useCallback(
    (segment: SearchSegment): SearchResult[] => {
      const dismissed = dismissedScenes.get(segment.segment_index) || new Set();
      return segment.suggestions.filter(
        (s) => !usedSceneIds.has(s.scene_id) && !dismissed.has(s.scene_id),
      );
    },
    [usedSceneIds, dismissedScenes],
  );

  const getChosenScene = useCallback(
    (segmentIndex: number): SearchResult | null => {
      const sceneId = chosenScenes.get(segmentIndex);
      return sceneId ? allScenes.get(sceneId) || null : null;
    },
    [chosenScenes, allScenes],
  );

  const handleSelectScene = useCallback(
    (segmentIndex: number, sceneId: string) => {
      setChosenScenes((prev) => {
        const next = new Map(prev);
        next.set(segmentIndex, sceneId);
        return next;
      });
    },
    [],
  );

  const handleDeselectScene = useCallback((segmentIndex: number) => {
    setChosenScenes((prev) => {
      const next = new Map(prev);
      next.delete(segmentIndex);
      return next;
    });
  }, []);

  const handleDismissScene = useCallback(
    (segmentIndex: number, sceneId: string) => {
      setDismissedScenes((prev) => {
        const next = new Map(prev);
        const dismissed = new Set(next.get(segmentIndex) || []);
        dismissed.add(sceneId);
        next.set(segmentIndex, dismissed);
        return next;
      });
    },
    [],
  );

  // Insert image into editor
  const insertImage = useCallback(
    (file: File, editorInstance: ReturnType<typeof useEditor>) => {
      if (!editorInstance) return;
      const reader = new FileReader();
      reader.onload = () => {
        const dataUrl = reader.result as string;
        imageFileMapRef.current.set(dataUrl, file);
        editorInstance.chain().focus().setImage({ src: dataUrl }).run();
      };
      reader.readAsDataURL(file);
    },
    [],
  );

  // Tiptap editor
  const editor = useEditor({
    immediatelyRender: false,
    extensions: [
      StarterKit.configure({
        heading: false,
        codeBlock: false,
        blockquote: false,
        horizontalRule: false,
      }),
      Image.configure({ inline: false, allowBase64: true }),
      Placeholder.configure({
        placeholder: "Search scenes or paste a transcript...",
      }),
    ],
    editorProps: {
      attributes: {
        class:
          "prose prose-sm max-w-none min-h-24 focus:outline-none [&_img]:max-h-32 [&_img]:rounded-lg [&_img]:my-2",
      },
      handleDrop: (view, event) => {
        const files = event.dataTransfer?.files;
        if (files && files.length > 0) {
          event.preventDefault();
          for (const file of Array.from(files)) {
            if (file.type.startsWith("image/")) {
              insertImage(file, editor!);
            }
          }
          return true;
        }
        return false;
      },
      handlePaste: (view, event) => {
        const items = event.clipboardData?.items;
        if (items) {
          for (const item of Array.from(items)) {
            if (item.type.startsWith("image/")) {
              event.preventDefault();
              const file = item.getAsFile();
              if (file) insertImage(file, editor!);
              return true;
            }
          }
        }
        return false;
      },
    },
    onUpdate: ({ editor: e }) => {
      const { hasText, hasImages } = countEditorContent(e);
      setEditorHasText(hasText);
      setEditorHasImages(hasImages);
    },
  });

  // Search
  const handleSearch = useCallback(async () => {
    const { queries, images } = serializeEditor(
      editor!,
      imageFileMapRef.current,
    );
    if (queries.length === 0) return;

    const result = await smartSearch.mutateAsync({
      queries,
      images,
      segment: effectiveSegment,
      unique_scenes: uniqueScenes && effectiveSegment,
      visualize,
      limit: effectiveSegment ? 5 : 20,
      threshold: 0.2,
    });

    // Build scene lookup
    const sceneLookup = new Map<string, SearchResult>();
    for (const seg of result.segments) {
      for (const scene of seg.suggestions) {
        sceneLookup.set(scene.scene_id, scene);
      }
    }
    setAllScenes(sceneLookup);
    setChosenScenes(new Map());
    setDismissedScenes(new Map());
  }, [editor, smartSearch, effectiveSegment, uniqueScenes]);

  // Keyboard shortcut
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (
        e.key === "Enter" &&
        (e.metaKey || e.ctrlKey) &&
        !smartSearch.isPending
      ) {
        e.preventDefault();
        handleSearch();
      }
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [handleSearch, smartSearch.isPending]);

  const hasContent = editorHasText || editorHasImages;

  return (
    <>
      {/* Input Section */}
      <Card>
        <CardContent className="space-y-4">
          <p className="text-xs text-muted-foreground">
            Paste or drop images to search visually
          </p>
          <div className="rounded-lg border bg-background px-4 py-3 focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2">
            <EditorContent editor={editor} />
          </div>

          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-2">
                <Switch
                  id="segment-input"
                  checked={effectiveSegment}
                  onCheckedChange={setSegmentInput}
                  disabled={editorHasImages && editorHasText}
                />
                <div>
                  <Label htmlFor="segment-input" className="text-sm">
                    Segment Input
                  </Label>
                  <p className="text-xs text-muted-foreground">
                    Split text into sentences for per-segment results
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <Switch
                  id="unique-scenes"
                  checked={uniqueScenes}
                  onCheckedChange={setUniqueScenes}
                  disabled={!effectiveSegment}
                />
                <div>
                  <Label
                    htmlFor="unique-scenes"
                    className={`text-sm ${!effectiveSegment ? "text-muted-foreground" : ""}`}
                  >
                    Unique Scenes
                  </Label>
                  <p
                    className={`text-xs ${!effectiveSegment ? "text-muted-foreground/50" : "text-muted-foreground"}`}
                  >
                    Each scene appears in at most one segment
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <Switch
                  id="visualize"
                  checked={visualize}
                  onCheckedChange={setVisualize}
                />
                <div>
                  <Label htmlFor="visualize" className="text-sm">
                    Visualize
                  </Label>
                  <p className="text-xs text-muted-foreground">
                    AI plans visual search queries for each segment
                  </p>
                </div>
              </div>
            </div>

            <Button
              onClick={handleSearch}
              disabled={smartSearch.isPending || !hasContent}
            >
              {smartSearch.isPending ? (
                <Loader2 className="mr-2 size-4 animate-spin" />
              ) : (
                <Search className="mr-2 size-4" />
              )}
              Search
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Results */}
      {smartSearch.data && (
        <>
          {!isSegmented ? (
            <FlatResults
              segments={segments}
              queryTimeMs={smartSearch.data.query_time_ms}
              onSelect={setSelectedScene}
            />
          ) : !isUniqueMode ? (
            <SegmentResults
              segments={segments}
              queryTimeMs={smartSearch.data.query_time_ms}
              onSelect={setSelectedScene}
            />
          ) : (
            <SegmentAssignment
              segments={segments}
              queryTimeMs={smartSearch.data.query_time_ms}
              getChosenScene={getChosenScene}
              getVisiblePool={getVisiblePool}
              onPreview={setSelectedScene}
              onSelectScene={handleSelectScene}
              onDeselectScene={handleDeselectScene}
              onDismissScene={handleDismissScene}
            />
          )}
        </>
      )}

      <PreviewDialog
        scene={selectedScene}
        onClose={() => setSelectedScene(null)}
      />
    </>
  );
}

// --- Result Views ---

function FlatResults({
  segments,
  queryTimeMs,
  onSelect,
}: {
  segments: SearchSegment[];
  queryTimeMs: number;
  onSelect: (scene: SearchResult) => void;
}) {
  const allResults = segments.flatMap((s) => s.suggestions);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          <span>Results</span>
          <span className="text-sm font-normal text-muted-foreground">
            {allResults.length} results in {queryTimeMs.toFixed(0)}ms
          </span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        {allResults.length === 0 ? (
          <div className="py-12 text-center">
            <p className="text-muted-foreground">No matching scenes found</p>
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
            {allResults.map((result, index) => (
              <Card
                key={result.scene_id}
                className="overflow-hidden cursor-pointer hover:ring-2 hover:ring-primary transition-all"
                onClick={() => onSelect(result)}
              >
                <div className="aspect-video bg-muted relative">
                  <NextImage
                    src={getThumbnailUrl(result.scene_id)}
                    alt={result.caption || "Scene thumbnail"}
                    fill
                    className="object-cover"
                    unoptimized
                    {...(index < 4 && { priority: true })}
                  />
                  <div className="absolute top-2 right-2 bg-primary text-primary-foreground text-xs px-2 py-1 rounded font-medium">
                    {(result.similarity_score * 100).toFixed(0)}%
                  </div>
                  <div className="absolute bottom-2 right-2 bg-black/70 text-white text-xs px-2 py-1 rounded flex items-center gap-1">
                    <Clock className="size-3" />
                    {result.duration.toFixed(1)}s
                  </div>
                </div>
                <CardContent className="p-3">
                  <SceneCardMeta
                    videoFilename={result.video_filename}
                    sceneIndex={result.scene_index}
                    startTime={result.start_time}
                    processingTags={result.processing_tags}
                    caption={result.caption}
                  />
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function SegmentResults({
  segments,
  queryTimeMs,
  onSelect,
}: {
  segments: SearchSegment[];
  queryTimeMs: number;
  onSelect: (scene: SearchResult) => void;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          Segments
          <span className="text-sm font-normal text-muted-foreground ml-2">
            ({segments.length} segments, {queryTimeMs.toFixed(0)}ms)
          </span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-[calc(100vh-400px)] pr-4">
          <div className="space-y-6">
            {segments.map((segment, index) => (
              <div key={segment.segment_index}>
                <div className="flex items-start gap-2 mb-3">
                  <span className="bg-primary text-primary-foreground text-xs font-medium px-2 py-1 rounded shrink-0">
                    {segment.segment_index + 1}
                  </span>
                  <div>
                    <p className="text-sm font-medium">{segment.text}</p>
                    {segment.visual_reasoning && (
                      <p className="text-xs text-muted-foreground mt-1">
                        {segment.visual_reasoning}
                      </p>
                    )}
                    {segment.visual_query && (
                      <p className="text-xs text-muted-foreground mt-1 italic">
                        Searching: {segment.visual_query}
                      </p>
                    )}
                  </div>
                </div>
                {segment.suggestions.length === 0 ? (
                  <p className="text-sm text-muted-foreground ml-8">
                    No matching scenes found
                  </p>
                ) : (
                  <div className="ml-8 space-y-2">
                    {segment.suggestions.map((suggestion) => (
                      <SceneCard
                        key={suggestion.scene_id}
                        scene={suggestion}
                        onClick={() => onSelect(suggestion)}
                      />
                    ))}
                  </div>
                )}
                {index < segments.length - 1 && <Separator className="mt-4" />}
              </div>
            ))}
          </div>
        </ScrollArea>
      </CardContent>
    </Card>
  );
}

function SegmentAssignment({
  segments,
  queryTimeMs,
  getChosenScene,
  getVisiblePool,
  onPreview,
  onSelectScene,
  onDeselectScene,
  onDismissScene,
}: {
  segments: SearchSegment[];
  queryTimeMs: number;
  getChosenScene: (idx: number) => SearchResult | null;
  getVisiblePool: (seg: SearchSegment) => SearchResult[];
  onPreview: (scene: SearchResult) => void;
  onSelectScene: (idx: number, sceneId: string) => void;
  onDeselectScene: (idx: number) => void;
  onDismissScene: (idx: number, sceneId: string) => void;
}) {
  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="text-base">
          Assign Scenes
          <span className="text-sm font-normal text-muted-foreground ml-2">
            ({segments.length} segments, {queryTimeMs.toFixed(0)}ms)
          </span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-[calc(100vh-400px)] pr-4">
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
                      <div>
                        <p className="text-sm font-medium leading-relaxed">
                          {segment.text}
                        </p>
                        {segment.visual_reasoning && (
                          <p className="text-xs text-muted-foreground mt-1">
                            {segment.visual_reasoning}
                          </p>
                        )}
                        {segment.visual_query && (
                          <p className="text-xs text-muted-foreground mt-1 italic">
                            Searching: {segment.visual_query}
                          </p>
                        )}
                      </div>
                    </div>

                    {chosen ? (
                      <SelectedSceneCard
                        scene={chosen}
                        onClick={() => onPreview(chosen)}
                        onDeselect={() =>
                          onDeselectScene(segment.segment_index)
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
                            onView={() => onPreview(scene)}
                            onSelect={() =>
                              onSelectScene(
                                segment.segment_index,
                                scene.scene_id,
                              )
                            }
                            onDismiss={() =>
                              onDismissScene(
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
      </CardContent>
    </Card>
  );
}
