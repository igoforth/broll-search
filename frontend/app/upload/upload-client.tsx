"use client";

import { useState, useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { useStartIngest } from "@/lib/hooks";
import { uploadVideo } from "@/lib/api";
import { revalidateVideos, revalidateStats } from "@/app/actions";
import { Upload, File, CheckCircle, XCircle, Loader2 } from "lucide-react";

interface UploadItem {
  file: File;
  status: "pending" | "uploading" | "success" | "error";
  progress: number;
  error?: string;
}

export function UploadClient() {
  const [uploads, setUploads] = useState<UploadItem[]>([]);
  const startIngest = useStartIngest();
  const [isUploading, setIsUploading] = useState(false);

  const onDrop = useCallback((acceptedFiles: File[]) => {
    const newUploads = acceptedFiles.map((file) => ({
      file,
      status: "pending" as const,
      progress: 0,
    }));
    setUploads((prev) => [...prev, ...newUploads]);
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "video/*": [".mp4", ".m4v", ".mov", ".avi", ".mkv", ".webm"],
    },
  });

  const uploadAll = async () => {
    setIsUploading(true);

    for (let i = 0; i < uploads.length; i++) {
      const upload = uploads[i];
      if (upload.status !== "pending") continue;

      setUploads((prev) =>
        prev.map((u, idx) =>
          idx === i ? { ...u, status: "uploading", progress: 0 } : u,
        ),
      );

      try {
        await uploadVideo(upload.file, (progress) => {
          setUploads((prev) =>
            prev.map((u, idx) => (idx === i ? { ...u, progress } : u)),
          );
        });
        await revalidateVideos();
        await revalidateStats();
        setUploads((prev) =>
          prev.map((u, idx) =>
            idx === i ? { ...u, status: "success", progress: 100 } : u,
          ),
        );
      } catch (error) {
        setUploads((prev) =>
          prev.map((u, idx) =>
            idx === i
              ? {
                  ...u,
                  status: "error",
                  error:
                    error instanceof Error ? error.message : "Upload failed",
                }
              : u,
          ),
        );
      }
    }

    setIsUploading(false);
  };

  const successCount = uploads.filter((u) => u.status === "success").length;
  const pendingCount = uploads.filter((u) => u.status === "pending").length;

  const handleIngest = async () => {
    await startIngest.mutateAsync({});
  };

  const clearCompleted = () => {
    setUploads((prev) => prev.filter((u) => u.status !== "success"));
  };

  return (
    <>
      <Card>
        <CardContent className="pt-6">
          <div
            {...getRootProps()}
            className={`border-2 border-dashed rounded-lg p-12 text-center cursor-pointer transition-colors ${
              isDragActive
                ? "border-primary bg-primary/5"
                : "border-muted-foreground/25 hover:border-primary/50"
            }`}
          >
            <input {...getInputProps()} />
            <Upload className="h-12 w-12 mx-auto mb-4 text-muted-foreground" />
            {isDragActive ? (
              <p className="text-lg">Drop videos here...</p>
            ) : (
              <>
                <p className="text-lg mb-2">
                  Drag and drop videos here, or click to select
                </p>
                <p className="text-sm text-muted-foreground">
                  Supports MP4, MOV, AVI, MKV, WebM
                </p>
              </>
            )}
          </div>
        </CardContent>
      </Card>

      {uploads.length > 0 && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Upload Queue ({uploads.length})</CardTitle>
            <div className="flex gap-2">
              {successCount > 0 && (
                <Button variant="outline" size="sm" onClick={clearCompleted}>
                  Clear Completed
                </Button>
              )}
              {pendingCount > 0 && (
                <Button size="sm" onClick={uploadAll} disabled={isUploading}>
                  {isUploading ? (
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  ) : (
                    <Upload className="mr-2 h-4 w-4" />
                  )}
                  Upload All
                </Button>
              )}
            </div>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {uploads.map((upload, index) => (
                <div
                  key={index}
                  className="flex items-center gap-3 rounded-md border p-3"
                >
                  <File className="h-5 w-5 text-muted-foreground shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="font-medium truncate">{upload.file.name}</p>
                    <p className="text-sm text-muted-foreground">
                      {(upload.file.size / 1024 / 1024).toFixed(1)} MB
                    </p>
                    {upload.status === "uploading" && (
                      <Progress value={upload.progress} className="mt-2 h-2" />
                    )}
                    {upload.error && (
                      <p className="text-sm text-destructive mt-1">
                        {upload.error}
                      </p>
                    )}
                  </div>
                  <div className="shrink-0">
                    {upload.status === "pending" && (
                      <span className="text-sm text-muted-foreground">
                        Pending
                      </span>
                    )}
                    {upload.status === "uploading" && (
                      <span className="text-sm text-muted-foreground">
                        {upload.progress}%
                      </span>
                    )}
                    {upload.status === "success" && (
                      <CheckCircle className="h-5 w-5 text-green-500" />
                    )}
                    {upload.status === "error" && (
                      <XCircle className="h-5 w-5 text-destructive" />
                    )}
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {successCount > 0 && (
        <Card>
          <CardContent>
            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium">
                  {successCount} video{successCount > 1 ? "s" : ""} uploaded
                </p>
                <p className="text-sm text-muted-foreground">
                  Start ingestion to detect scenes and extract keyframes
                </p>
              </div>
              <Button onClick={handleIngest} disabled={startIngest.isPending}>
                {startIngest.isPending ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : null}
                Start Ingestion
              </Button>
            </div>
          </CardContent>
        </Card>
      )}
    </>
  );
}
