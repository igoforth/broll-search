import { Suspense } from "react";
import Link from "next/link";
import { cacheTag } from "next/cache";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { getStats, getJobs } from "@/lib/api";
import { JobActions, StatsCards, JobsFeed } from "./dashboard-client";
import { PipelineStepper } from "@/components/pipeline-stepper";

function StatsCardsSkeleton() {
  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
      {[...Array(4)].map((_, i) => (
        <Card key={i}>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <Skeleton className="h-4 w-24" />
            <Skeleton className="h-4 w-4" />
          </CardHeader>
          <CardContent>
            <Skeleton className="h-8 w-16" />
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function JobsFeedSkeleton() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Recent Jobs</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {[...Array(3)].map((_, i) => (
          <div key={i} className="flex items-center justify-between rounded-md border p-3">
            <div className="flex items-center gap-3">
              <Skeleton className="h-5 w-16" />
              <Skeleton className="h-4 w-20" />
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

function JobActionsSkeleton() {
  return (
    <div className="flex gap-2">
      <Skeleton className="h-8 w-32" />
      <Skeleton className="h-8 w-32" />
      <Skeleton className="h-8 w-36" />
    </div>
  );
}

function PipelineStepperSkeleton() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Processing Pipeline</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="flex items-center justify-between">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="flex flex-1 items-center">
              <div className="flex flex-col items-center">
                <Skeleton className="h-10 w-10 rounded-full" />
                <Skeleton className="h-4 w-16 mt-2" />
              </div>
              {i < 3 && <div className="h-0.5 flex-1 mx-2 bg-muted" />}
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

async function getCachedStats() {
  "use cache";
  cacheTag("dashboard");
  try {
    return await getStats();
  } catch {
    return null;
  }
}

async function getCachedJobs() {
  "use cache";
  cacheTag("dashboard");
  try {
    return await getJobs();
  } catch {
    return null;
  }
}

export default async function Dashboard() {
  const [stats, jobs] = await Promise.all([getCachedStats(), getCachedJobs()]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <Suspense fallback={<JobActionsSkeleton />}>
          <JobActions />
        </Suspense>
      </div>

      <Suspense fallback={<StatsCardsSkeleton />}>
        <StatsCards initialData={stats} />
      </Suspense>

      <Suspense fallback={<PipelineStepperSkeleton />}>
        <Card>
          <CardHeader>
            <CardTitle>Processing Pipeline</CardTitle>
          </CardHeader>
          <CardContent>
            <PipelineStepper stats={stats} />
          </CardContent>
        </Card>
      </Suspense>

      <div className="grid gap-4 md:grid-cols-2">
        <Suspense fallback={<JobsFeedSkeleton />}>
          <JobsFeed initialData={jobs} />
        </Suspense>

        <Card>
          <CardHeader>
            <CardTitle>Quick Actions</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            <Button asChild className="w-full justify-start" variant="outline">
              <Link href="/upload">Upload Videos</Link>
            </Button>
            <Button asChild className="w-full justify-start" variant="outline">
              <Link href="/search">Search Scenes</Link>
            </Button>
            <Button asChild className="w-full justify-start" variant="outline">
              <Link href="/broll-tool">B-Roll Tool</Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
