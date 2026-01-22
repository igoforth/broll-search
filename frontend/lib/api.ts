import axios from "axios";
import {
  BrollSuggestionResponse,
  DeleteResponse,
  HealthStatus,
  Job,
  JobList,
  Scene,
  SceneList,
  SearchResponse,
  Stats,
  Video,
  VideoDetail,
} from "./types";

const API_BASE = "/api";

export const api = axios.create({
  baseURL: API_BASE,
  headers: {
    "Content-Type": "application/json",
  },
});

export async function getHealth(): Promise<HealthStatus> {
  const { data } = await api.get("/health");
  return data;
}

export async function getStats(): Promise<Stats> {
  const { data } = await api.get("/stats");
  return data;
}

export async function getVideos(
  limit = 50,
  offset = 0
): Promise<Video[]> {
  const { data } = await api.get("/videos", {
    params: { limit, offset },
  });
  return data;
}

export async function getVideo(videoId: string): Promise<VideoDetail> {
  const { data } = await api.get(`/videos/${videoId}`);
  return data;
}

export async function deleteVideos(ids: string[]): Promise<DeleteResponse> {
  const { data } = await api.delete("/videos", { data: { ids } });
  return data;
}

export async function uploadVideo(
  file: File,
  onProgress?: (progress: number) => void
): Promise<{ filename: string; path: string }> {
  const formData = new FormData();
  formData.append("file", file);
  const { data } = await api.post("/videos/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress: (progressEvent) => {
      if (onProgress && progressEvent.total) {
        const percent = Math.round((progressEvent.loaded / progressEvent.total) * 100);
        onProgress(percent);
      }
    },
  });
  return data;
}

export async function getScenes(params: {
  video_id?: string;
  processing_status?: string;
  limit?: number;
  offset?: number;
}): Promise<SceneList> {
  const { data } = await api.get("/scenes", { params });
  return data;
}

export async function getScene(sceneId: string): Promise<Scene> {
  const { data } = await api.get(`/scenes/${sceneId}`);
  return data;
}

export async function deleteScenes(ids: string[]): Promise<DeleteResponse> {
  const { data } = await api.delete("/scenes", { data: { ids } });
  return data;
}

export async function getJobs(status?: string): Promise<JobList> {
  const { data } = await api.get("/jobs", {
    params: status ? { status } : undefined,
  });
  return data;
}

export async function getJob(jobId: string): Promise<Job> {
  const { data } = await api.get(`/jobs/${jobId}`);
  return data;
}

export async function startIngest(params: {
  filename_pattern?: string;
  force_reprocess?: boolean;
}): Promise<{ job_id: string; status: string }> {
  const { data } = await api.post("/jobs/ingest", params);
  return data;
}

export async function startCaption(params: {
  batch_size?: number;
  video_id?: string;
}): Promise<{ job_id: string; status: string }> {
  const { data } = await api.post("/jobs/caption", params);
  return data;
}

export async function startEmbed(params: {
  batch_size?: number;
  video_id?: string;
}): Promise<{ job_id: string; status: string }> {
  const { data } = await api.post("/jobs/embed", params);
  return data;
}

export async function searchScenes(params: {
  query_type: "text" | "image";
  query?: string;
  image_base64?: string;
  limit?: number;
  threshold?: number;
}): Promise<SearchResponse> {
  const { data } = await api.post("/search", params);
  return data;
}

export async function suggestBroll(params: {
  transcript: string;
  suggestions_per_segment?: number;
  threshold?: number;
}): Promise<BrollSuggestionResponse> {
  const { data } = await api.post("/suggest-broll", params);
  return data;
}

export function getThumbnailUrl(sceneId: string): string {
  return `${API_BASE}/scenes/${sceneId}/thumbnail`;
}

export function getDownloadUrl(sceneId: string): string {
  return `${API_BASE}/scenes/${sceneId}/download`;
}
