import { Suspense } from "react";
import { cacheTag } from "next/cache";
import { getScenes } from "@/lib/api";
import { ScenesClient } from "./scenes-client";
import { Loader2 } from "lucide-react";

async function getCachedScenes(status?: string) {
  "use cache";
  cacheTag("scenes");
  try {
    return await getScenes({
      processing_status: status || undefined,
      limit: 24,
    });
  } catch {
    return { scenes: [], total: 0 };
  }
}

async function ScenesContent({
  searchParams,
}: {
  searchParams: Promise<{ status?: string }>;
}) {
  const { status } = await searchParams;
  const initialData = await getCachedScenes(status);

  return <ScenesClient initialData={initialData} />;
}

export default function ScenesPage({
  searchParams,
}: {
  searchParams: Promise<{ status?: string }>;
}) {
  return (
    <div className="space-y-6">
      <Suspense
        fallback={
          <div className="flex items-center justify-center py-12">
            <Loader2 className="h-8 w-8 animate-spin" />
          </div>
        }
      >
        <ScenesContent searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
