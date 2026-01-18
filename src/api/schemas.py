from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class IngestRequest(BaseModel):
    filename_pattern: str = "*.mp4"
    force_reprocess: bool = False


class CaptionRequest(BaseModel):
    batch_size: int = Field(default=50, ge=1, le=500)
    video_id: str | None = None


class EmbedRequest(BaseModel):
    batch_size: int = Field(default=100, ge=1, le=500)
    video_id: str | None = None


class JobResponse(BaseModel):
    job_id: str
    status: str
    type: str | None = None


class JobStatusResponse(BaseModel):
    job_id: str
    type: str
    status: str
    progress: float
    started_at: datetime | None
    completed_at: datetime | None
    error: str | None


class SearchRequest(BaseModel):
    query_type: Literal["text", "image"]
    query: str | None = None
    image_base64: str | None = None
    limit: int = Field(default=20, ge=1, le=100)
    threshold: float = Field(default=0.5, ge=0.0, le=1.0)


class SearchResult(BaseModel):
    scene_id: str
    video_id: str
    video_filename: str
    start_time: float
    end_time: float
    duration: float
    caption: str | None
    similarity_score: float
    thumbnail_url: str


class SearchResponse(BaseModel):
    results: list[SearchResult]
    total: int
    query_time_ms: float


class SceneResponse(BaseModel):
    id: str
    video_id: str
    video_filename: str
    scene_index: int
    start_time: float
    end_time: float
    duration: float
    caption: str | None
    thumbnail_url: str
    download_url: str


class VideoResponse(BaseModel):
    id: str
    path: str
    filename: str
    duration_seconds: float | None
    frame_rate: float | None
    resolution: str | None
    status: str
    scene_count: int
    created_at: datetime


class HealthResponse(BaseModel):
    status: str
    database: str
    jobs_queued: int
