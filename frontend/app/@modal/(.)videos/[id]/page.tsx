import { notFound } from "next/navigation";
import { getCachedVideo } from "@/lib/cache";
import { RouteModal } from "@/app/@modal/route-modal";
import { VideoDetail } from "@/app/videos/[id]/video-detail";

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
