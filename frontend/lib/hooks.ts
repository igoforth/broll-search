"use client";

import { useCallback, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import * as api from "./api";

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: api.getHealth,
    refetchInterval: 30000,
  });
}

export function useStats() {
  return useQuery({
    queryKey: ["stats"],
    queryFn: api.getStats,
    refetchInterval: 5000,
  });
}

export function useVideos(limit = 50, offset = 0) {
  return useQuery({
    queryKey: ["videos", limit, offset],
    queryFn: () => api.getVideos(limit, offset),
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
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["videos"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
    },
  });
}

export function useUploadVideo() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.uploadVideo,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["videos"] });
    },
  });
}

export function useScenes(params: {
  video_id?: string;
  processing_status?: string;
  limit?: number;
  offset?: number;
}) {
  return useQuery({
    queryKey: ["scenes", params],
    queryFn: () => api.getScenes(params),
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
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["scenes"] });
      queryClient.invalidateQueries({ queryKey: ["video"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
    },
  });
}

export function useJobs(status?: string) {
  return useQuery({
    queryKey: ["jobs", status],
    queryFn: () => api.getJobs(status),
    refetchInterval: 2000,
  });
}

export function useJob(jobId: string) {
  return useQuery({
    queryKey: ["job", jobId],
    queryFn: () => api.getJob(jobId),
    enabled: !!jobId,
    refetchInterval: (query) => {
      const data = query.state.data;
      if (data?.status === "completed" || data?.status === "failed") {
        return false;
      }
      return 1000;
    },
  });
}

export function useStartIngest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.startIngest,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
  });
}

export function useStartCaption() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.startCaption,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
  });
}

export function useStartEmbed() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.startEmbed,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
  });
}

export function useSearch() {
  return useMutation({
    mutationFn: api.searchScenes,
  });
}

export function useSuggestBroll() {
  return useMutation({
    mutationFn: api.suggestBroll,
  });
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
