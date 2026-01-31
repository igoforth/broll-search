import { notFound } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { getCachedJob } from "@/lib/cache";
import { JobDetail } from "./job-detail-client";

export default async function JobPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const job = await getCachedJob(id);
  if (!job) notFound();

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Job Details</h1>
      <Card className="max-w-lg">
        <CardHeader>
          <CardTitle className="capitalize">{job.type} Job</CardTitle>
        </CardHeader>
        <CardContent>
          <JobDetail initialData={job} />
        </CardContent>
      </Card>
    </div>
  );
}
