from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    database_url: str

    # API Keys
    openrouter_api_key: str

    # Paths
    input_path: Path = Path("./data/videos")
    output_path: Path = Path("./data/output")
    thumbnail_path: Path = Path("./data/thumbnails")

    # Model config
    caption_model: str = "allenai/Molmo2-8B"
    clip_model: str = "jinaai/jina-clip-v2"
    embedding_dim: int = 1024

    # Caption backend: "openrouter" or "vllm"
    caption_backend: Literal["openrouter", "vllm"] = "openrouter"

    # vLLM remote config (only needed if caption_backend="vllm")
    vllm_base_url: str = ""
    vllm_cf_access_client_id: str = ""
    vllm_cf_access_client_secret: str = ""

    # CORS (comma-separated origins)
    cors_origins: str = "http://localhost:3000"

    # Thumbnails
    thumbnail_width: int = 640
    thumbnail_height: int = 360

    # Upload
    chunk_size_mb: int = 50

    # Processing
    scene_threshold: float = 27.0
    min_scene_duration: float = 1.0
    keyframe_position: Literal["start", "middle", "end"] = "middle"
    max_concurrent_jobs: int = 4


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
