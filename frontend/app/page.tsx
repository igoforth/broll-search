import { Suspense } from "react";
import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Upload, Search, Scissors, Image as ImageIcon } from "lucide-react";
import { Input } from "@/components/ui/input";
import { getCachedStats, getCachedJobs } from "@/lib/cache";
import {
  PipelineActions,
  StatsCards,
  CancelJobButton,
} from "./dashboard-client";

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

function PipelineActionsSkeleton() {
  return (
    <div className="grid grid-cols-2 gap-2">
      {[...Array(4)].map((_, i) => (
        <Skeleton key={i} className="h-9 w-full" />
      ))}
    </div>
  );
}

const statusVariant = (status: string) =>
  status === "completed"
    ? "default"
    : status === "failed"
      ? "destructive"
      : status === "running"
        ? "secondary"
        : "outline";

export default async function Dashboard() {
  const [stats, jobs] = await Promise.all([getCachedStats(), getCachedJobs()]);
  const recentJobs = jobs?.jobs.slice(0, 5) || [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <form action="/search" className="flex items-center gap-2">
          <div className="relative">
            <Search className="absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              name="q"
              placeholder="Search scenes..."
              className="w-48 pl-8 md:w-64"
            />
          </div>
          <Button asChild variant="outline" size="icon" className="shrink-0">
            <Link href="/search?mode=image">
              <ImageIcon className="h-4 w-4" />
            </Link>
          </Button>
        </form>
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
              <p className="text-xs font-medium text-muted-foreground mb-2">
                Pipeline
              </p>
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
                    <Upload className="mr-2 h-4 w-4" />
                    Upload Videos
                  </Link>
                </Button>
                <Button asChild variant="ghost" className="justify-start">
                  <Link href="/search">
                    <Search className="mr-2 h-4 w-4" />
                    Search Scenes
                  </Link>
                </Button>
                <Button asChild variant="ghost" className="justify-start">
                  <Link href="/broll-tool">
                    <Scissors className="mr-2 h-4 w-4" />
                    B-Roll Tool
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
