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

export interface Job {
  job_id: string;
  type: string;
  status: "queued" | "running" | "completed" | "failed";
  progress: number;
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
  text: string;
  suggestions: SearchResult[];
}

export interface BrollSuggestionResponse {
  segments: BrollSegment[];
  processing_time_ms: number;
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
