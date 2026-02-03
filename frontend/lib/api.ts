import type {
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
  VideoFilters,
  VideoList,
} from "./types";

const isServer = typeof window === "undefined";
const API_BASE = isServer
  ? process.env.API_URL || "http://localhost:8000"
  : "/api";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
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
  params: {
    limit?: number;
    offset?: number;
    status?: string;
    genre?: string;
    year?: number;
    show_name?: string;
    search?: string;
  } = {},
): Promise<VideoList> {
  return request(`/videos${buildQuery(params)}`);
}

export async function getVideoFilters(): Promise<VideoFilters> {
  return request("/videos/filters");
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

const CHUNK_SIZE = 50 * 1024 * 1024; // 50MB

export async function uploadVideo(
  file: File,
  onProgress?: (progress: number) => void,
): Promise<{ id: string; filename: string }> {
  const totalChunks = Math.ceil(file.size / CHUNK_SIZE);

  if (totalChunks <= 1) {
    return uploadSingle(file, onProgress);
  }

  const uploadId = crypto.randomUUID();
  let totalBytesSent = 0;

  for (let i = 0; i < totalChunks; i++) {
    const start = i * CHUNK_SIZE;
    const end = Math.min(start + CHUNK_SIZE, file.size);
    const blob = file.slice(start, end);
    const chunkSize = end - start;

    const result = await sendChunk(blob, uploadId, i, totalChunks, file.name, (loaded) => {
      if (onProgress) {
        const percent = Math.round(((totalBytesSent + loaded) / file.size) * 100);
        onProgress(Math.min(percent, 100));
      }
    });

    totalBytesSent += chunkSize;

    if (i === totalChunks - 1) {
      return result as { id: string; filename: string };
    }
  }

  throw new Error("Upload failed: unexpected end of chunks");
}

function uploadSingle(
  file: File,
  onProgress?: (progress: number) => void,
): Promise<{ id: string; filename: string }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/videos/upload`);
    if (onProgress) {
      xhr.upload.addEventListener("progress", (event) => {
        if (event.lengthComputable) {
          onProgress(Math.round((event.loaded / event.total) * 100));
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

function sendChunk(
  blob: Blob,
  uploadId: string,
  chunkIndex: number,
  totalChunks: number,
  filename: string,
  onChunkProgress: (loaded: number) => void,
): Promise<Record<string, unknown>> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/videos/upload/chunk`);
    xhr.upload.addEventListener("progress", (event) => {
      if (event.lengthComputable) onChunkProgress(event.loaded);
    });
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText));
      } else {
        reject(new Error(xhr.responseText || `Chunk upload failed: ${xhr.status}`));
      }
    };
    xhr.onerror = () => reject(new Error("Chunk upload failed"));
    const formData = new FormData();
    formData.append("chunk", blob);
    formData.append("upload_id", uploadId);
    formData.append("chunk_index", String(chunkIndex));
    formData.append("total_chunks", String(totalChunks));
    formData.append("filename", filename);
    xhr.send(formData);
  });
}

export async function getScenes(params: {
  video_id?: string;
  processing_tags?: string;
  search?: string;
  min_duration?: number;
  max_duration?: number;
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

export async function cancelJob(
  jobId: string,
): Promise<{ job_id: string; status: string }> {
  return request(`/jobs/${jobId}`, {
    method: "DELETE",
  });
}

export async function smartSearch(
  params: SmartSearchParams,
): Promise<SmartSearchResponse> {
  const formData = new FormData();
  formData.append("queries", JSON.stringify(params.queries));
  formData.append("segment", String(params.segment));
  formData.append("unique_scenes", String(params.unique_scenes));
  formData.append("visualize", String(params.visualize));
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
