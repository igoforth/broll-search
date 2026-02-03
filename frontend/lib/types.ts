export interface Video {
  id: string;
  path: string;
  filename: string;
  duration_seconds: number | null;
  frame_rate: number | null;
  resolution: string | null;
  title: string | null;
  year: number | null;
  genre: string | null;
  description: string | null;
  show_name: string | null;
  season_number: number | null;
  episode_number: number | null;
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
  processing_tags: string[];
  thumbnail_url: string;
  download_url: string;
}

export interface SceneDetail extends Scene {
  transcript: string | null;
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
  scenes_searchable: number;
  scenes_unprocessed: number;
  jobs_queued: number;
  jobs_running: number;
}

export interface SearchResult {
  scene_id: string;
  video_id: string;
  video_filename: string;
  scene_index: number;
  start_time: number;
  end_time: number;
  duration: number;
  caption: string | null;
  processing_tags: string[];
  similarity_score: number;
  thumbnail_url: string;
}

export interface QueryItem {
  type: "text" | "image";
  text?: string;
}

export interface SearchSegment {
  segment_index: number;
  text: string;
  query_type: "text" | "image";
  visual_query: string | null;
  visual_reasoning: string | null;
  suggestions: SearchResult[];
}

export interface SmartSearchParams {
  queries: QueryItem[];
  images: File[];
  segment: boolean;
  unique_scenes: boolean;
  visualize: boolean;
  limit: number;
  threshold: number;
}

export interface SmartSearchResponse {
  segments: SearchSegment[];
  query_time_ms: number;
  segmented: boolean;
  unique_mode: boolean;
  visualized: boolean;
}

export interface HealthStatus {
  status: string;
  database: string;
  jobs_queued: number;
}

export interface VideoFilters {
  statuses: string[];
  genres: string[];
  years: number[];
  show_names: string[];
}

export interface DeleteResponse {
  deleted: number;
  failed: number;
  errors: string[];
}
