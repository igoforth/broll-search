import {
  SmartSearchParams,
  SmartSearchResponse,
  DeleteResponse,
  HealthStatus,
  Job,
  JobList,
  Scene,
  SceneDetail,
  SceneList,
  Stats,
  Video,
  VideoDetail,
  VideoList,
} from "./types";

const isServer = typeof window === "undefined";
const API_BASE = isServer
  ? (process.env.API_URL || "http://localhost:8000")
  : "/api";

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${API_BASE}${path}`;
  const headers: HeadersInit = {
    "Content-Type": "application/json",
    ...options.headers,
  };

  const response = await fetch(url, { ...options, headers });
  if (!response.ok) {
    const error = await response.text();
    throw new Error(error || `Request failed: ${response.status}`);
  }
  return response.json();
}

function buildQuery(params: Record<string, unknown>): string {
  const searchParams = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null) {
      searchParams.set(key, String(value));
    }
  }
  const query = searchParams.toString();
  return query ? `?${query}` : "";
}

export async function getHealth(): Promise<HealthStatus> {
  return request("/health");
}

export async function getStats(): Promise<Stats> {
  return request("/stats");
}

export async function getVideos(
  limit = 24,
  offset = 0
): Promise<VideoList> {
  return request(`/videos${buildQuery({ limit, offset })}`);
}

export async function getVideo(videoId: string): Promise<VideoDetail> {
  return request(`/videos/${videoId}`);
}

export async function deleteVideos(ids: string[]): Promise<DeleteResponse> {
  return request("/videos", {
    method: "DELETE",
    body: JSON.stringify({ ids }),
  });
}

export async function uploadVideo(
  file: File,
  onProgress?: (progress: number) => void
): Promise<{ id: string; filename: string }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/videos/upload`);

    if (onProgress) {
      xhr.upload.addEventListener("progress", (event) => {
        if (event.lengthComputable) {
          const percent = Math.round((event.loaded / event.total) * 100);
          onProgress(percent);
        }
      });
    }

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText));
      } else {
        reject(new Error(xhr.responseText || `Upload failed: ${xhr.status}`));
      }
    };

    xhr.onerror = () => reject(new Error("Upload failed"));

    const formData = new FormData();
    formData.append("file", file);
    xhr.send(formData);
  });
}

export async function getScenes(params: {
  video_id?: string;
  processing_status?: string;
  limit?: number;
  offset?: number;
}): Promise<SceneList> {
  return request(`/scenes${buildQuery(params)}`);
}

export async function getScene(sceneId: string): Promise<SceneDetail> {
  return request(`/scenes/${sceneId}`);
}

export async function deleteScenes(ids: string[]): Promise<DeleteResponse> {
  return request("/scenes", {
    method: "DELETE",
    body: JSON.stringify({ ids }),
  });
}

export async function getJobs(status?: string): Promise<JobList> {
  return request(`/jobs${buildQuery({ status })}`);
}

export async function getJob(jobId: string): Promise<Job> {
  return request(`/jobs/${jobId}`);
}

export async function createJob(params: {
  type: "ingest" | "transcribe" | "caption" | "embed";
  force_reprocess?: boolean;
  batch_size?: number;
  video_id?: string;
}): Promise<{ job_id: string; status: string; type: string }> {
  return request("/jobs", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export async function cancelJob(jobId: string): Promise<{ job_id: string; status: string }> {
  return request(`/jobs/${jobId}`, {
    method: "DELETE",
  });
}

export async function smartSearch(
  params: SmartSearchParams
): Promise<SmartSearchResponse> {
  const formData = new FormData();
  formData.append("queries", JSON.stringify(params.queries));
  formData.append("segment", String(params.segment));
  formData.append("unique_scenes", String(params.unique_scenes));
  formData.append("limit", String(params.limit));
  formData.append("threshold", String(params.threshold));
  for (const image of params.images) {
    formData.append("images", image);
  }

  const url = `${API_BASE}/search`;
  const response = await fetch(url, { method: "POST", body: formData });
  if (!response.ok) {
    const error = await response.text();
    throw new Error(error || `Request failed: ${response.status}`);
  }
  return response.json();
}

// Asset URLs are always client-relative since they're rendered in HTML for browser fetch
export function getThumbnailUrl(sceneId: string): string {
  return `/api/scenes/${sceneId}/thumbnail`;
}

export function getDownloadUrl(sceneId: string): string {
  return `/api/scenes/${sceneId}/download`;
}

export function getVideoThumbnailUrl(videoId: string): string {
  return `/api/videos/${videoId}/thumbnail`;
}
