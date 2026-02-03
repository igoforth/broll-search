import { cacheTag } from "next/cache";
import * as api from "./api";
import type { VideoList } from "./types";

export async function getCachedStats() {
  "use cache";
  cacheTag("stats");
  try {
    return await api.getStats();
  } catch {
    return null;
  }
}

export async function getCachedJobs() {
  "use cache";
  cacheTag("jobs");
  try {
    return await api.getJobs();
  } catch {
    return null;
  }
}

export async function getCachedJob(id: string) {
  "use cache";
  cacheTag("jobs");
  cacheTag(`job-${id}`);
  try {
    return await api.getJob(id);
  } catch {
    return null;
  }
}

export async function getCachedVideos(): Promise<VideoList> {
  "use cache";
  cacheTag("videos");
  try {
    return await api.getVideos({ limit: 24 });
  } catch {
    return { videos: [], total: 0 };
  }
}

export async function getCachedVideo(id: string) {
  "use cache";
  cacheTag("videos");
  cacheTag(`video-${id}`);
  try {
    return await api.getVideo(id);
  } catch {
    return null;
  }
}

export async function getCachedScene(id: string) {
  "use cache";
  cacheTag("scenes");
  cacheTag(`scene-${id}`);
  try {
    return await api.getScene(id);
  } catch {
    return null;
  }
}

export async function getCachedScenes(tags?: string) {
  "use cache";
  cacheTag("scenes");
  try {
    return await api.getScenes({
      processing_tags: tags || undefined,
      limit: 24,
    });
  } catch {
    return { scenes: [], total: 0 };
  }
}
