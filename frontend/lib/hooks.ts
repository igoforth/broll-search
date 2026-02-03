import { useCallback, useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import * as api from "./api";
import { revalidateJobs, revalidateStats } from "@/app/actions";
import { requestNotificationPermission, sendJobNotification } from "./notifications";
import { useJobSSE, useJobsSSE } from "./sse";
import type { Job, SceneList, Stats, JobList, VideoFilters, VideoList } from "./types";

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: api.getHealth,
    refetchInterval: 30000,
  });
}

export function useStats(initialData?: Stats | null) {
  const sseStatus = useJobsSSE();

  return useQuery({
    queryKey: ["stats"],
    queryFn: api.getStats,
    initialData: initialData ?? undefined,
    refetchInterval: sseStatus === "connected" ? false : 5000,
  });
}

export function useVideos(
  params: {
    limit?: number;
    offset?: number;
    status?: string;
    genre?: string;
    year?: number;
    show_name?: string;
    search?: string;
  },
  options?: { initialData?: VideoList }
) {
  return useQuery({
    queryKey: ["videos", params],
    queryFn: () => api.getVideos(params),
    initialData: options?.initialData,
    refetchInterval: 5000,
  });
}

export function useVideoFilters() {
  return useQuery({
    queryKey: ["videoFilters"],
    queryFn: api.getVideoFilters,
    staleTime: 30000,
  });
}

export function useVideo(videoId: string) {
  return useQuery({
    queryKey: ["video", videoId],
    queryFn: () => api.getVideo(videoId),
    enabled: !!videoId,
  });
}

export function useDeleteVideos() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.deleteVideos,
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["videos"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
      toast.success(`Deleted ${data.deleted} video${data.deleted !== 1 ? "s" : ""}`);
    },
    onError: (error) => {
      toast.error(`Failed to delete videos: ${error.message}`);
    },
  });
}

export function useScenes(
  params: {
    video_id?: string;
    processing_tags?: string;
    search?: string;
    min_duration?: number;
    max_duration?: number;
    limit?: number;
    offset?: number;
  },
  options?: { initialData?: SceneList }
) {
  return useQuery({
    queryKey: ["scenes", params],
    queryFn: () => api.getScenes(params),
    initialData: options?.initialData,
    refetchInterval: 5000,
  });
}

export function useScene(sceneId: string) {
  return useQuery({
    queryKey: ["scene", sceneId],
    queryFn: () => api.getScene(sceneId),
    enabled: !!sceneId,
  });
}

export function useDeleteScenes() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.deleteScenes,
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["scenes"] });
      queryClient.invalidateQueries({ queryKey: ["video"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
      toast.success(`Deleted ${data.deleted} scene${data.deleted !== 1 ? "s" : ""}`);
    },
    onError: (error) => {
      toast.error(`Failed to delete scenes: ${error.message}`);
    },
  });
}

export function useJobs(status?: string, initialData?: JobList | null) {
  const sseStatus = useJobsSSE();

  return useQuery({
    queryKey: ["jobs", status],
    queryFn: () => api.getJobs(status),
    initialData: initialData ?? undefined,
    refetchInterval: sseStatus === "connected" && !status ? false : 2000,
  });
}

export function useJob(jobId: string, initialData?: Job) {
  const sseStatus = useJobSSE(jobId || null);

  return useQuery({
    queryKey: ["job", jobId],
    queryFn: () => api.getJob(jobId),
    enabled: !!jobId,
    initialData,
    refetchInterval: (query) => {
      if (sseStatus === "connected") return false;

      const data = query.state.data;
      if (data?.status === "completed" || data?.status === "failed" || data?.status === "cancelled") {
        return false;
      }
      return 1000;
    },
  });
}

export function useCreateJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.createJob,
    onSuccess: async (data) => {
      requestNotificationPermission();
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      toast.success(`Started ${data.type} job`);
      await revalidateJobs();
      await revalidateStats();
    },
    onError: (error) => {
      toast.error(`Failed to create job: ${error.message}`);
    },
  });
}

export function useCancelJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.cancelJob,
    onSuccess: async (_, jobId) => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      toast.success("Job cancelled");
      await revalidateJobs([jobId]);
      await revalidateStats();
    },
    onError: (error) => {
      toast.error(`Failed to cancel job: ${error.message}`);
    },
  });
}

// Convenience hooks for specific job types
export function useStartIngest() {
  const createJob = useCreateJob();
  return {
    ...createJob,
    mutate: (params: { video_id?: string; force_reprocess?: boolean } = {}) =>
      createJob.mutate({ type: "ingest", ...params }),
    mutateAsync: (params: { video_id?: string; force_reprocess?: boolean } = {}) =>
      createJob.mutateAsync({ type: "ingest", ...params }),
  };
}

export function useStartTranscribe() {
  const createJob = useCreateJob();
  return {
    ...createJob,
    mutate: (params: { batch_size?: number; video_id?: string } = {}) =>
      createJob.mutate({ type: "transcribe", ...params }),
    mutateAsync: (params: { batch_size?: number; video_id?: string } = {}) =>
      createJob.mutateAsync({ type: "transcribe", ...params }),
  };
}

export function useStartCaption() {
  const createJob = useCreateJob();
  return {
    ...createJob,
    mutate: (params: { batch_size?: number; video_id?: string } = {}) =>
      createJob.mutate({ type: "caption", ...params }),
    mutateAsync: (params: { batch_size?: number; video_id?: string } = {}) =>
      createJob.mutateAsync({ type: "caption", ...params }),
  };
}

export function useStartEmbed() {
  const createJob = useCreateJob();
  return {
    ...createJob,
    mutate: (params: { batch_size?: number; video_id?: string } = {}) =>
      createJob.mutate({ type: "embed", ...params }),
    mutateAsync: (params: { batch_size?: number; video_id?: string } = {}) =>
      createJob.mutateAsync({ type: "embed", ...params }),
  };
}

export function useSmartSearch() {
  return useMutation({
    mutationFn: api.smartSearch,
  });
}


export function useJobCompletionNotifier(jobs: Job[] | undefined) {
  const prevStatuses = useRef<Map<string, string>>(new Map());

  useEffect(() => {
    if (!jobs) return;
    const prev = prevStatuses.current;
    for (const job of jobs) {
      const oldStatus = prev.get(job.job_id);
      if (
        oldStatus &&
        oldStatus !== job.status &&
        (job.status === "completed" || job.status === "failed")
      ) {
        sendJobNotification(job.type, job.status, job.error ?? undefined);
      }
      prev.set(job.job_id, job.status);
    }
  }, [jobs]);
}

export function useSelection<T extends { id: string }>(items: T[] | undefined) {
  const [selected, setSelected] = useState<Set<string>>(new Set());

  const toggle = useCallback((id: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  }, []);

  const selectAll = useCallback(() => {
    if (items) {
      setSelected(new Set(items.map((item) => item.id)));
    }
  }, [items]);

  const clearSelection = useCallback(() => {
    setSelected(new Set());
  }, []);

  const isSelected = useCallback((id: string) => selected.has(id), [selected]);

  const isAllSelected = items ? items.length > 0 && selected.size === items.length : false;
  const isSomeSelected = selected.size > 0;
  const selectedIds = Array.from(selected);
  const selectedCount = selected.size;

  return {
    selected,
    selectedIds,
    selectedCount,
    isSelected,
    isAllSelected,
    isSomeSelected,
    toggle,
    selectAll,
    clearSelection,
  };
}
