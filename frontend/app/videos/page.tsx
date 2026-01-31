import { Suspense } from "react";
import { getCachedVideos } from "@/lib/cache";
import { VideosClient } from "./videos-client";
import { Loader2 } from "lucide-react";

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
