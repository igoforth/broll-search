import Link from "next/link";
import { notFound } from "next/navigation";
import { Button } from "@/components/ui/button";
import { getScenes } from "@/lib/api";
import { getCachedScene } from "@/lib/cache";
import { ArrowLeft } from "lucide-react";
import { SceneDetail } from "./scene-detail";

export async function generateStaticParams() {
  try {
    const data = await getScenes({ limit: 1000 });
    if (data.scenes.length === 0) {
      return [{ id: "_" }];
    }
    return data.scenes.map((scene) => ({ id: scene.id }));
  } catch {
    return [{ id: "_" }];
  }
}

export default async function SceneDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;

  const scene = await getCachedScene(id);
  if (!scene) notFound();

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Button variant="ghost" asChild>
          <Link href="/scenes">
            <ArrowLeft className="mr-2 h-4 w-4" />
            Back to Scenes
          </Link>
        </Button>
        <h1 className="text-lg font-semibold">
          {scene.video_filename} — Scene {scene.scene_index + 1}
        </h1>
      </div>

      <SceneDetail initialData={scene} />
    </div>
  );
}
