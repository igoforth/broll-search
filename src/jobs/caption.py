import asyncio
import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import get_settings
from src.db.models import Scene
from src.db.session import async_session_factory
from src.jobs.queue import Job
from src.services.captioning import generate_caption
from src.services.embedding import get_text_embedding
from src.services.transcription import transcribe_audio

logger = logging.getLogger(__name__)
settings = get_settings()

# Concurrent tasks limit (rate limiting handled by captioning service)
# Higher value allows tasks to queue up for rate-limited API calls
MAX_CONCURRENT_CAPTIONS = 10


async def caption_scenes(
    job: Job,
    batch_size: int = 50,
    video_id: str | None = None,
) -> dict:
    results = {"scenes_captioned": 0, "errors": []}
    processed = 0
    lock = asyncio.Lock()

    async with async_session_factory() as session:
        stmt = select(Scene).where(
            Scene.processing_status.in_(["pending", "clips_extracted"])
        )
        if video_id:
            stmt = stmt.where(Scene.video_id == UUID(video_id))
        stmt = stmt.limit(batch_size)

        result = await session.execute(stmt)
        scenes = list(result.scalars().all())
        total = len(scenes)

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

    # Step 1: Transcribe audio
    transcript = None
    try:
        transcript = await transcribe_audio(clip_path)
        scene.transcript = transcript if transcript else None
    except Exception as e:
        logger.warning(f"Transcription failed for scene {scene.id}: {e}")

    # Step 2: Generate caption with transcript context
    caption = await generate_caption(clip_path, transcript=transcript)
    scene.caption = caption

    # Step 3: Generate embedding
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

    await session.flush()
