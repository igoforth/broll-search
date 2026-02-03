import { Suspense } from "react";
import { getJobs } from "@/lib/api";
import { getCachedJob } from "@/lib/cache";
import { RouteModal } from "@/app/@modal/route-modal";
import { JobDetail } from "@/app/jobs/[id]/job-detail-client";
import { JobDetailSkeleton } from "@/app/jobs/[id]/skeleton";

export async function generateStaticParams() {
  try {
    const { jobs } = await getJobs();
    if (jobs.length === 0) return [{ id: "_" }];
    return jobs.map((job) => ({ id: job.job_id }));
  } catch {
    return [{ id: "_" }];
  }
}

export default function JobModal({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const initialData = params.then(async ({ id }) => {
    const job = await getCachedJob(id);
    return job ?? id;
  });

  return (
    <RouteModal title="Job Details">
      <Suspense fallback={<JobDetailSkeleton />}>
        <JobDetail initialData={initialData} />
      </Suspense>
    </RouteModal>
  );
}
