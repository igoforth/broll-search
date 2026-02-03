import { notFound } from "next/navigation";
import { getScenes } from "@/lib/api";
import { getCachedScene } from "@/lib/cache";
import { RouteModal } from "@/app/@modal/route-modal";
import { SceneDetail } from "@/app/scenes/[id]/scene-detail";

export async function generateStaticParams() {
  try {
    const data = await getScenes({ limit: 1000 });
    if (data.scenes.length === 0) return [{ id: "_" }];
    return data.scenes.map((scene) => ({ id: scene.id }));
  } catch {
    return [{ id: "_" }];
  }
}

export default async function SceneModal({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const scene = await getCachedScene(id);
  if (!scene) notFound();

  return (
    <RouteModal
      title={`${scene.video_filename} — Scene ${scene.scene_index + 1}`}
      className="max-w-2xl max-h-[85vh] overflow-y-auto"
    >
      <SceneDetail initialData={scene} />
    </RouteModal>
  );
}
