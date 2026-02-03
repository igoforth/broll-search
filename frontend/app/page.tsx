import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { getCachedJobs, getCachedStats } from "@/lib/cache";
import { statusVariant } from "@/lib/utils";
import { Search, Upload } from "lucide-react";
import Link from "next/link";
import { Suspense } from "react";
import {
  CancelJobButton,
  JobNotifier,
  PipelineActions,
  StatsCards,
} from "./dashboard-client";

function StatsCardsSkeleton() {
  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
      {[...Array(4)].map((_, i) => (
        <Card key={i}>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <Skeleton className="h-4 w-24" />
            <Skeleton className="size-4" />
          </CardHeader>
          <CardContent>
            <Skeleton className="h-8 w-16" />
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function PipelineActionsSkeleton() {
  return (
    <div className="space-y-3">
      <div>
        <Skeleton className="h-3 w-40 mb-1.5" />
        <Skeleton className="h-9 w-full" />
      </div>
      <div>
        <Skeleton className="h-3 w-56 mb-1.5" />
        <div className="grid grid-cols-3 gap-2">
          {[...Array(3)].map((_, i) => (
            <Skeleton key={i} className="h-9 w-full" />
          ))}
        </div>
      </div>
    </div>
  );
}

export default async function Dashboard() {
  const [stats, jobs] = await Promise.all([getCachedStats(), getCachedJobs()]);
  const recentJobs = jobs?.jobs.slice(0, 5) || [];

  return (
    <div className="space-y-6">
      <JobNotifier />
      <div className="flex items-center justify-between gap-4">
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <Button asChild variant="outline" size="sm">
          <Link href="/search">
            <Search className="mr-2 size-4" />
            Smart Search
          </Link>
        </Button>
      </div>

      <Suspense fallback={<StatsCardsSkeleton />}>
        <StatsCards initialData={stats} />
      </Suspense>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between min-h-8">
            <CardTitle>Recent Jobs</CardTitle>
            <Button asChild variant="ghost" size="sm">
              <Link href="/jobs">View all</Link>
            </Button>
          </CardHeader>
          <CardContent>
            {recentJobs.length === 0 ? (
              <p className="text-sm text-muted-foreground">No jobs yet</p>
            ) : (
              <div className="space-y-3">
                {recentJobs.map((job) => {
                  const canCancel =
                    job.status === "running" || job.status === "queued";
                  return (
                    <Link
                      key={job.job_id}
                      href={`/jobs/${job.job_id}`}
                      className="flex items-center justify-between rounded-md border p-3 hover:bg-muted/50 transition-colors"
                    >
                      <div className="flex items-center gap-3">
                        <Badge variant={statusVariant(job.status)}>
                          {job.status}
                        </Badge>
                        <span className="text-sm font-medium">{job.type}</span>
                      </div>
                      <div className="flex items-center gap-3">
                        {job.status === "running" && (
                          <span className="text-xs text-muted-foreground tabular-nums">
                            {Math.round(job.progress * 100)}%
                          </span>
                        )}
                        {canCancel && <CancelJobButton jobId={job.job_id} />}
                      </div>
                    </Link>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between min-h-8">
            <CardTitle>Quick Actions</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <Suspense fallback={<PipelineActionsSkeleton />}>
                <PipelineActions />
              </Suspense>
            </div>
            <div>
              <p className="text-xs font-medium text-muted-foreground mb-2">
                Navigate
              </p>
              <div className="grid grid-cols-1 gap-2">
                <Button asChild variant="ghost" className="justify-start">
                  <Link href="/videos/upload">
                    <Upload className="mr-2 size-4" />
                    Upload Videos
                  </Link>
                </Button>
                <Button asChild variant="ghost" className="justify-start">
                  <Link href="/search">
                    <Search className="mr-2 size-4" />
                    Smart Search
                  </Link>
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
