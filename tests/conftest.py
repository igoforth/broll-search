"""Shared pytest fixtures for B-roll search tests."""

import asyncio
import uuid
from datetime import datetime, UTC
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.pool import StaticPool

from src.config import Settings
from src.db.models import Base, Job, Scene, Video
from src.jobs.queue import JobQueue


# --- Settings Fixtures ---


@pytest.fixture
def mock_settings() -> Settings:
    """Create a mock settings object with test values."""
    settings = MagicMock(spec=Settings)
    settings.database_url = "sqlite+aiosqlite:///:memory:"
    settings.openrouter_api_key = "test-api-key"
    settings.input_path = Path("/tmp/test/videos")
    settings.intermediate_path = Path("/tmp/test/intermediate")
    settings.output_path = Path("/tmp/test/output")
    settings.thumbnail_path = Path("/tmp/test/thumbnails")
    settings.caption_model = "test-model"
    settings.clip_model = "test-jina-clip"
    settings.embedding_dim = 1024
    settings.scene_threshold = 27.0
    settings.keyframe_position = "middle"
    settings.delete_intermediates = True
    settings.max_concurrent_jobs = 2
    return settings


@pytest.fixture
def settings_patch(mock_settings):
    """Patch get_settings to return mock settings."""
    with patch("src.config.get_settings", return_value=mock_settings):
        yield mock_settings


# --- Database Fixtures ---


@pytest_asyncio.fixture
async def mock_session():
    """Create a mock async session."""
    session = AsyncMock(spec=AsyncSession)
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.flush = AsyncMock()
    session.add = MagicMock()
    session.delete = AsyncMock()
    return session


@pytest_asyncio.fixture
async def mock_session_factory(mock_session):
    """Create a mock session factory that returns the mock session."""
    factory = MagicMock()
    factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
    factory.return_value.__aexit__ = AsyncMock(return_value=None)
    return factory


# --- Job Queue Fixtures ---


@pytest.fixture
def mock_job() -> Job:
    """Create a mock job for testing."""
    return Job(
        id=uuid.uuid4(),
        type="test",
        status="queued",
        progress=0.0,
        created_at=datetime.now(UTC),
    )


@pytest_asyncio.fixture
async def job_queue(settings_patch) -> JobQueue:
    """Create a job queue for testing."""
    queue = JobQueue(max_concurrent=2)
    await queue.start()
    yield queue
    await queue.stop()


# --- Model Fixtures ---


@pytest.fixture
def sample_video() -> Video:
    """Create a sample video model for testing."""
    return Video(
        id=uuid.uuid4(),
        path="/test/video.mp4",
        filename="video.mp4",
        duration_seconds=120.0,
        frame_rate=30.0,
        resolution="1920x1080",
        status="completed",
    )


@pytest.fixture
def sample_scene(sample_video) -> Scene:
    """Create a sample scene model for testing."""
    return Scene(
        id=uuid.uuid4(),
        video_id=sample_video.id,
        scene_index=0,
        start_time=0.0,
        end_time=5.0,
        keyframe_path="/tmp/test/keyframe.jpg",
        scene_clip_path="/tmp/test/clip.mp4",
        scene_path="/tmp/test/scene.mp4",
        caption="test caption, outdoor, walking",
        caption_embedding=[0.1] * 1024,
        image_embedding=[0.1] * 1024,
        processing_status="complete",
    )


# --- Embedding Fixtures ---


@pytest.fixture
def mock_embedding():
    """Create a normalized mock embedding vector."""
    import numpy as np
    vec = np.random.randn(1024)
    vec = vec / np.linalg.norm(vec)
    return vec.tolist()


@pytest.fixture
def mock_clip_model():
    """Mock the Jina CLIP model."""
    import numpy as np

    mock_model = MagicMock()

    # Mock encode_image to return normalized 1024-dim vector
    def mock_encode_image(images):
        batch_size = len(images)
        vecs = np.random.randn(batch_size, 1024)
        vecs = vecs / np.linalg.norm(vecs, axis=1, keepdims=True)
        return vecs

    # Mock encode_text to return normalized 1024-dim vector
    def mock_encode_text(texts):
        batch_size = len(texts)
        vecs = np.random.randn(batch_size, 1024)
        vecs = vecs / np.linalg.norm(vecs, axis=1, keepdims=True)
        return vecs

    mock_model.encode_image = MagicMock(side_effect=mock_encode_image)
    mock_model.encode_text = MagicMock(side_effect=mock_encode_text)
    mock_model.eval = MagicMock()
    mock_model.to = MagicMock(return_value=mock_model)

    return mock_model


# --- Video Processing Fixtures ---


@pytest.fixture
def mock_ffprobe_output():
    """Create mock ffprobe JSON output."""
    return {
        "format": {"duration": "120.5"},
        "streams": [
            {
                "codec_type": "video",
                "r_frame_rate": "30000/1001",
                "width": 1920,
                "height": 1080,
            },
            {
                "codec_type": "audio",
                "sample_rate": "48000",
            },
        ],
    }


@pytest.fixture
def mock_subprocess_success():
    """Create a mock successful subprocess result."""
    result = MagicMock()
    result.returncode = 0
    result.stdout = ""
    result.stderr = ""
    return result


# --- HTTP Client Fixtures ---


@pytest.fixture
def mock_httpx_response():
    """Create a mock httpx response."""
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "choices": [{"message": {"content": "A person walking in a park."}}]
    }
    response.raise_for_status = MagicMock()
    return response


@pytest.fixture
def mock_openai_completion():
    """Create a mock OpenAI completion response."""
    completion = MagicMock()
    completion.choices = [
        MagicMock(
            message=MagicMock(
                content='{"tags": ["person", "walking", "park", "outdoor", "sunny"]}'
            )
        )
    ]
    return completion


# --- File System Fixtures ---


@pytest.fixture
def temp_video_file(tmp_path) -> Path:
    """Create a temporary video file path."""
    video_path = tmp_path / "test_video.mp4"
    video_path.touch()
    return video_path


@pytest.fixture
def temp_image_file(tmp_path) -> Path:
    """Create a temporary image file with actual content."""
    from PIL import Image

    image_path = tmp_path / "test_image.jpg"
    img = Image.new("RGB", (100, 100), color="red")
    img.save(image_path)
    return image_path


@pytest.fixture
def temp_audio_file(tmp_path) -> Path:
    """Create a temporary audio file path."""
    audio_path = tmp_path / "test_audio.wav"
    audio_path.touch()
    return audio_path


# --- Async Helpers ---


@pytest.fixture
def event_loop():
    """Create an event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


def async_return(value: Any) -> AsyncMock:
    """Helper to create an AsyncMock that returns a value."""
    mock = AsyncMock()
    mock.return_value = value
    return mock
