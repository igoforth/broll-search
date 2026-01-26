export interface Video {
  id: string;
  path: string;
  filename: string;
  duration_seconds: number | null;
  frame_rate: number | null;
  resolution: string | null;
  status: string;
  scene_count: number;
  created_at: string;
}

export interface VideoList {
  videos: Video[];
  total: number;
}

export interface VideoDetail extends Omit<Video, "scene_count"> {
  error_message: string | null;
  scenes: Scene[];
}

export interface Scene {
  id: string;
  video_id: string;
  video_filename: string;
  scene_index: number;
  start_time: number;
  end_time: number;
  duration: number;
  caption: string | null;
  thumbnail_url: string;
  download_url: string;
}

export interface SceneList {
  scenes: Scene[];
  total: number;
}

export interface JobResult {
  total?: number;
  videos_processed?: number;
  scenes_created?: number;
  scenes_transcribed?: number;
  scenes_captioned?: number;
  scenes_embedded?: number;
  errors?: Array<{ scene_id?: string; path?: string; error: string }>;
}

export interface Job {
  job_id: string;
  type: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  progress: number;
  result: JobResult | null;
  started_at: string | null;
  completed_at: string | null;
  error: string | null;
}

export interface JobList {
  jobs: Job[];
  total: number;
}

export interface Stats {
  total_videos: number;
  total_scenes: number;
  scenes_pending: number;
  scenes_complete: number;
  jobs_queued: number;
  jobs_running: number;
}

export interface SearchResult {
  scene_id: string;
  video_id: string;
  video_filename: string;
  start_time: number;
  end_time: number;
  duration: number;
  caption: string | null;
  similarity_score: number;
  thumbnail_url: string;
}

export interface SearchResponse {
  results: SearchResult[];
  total: number;
  query_time_ms: number;
}

export interface BrollSegment {
  segment_index: number;
  text: string;
  suggestions: SearchResult[];
}

export interface BrollSuggestionRequest {
  transcript: string;
  suggestions_per_segment?: number;
  threshold?: number;
  unique_scenes?: boolean;
}

export interface BrollSuggestionResponse {
  segments: BrollSegment[];
  processing_time_ms: number;
  unique_mode: boolean;
}

export interface SearchRequest {
  query_type: "text" | "image";
  query?: string;
  image_base64?: string;
  limit?: number;
  offset?: number;
  threshold?: number;
  exclude_scene_ids?: string[];
}

export interface HealthStatus {
  status: string;
  database: string;
  jobs_queued: number;
}

export interface DeleteResponse {
  deleted: number;
  failed: number;
  errors: string[];
}
