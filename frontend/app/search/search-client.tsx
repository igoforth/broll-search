"use client";

import { useState, useCallback, useEffect, useRef } from "react";
import NextImage from "next/image";
import { useDropzone } from "react-dropzone";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useSearch } from "@/lib/hooks";
import { getThumbnailUrl, getDownloadUrl } from "@/lib/api";
import { Search, Upload, Loader2, Download, Clock, Image as ImageIcon } from "lucide-react";
import type { SearchResult } from "@/lib/types";

function formatTime(seconds: number) {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

export function SearchClient({
  initialQuery,
  initialMode = "text",
}: {
  initialQuery?: string;
  initialMode?: "text" | "image";
}) {
  const [textQuery, setTextQuery] = useState(initialQuery ?? "");
  const [imagePreview, setImagePreview] = useState<string | null>(null);
  const [imageBase64, setImageBase64] = useState<string | null>(null);
  const [selectedResult, setSelectedResult] = useState<SearchResult | null>(null);
  const search = useSearch();
  const didAutoSearch = useRef(false);

  useEffect(() => {
    if (initialQuery && !didAutoSearch.current) {
      didAutoSearch.current = true;
      search.mutate({ query_type: "text", query: initialQuery, limit: 20 });
    }
  }, [initialQuery]); // eslint-disable-line react-hooks/exhaustive-deps

  const onDrop = useCallback((acceptedFiles: File[]) => {
    const file = acceptedFiles[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = () => {
        const result = reader.result as string;
        setImagePreview(result);
        setImageBase64(result.split(",")[1]);
      };
      reader.readAsDataURL(file);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "image/*": [".jpg", ".jpeg", ".png", ".webp"],
    },
    maxFiles: 1,
  });

  const handleTextSearch = async () => {
    if (!textQuery.trim()) return;
    await search.mutateAsync({
      query_type: "text",
      query: textQuery,
      limit: 20,
    });
  };

  const handleImageSearch = async () => {
    if (!imageBase64) return;
    await search.mutateAsync({
      query_type: "image",
      image_base64: imageBase64,
      limit: 20,
    });
  };

  const results = search.data?.results || [];

  return (
    <>
      <Tabs defaultValue={initialMode}>
        <TabsList>
          <TabsTrigger value="text">
            <Search className="mr-2 h-4 w-4" />
            Text Search
          </TabsTrigger>
          <TabsTrigger value="image">
            <ImageIcon className="mr-2 h-4 w-4" />
            Image Search
          </TabsTrigger>
        </TabsList>

        <TabsContent value="text" className="mt-4">
          <Card>
            <CardContent className="pt-6">
              <div className="flex gap-2">
                <Input
                  placeholder="Search for scenes... (e.g., 'person walking in office')"
                  value={textQuery}
                  onChange={(e) => setTextQuery(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleTextSearch()}
                  className="flex-1"
                />
                <Button
                  onClick={handleTextSearch}
                  disabled={search.isPending || !textQuery.trim()}
                >
                  {search.isPending ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Search className="h-4 w-4" />
                  )}
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="image" className="mt-4">
          <Card>
            <CardContent className="pt-6 space-y-4">
              <div
                {...getRootProps()}
                className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
                  isDragActive
                    ? "border-primary bg-primary/5"
                    : "border-muted-foreground/25 hover:border-primary/50"
                }`}
              >
                <input {...getInputProps()} />
                {imagePreview ? (
                  <div className="relative h-48 w-full">
                    <NextImage
                      src={imagePreview}
                      alt="Query image"
                      fill
                      className="object-contain rounded-lg"
                      unoptimized
                    />
                  </div>
                ) : (
                  <>
                    <Upload className="h-8 w-8 mx-auto mb-2 text-muted-foreground" />
                    <p>Drop an image here or click to select</p>
                    <p className="text-sm text-muted-foreground">
                      Find visually similar scenes
                    </p>
                  </>
                )}
              </div>
              {imagePreview && (
                <div className="flex gap-2">
                  <Button
                    onClick={handleImageSearch}
                    disabled={search.isPending}
                    className="flex-1"
                  >
                    {search.isPending ? (
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    ) : (
                      <Search className="mr-2 h-4 w-4" />
                    )}
                    Search Similar
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => {
                      setImagePreview(null);
                      setImageBase64(null);
                    }}
                  >
                    Clear
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {search.data && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center justify-between">
              <span>Results</span>
              <span className="text-sm font-normal text-muted-foreground">
                {results.length} results in {search.data.query_time_ms.toFixed(0)}ms
              </span>
            </CardTitle>
          </CardHeader>
          <CardContent>
            {results.length === 0 ? (
              <div className="py-12 text-center">
                <p className="text-muted-foreground">No matching scenes found</p>
              </div>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
                {results.map((result) => (
                <Card
                  key={result.scene_id}
                  className="overflow-hidden cursor-pointer hover:ring-2 hover:ring-primary transition-all"
                  onClick={() => setSelectedResult(result)}
                >
                  <div className="aspect-video bg-muted relative">
                    <NextImage
                      src={getThumbnailUrl(result.scene_id)}
                      alt={result.caption || "Scene thumbnail"}
                      fill
                      className="object-cover"
                      unoptimized
                    />
                    <div className="absolute top-2 right-2 bg-primary text-primary-foreground text-xs px-2 py-1 rounded font-medium">
                      {(result.similarity_score * 100).toFixed(0)}%
                    </div>
                    <div className="absolute bottom-2 right-2 bg-black/70 text-white text-xs px-2 py-1 rounded flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      {result.duration.toFixed(1)}s
                    </div>
                  </div>
                  <CardContent className="p-3">
                    <p className="text-sm font-medium truncate">
                      {result.video_filename}
                    </p>
                    {result.caption && (
                      <p className="text-xs text-muted-foreground mt-1 line-clamp-2">
                        {result.caption}
                      </p>
                    )}
                  </CardContent>
                </Card>
              ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <Dialog
        open={!!selectedResult}
        onOpenChange={() => setSelectedResult(null)}
      >
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Scene Preview</DialogTitle>
          </DialogHeader>
          {selectedResult && (
            <div className="space-y-4">
              <div className="aspect-video bg-muted rounded-lg overflow-hidden">
                <video
                  src={getDownloadUrl(selectedResult.scene_id)}
                  controls
                  className="w-full h-full"
                  poster={getThumbnailUrl(selectedResult.scene_id)}
                />
              </div>
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <p className="text-muted-foreground">Video</p>
                  <p className="font-medium">{selectedResult.video_filename}</p>
                </div>
                <div>
                  <p className="text-muted-foreground">Similarity</p>
                  <p className="font-medium">
                    {(selectedResult.similarity_score * 100).toFixed(1)}%
                  </p>
                </div>
                <div>
                  <p className="text-muted-foreground">Time Range</p>
                  <p className="font-medium">
                    {formatTime(selectedResult.start_time)} -{" "}
                    {formatTime(selectedResult.end_time)}
                  </p>
                </div>
                <div>
                  <p className="text-muted-foreground">Duration</p>
                  <p className="font-medium">
                    {selectedResult.duration.toFixed(2)}s
                  </p>
                </div>
              </div>
              {selectedResult.caption && (
                <div>
                  <p className="text-sm text-muted-foreground">Caption</p>
                  <p className="text-sm">{selectedResult.caption}</p>
                </div>
              )}
              <Button asChild className="w-full">
                <a href={getDownloadUrl(selectedResult.scene_id)} download>
                  <Download className="mr-2 h-4 w-4" />
                  Download Scene
                </a>
              </Button>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}
