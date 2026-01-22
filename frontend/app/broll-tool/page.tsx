"use client";

import { useState } from "react";
import Image from "next/image";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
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
import { FileText, Loader2, Download, Clock, ChevronRight } from "lucide-react";
import type { SearchResult } from "@/lib/types";

export default function BrollToolPage() {
  const [transcript, setTranscript] = useState("");
  const [selectedScene, setSelectedScene] = useState<SearchResult | null>(null);
  const suggestBroll = useSuggestBroll();

  const handleSubmit = async () => {
    if (!transcript.trim()) return;
    await suggestBroll.mutateAsync({
      transcript,
      suggestions_per_segment: 5,
      threshold: 0.3,
    });
  };

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, "0")}`;
  };

  const segments = suggestBroll.data?.segments || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">B-Roll Tool</h1>
        <p className="text-muted-foreground">
          Paste your transcript to find matching B-roll footage for each segment
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FileText className="h-5 w-5" />
              Transcript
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
                  ({segments.length} segments, {suggestBroll.data.processing_time_ms.toFixed(0)}ms)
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
                <p>Enter a transcript and click &quot;Find B-Roll&quot; to get suggestions</p>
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
                            <div
                              key={suggestion.scene_id}
                              className="flex items-center gap-3 p-2 rounded-lg border hover:bg-muted/50 cursor-pointer transition-colors"
                              onClick={() => setSelectedScene(suggestion)}
                            >
                              <div className="w-20 h-12 bg-muted rounded overflow-hidden shrink-0 relative">
                                <Image
                                  src={getThumbnailUrl(suggestion.scene_id)}
                                  alt=""
                                  fill
                                  className="object-cover"
                                  unoptimized
                                />
                              </div>
                              <div className="flex-1 min-w-0">
                                <p className="text-sm truncate">
                                  {suggestion.video_filename}
                                </p>
                                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                                  <span className="text-primary font-medium">
                                    {(suggestion.similarity_score * 100).toFixed(0)}%
                                  </span>
                                  <span>-</span>
                                  <Clock className="h-3 w-3" />
                                  <span>{suggestion.duration.toFixed(1)}s</span>
                                </div>
                              </div>
                              <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
                            </div>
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

      <Dialog open={!!selectedScene} onOpenChange={() => setSelectedScene(null)}>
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
                  <p className="font-medium">{selectedScene.duration.toFixed(2)}s</p>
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
    </div>
  );
}
