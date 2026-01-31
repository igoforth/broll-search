import { notFound } from "next/navigation";
import { getCachedJob } from "@/lib/cache";
import { RouteModal } from "@/app/@modal/route-modal";
import { JobDetail } from "@/app/jobs/[id]/job-detail-client";

export default async function JobModal({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const job = await getCachedJob(id);
  if (!job) notFound();

  return (
    <RouteModal title="Job Details">
      <JobDetail initialData={job} />
    </RouteModal>
  );
}
