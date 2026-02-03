from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, PlainSerializer


def _serialize_utc(v: datetime) -> str:
    if v.tzinfo is None:
        return v.isoformat() + "Z"
    return v.astimezone(UTC).isoformat().replace("+00:00", "Z")


UTCDatetime = Annotated[datetime, PlainSerializer(_serialize_utc)]


class JobRequest(BaseModel):
    type: Literal["ingest", "transcribe", "caption", "embed"]
    # ingest options
    force_reprocess: bool = False
    # shared options
    batch_size: int | None = Field(default=None, ge=1)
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
    result: dict | None
    started_at: UTCDatetime | None
    completed_at: UTCDatetime | None
    error: str | None


class QueryItem(BaseModel):
    type: Literal["text", "image"]
    text: str | None = None


class SearchResult(BaseModel):
    scene_id: str
    video_id: str
    video_filename: str
    scene_index: int
    start_time: float
    end_time: float
    duration: float
    caption: str | None
    processing_tags: list[str]
    similarity_score: float
    thumbnail_url: str


class SearchSegment(BaseModel):
    segment_index: int
    text: str
    query_type: Literal["text", "image"]
    visual_query: str | None = None
    visual_reasoning: str | None = None
    suggestions: list[SearchResult]


class SmartSearchResponse(BaseModel):
    segments: list[SearchSegment]
    query_time_ms: float
    segmented: bool
    unique_mode: bool
    visualized: bool = False


class SceneResponse(BaseModel):
    id: str
    video_id: str
    video_filename: str
    scene_index: int
    start_time: float
    end_time: float
    duration: float
    caption: str | None
    processing_tags: list[str]
    thumbnail_url: str
    download_url: str


class SceneDetailResponse(SceneResponse):
    transcript: str | None


class VideoResponse(BaseModel):
    id: str
    path: str
    filename: str
    duration_seconds: float | None
    frame_rate: float | None
    resolution: str | None
    title: str | None
    year: int | None
    genre: str | None
    description: str | None
    show_name: str | None
    season_number: int | None
    episode_number: int | None
    status: str
    scene_count: int
    created_at: UTCDatetime


class VideoListResponse(BaseModel):
    videos: list[VideoResponse]
    total: int


class HealthResponse(BaseModel):
    status: str
    database: str
    jobs_queued: int


class VideoDetailResponse(BaseModel):
    id: str
    path: str
    filename: str
    duration_seconds: float | None
    frame_rate: float | None
    resolution: str | None
    title: str | None
    year: int | None
    genre: str | None
    description: str | None
    show_name: str | None
    season_number: int | None
    episode_number: int | None
    status: str
    error_message: str | None
    created_at: UTCDatetime
    scenes: list[SceneResponse]


class SceneListResponse(BaseModel):
    scenes: list[SceneResponse]
    total: int


class JobListResponse(BaseModel):
    jobs: list[JobStatusResponse]
    total: int


class StatsResponse(BaseModel):
    total_videos: int
    total_scenes: int
    scenes_searchable: int
    scenes_unprocessed: int
    jobs_queued: int
    jobs_running: int



class VideoFiltersResponse(BaseModel):
    statuses: list[str]
    genres: list[str]
    years: list[int]
    show_names: list[str]


class DeleteRequest(BaseModel):
    ids: list[str] = Field(..., min_length=1, max_length=100)


class DeleteResponse(BaseModel):
    deleted: int
    failed: int
    errors: list[str]
