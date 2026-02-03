import { Suspense } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { getJobs } from "@/lib/api";
import { getCachedJob } from "@/lib/cache";
import { JobDetail } from "./job-detail-client";
import { JobDetailSkeleton } from "./skeleton";

export async function generateStaticParams() {
  try {
    const { jobs } = await getJobs();
    if (jobs.length === 0) return [{ id: "_" }];
    return jobs.map((job) => ({ id: job.job_id }));
  } catch {
    return [{ id: "_" }];
  }
}

export default function JobPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const initialData = params.then(async ({ id }) => {
    const job = await getCachedJob(id);
    return job ?? id;
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Job Details</h1>
      <Card className="max-w-lg">
        <CardHeader>
          <CardTitle>Job</CardTitle>
        </CardHeader>
        <CardContent>
          <Suspense fallback={<JobDetailSkeleton />}>
            <JobDetail initialData={initialData} />
          </Suspense>
        </CardContent>
      </Card>
    </div>
  );
}
