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
    database_url: str = "postgresql+asyncpg://broll:broll@localhost:5432/broll"

    # API Keys
    openrouter_api_key: str = ""

    # Paths
    input_path: Path = Path("./data/videos")
    intermediate_path: Path = Path("./data/intermediate")
    output_path: Path = Path("./data/output")
    thumbnail_path: Path = Path("./data/thumbnails")

    # Model config
    caption_model: str = "tollea1234/Molmo2-8B-FP8"
    clip_model: str = "jinaai/jina-clip-v2"
    embedding_dim: int = 1024

    # Processing
    scene_threshold: float = 27.0
    keyframe_position: Literal["start", "middle", "end"] = "middle"
    delete_intermediates: bool = False
    max_concurrent_jobs: int = 4


@lru_cache
def get_settings() -> Settings:
    return Settings()
