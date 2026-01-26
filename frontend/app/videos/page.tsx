import { Suspense } from "react";
import { cacheTag } from "next/cache";
import { getVideos } from "@/lib/api";
import { VideosClient } from "./videos-client";
import { Loader2 } from "lucide-react";
import type { VideoList } from "@/lib/types";

async function getCachedVideos(): Promise<VideoList> {
  "use cache";
  cacheTag("videos-list");
  try {
    return await getVideos(24, 0);
  } catch {
    return { videos: [], total: 0 };
  }
}

async function VideosContent() {
  const videos = await getCachedVideos();
  return <VideosClient initialData={videos} />;
}

export default function VideosPage() {
  return (
    <div className="space-y-6">
      <Suspense
        fallback={
          <div className="flex items-center justify-center py-12">
            <Loader2 className="h-8 w-8 animate-spin" />
          </div>
        }
      >
        <VideosContent />
      </Suspense>
    </div>
  );
}
