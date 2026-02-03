import Link from "next/link";
import { notFound } from "next/navigation";
import { Button } from "@/components/ui/button";
import { getVideos } from "@/lib/api";
import { getCachedVideo } from "@/lib/cache";
import { ArrowLeft } from "lucide-react";
import { VideoDetail } from "./video-detail";

export async function generateStaticParams() {
  try {
    const { videos } = await getVideos({ limit: 1000 });
    if (videos.length === 0) {
      return [{ id: "_" }];
    }
    return videos.map((video) => ({ id: video.id }));
  } catch {
    return [{ id: "_" }];
  }
}

export default async function VideoDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;

  const video = await getCachedVideo(id);
  if (!video) notFound();

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Button variant="ghost" asChild>
          <Link href="/videos">
            <ArrowLeft className="mr-2 size-4" />
            Back to Videos
          </Link>
        </Button>
        <h1 className="text-lg font-semibold">{video.filename}</h1>
      </div>

      <VideoDetail video={video} />
    </div>
  );
}
