import { notFound } from "next/navigation";
import { getVideos } from "@/lib/api";
import { getCachedVideo } from "@/lib/cache";
import { RouteModal } from "@/app/@modal/route-modal";
import { VideoDetail } from "@/app/videos/[id]/video-detail";

export async function generateStaticParams() {
  try {
    const { videos } = await getVideos({ limit: 1000 });
    if (videos.length === 0) return [{ id: "_" }];
    return videos.map((video) => ({ id: video.id }));
  } catch {
    return [{ id: "_" }];
  }
}

export default async function VideoModal({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const video = await getCachedVideo(id);
  if (!video) notFound();

  return (
    <RouteModal
      title={video.filename}
      className="max-w-4xl max-h-[85vh] overflow-y-auto"
    >
      <VideoDetail video={video} />
    </RouteModal>
  );
}
