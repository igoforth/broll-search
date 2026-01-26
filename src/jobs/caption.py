import asyncio
import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import get_settings
from src.db.models import Scene
from src.db.session import async_session_factory
from src.jobs.queue import JobHandle
from src.services.captioning import generate_caption
from src.services.embedding import get_text_embedding

logger = logging.getLogger(__name__)
settings = get_settings()

# Concurrent tasks limit (rate limiting handled by captioning service)
# Higher value allows tasks to queue up for rate-limited API calls
MAX_CONCURRENT_CAPTIONS = 10


async def caption_scenes(
    job: JobHandle,
    batch_size: int | None = None,
    video_id: str | None = None,
) -> dict:
    results = {"scenes_captioned": 0, "total": 0, "errors": []}
    processed = 0
    lock = asyncio.Lock()

    async with async_session_factory() as session:
        stmt = select(Scene).where(Scene.processing_status == "transcribed")
        if video_id:
            stmt = stmt.where(Scene.video_id == UUID(video_id))
        if batch_size:
            stmt = stmt.limit(batch_size)

        result = await session.execute(stmt)
        scenes = list(result.scalars().all())
        total = len(scenes)
        results["total"] = total

        semaphore = asyncio.Semaphore(MAX_CONCURRENT_CAPTIONS)

        async def process_with_semaphore(scene: Scene):
            nonlocal processed
            async with semaphore:
                try:
                    await process_scene_caption(session, scene)
                    async with lock:
                        results["scenes_captioned"] += 1
                except Exception as e:
                    logger.exception(f"Error captioning scene {scene.id}")
                    async with lock:
                        results["errors"].append({"scene_id": str(scene.id), "error": str(e)})
                finally:
                    async with lock:
                        processed += 1
                        job.progress = processed / total if total > 0 else 1.0

        await asyncio.gather(*[process_with_semaphore(scene) for scene in scenes])
        await session.commit()

    return results


async def process_scene_caption(session: AsyncSession, scene: Scene) -> None:
    if not scene.scene_clip_path:
        raise ValueError(f"Scene {scene.id} has no scene clip path")

    clip_path = Path(scene.scene_clip_path)
    if not clip_path.exists():
        raise FileNotFoundError(f"Scene clip not found: {clip_path}")

    # Generate caption with transcript context (transcript already set by transcribe job)
    caption = await generate_caption(clip_path, transcript=scene.transcript)
    scene.caption = caption

    # Generate embedding
    embedding = await get_text_embedding(caption)
    scene.caption_embedding = embedding

    scene.processing_status = "captioned"

    # Delete intermediate clip after captioning
    if settings.delete_intermediates:
        try:
            clip_path.unlink()
            scene.scene_clip_path = None
        except OSError:
            pass

    # await session.flush()  # Causes "Session is already flushing" with concurrent tasks
