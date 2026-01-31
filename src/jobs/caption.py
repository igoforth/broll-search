import asyncio
import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from src.db.models import Scene
from src.db.session import async_session_factory
from src.jobs.queue import JobHandle
from src.services.captioning import generate_caption
from src.services.embedding import get_text_embedding
from src.services.video import extract_clip

logger = logging.getLogger(__name__)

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
        stmt = (
            select(Scene)
            .options(joinedload(Scene.video))
            .where(Scene.processing_status == "transcribed")
        )
        if video_id:
            stmt = stmt.where(Scene.video_id == UUID(video_id))
        if batch_size:
            stmt = stmt.limit(batch_size)

        result = await session.execute(stmt)
        scenes = list(result.scalars().all())
        total = len(scenes)
        results["total"] = total
        job.result = results

        semaphore = asyncio.Semaphore(MAX_CONCURRENT_CAPTIONS)

        async def process_with_semaphore(scene: Scene):
            nonlocal processed
            async with semaphore:
                if job.cancelled:
                    return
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
                        job.result = results
                        job.progress = processed / total if total > 0 else 1.0

        await asyncio.gather(*[process_with_semaphore(scene) for scene in scenes])
        job.check_cancelled()
        await session.commit()

    return results


async def process_scene_caption(session: AsyncSession, scene: Scene) -> None:
    encoded_path = scene.video.encoded_path
    if not encoded_path:
        raise ValueError(f"Video {scene.video_id} has no encoded file")

    path = Path(encoded_path)
    if not path.exists():
        raise FileNotFoundError(f"Encoded video not found: {path}")

    clip_bytes = await extract_clip(path, scene.start_time, scene.end_time)

    caption = await generate_caption(clip_bytes, transcript=scene.transcript)
    scene.caption = caption

    embedding = await get_text_embedding(caption)
    scene.caption_embedding = embedding

    scene.processing_status = "captioned"
