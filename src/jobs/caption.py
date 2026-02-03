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
        stmt = select(Scene.id).where(
            ~Scene.processing_tags.contains(["caption"]),
            Scene.keyframe_path.isnot(None),
        )
        if video_id:
            stmt = stmt.where(Scene.video_id == UUID(video_id))
        if batch_size:
            stmt = stmt.limit(batch_size)

        result = await session.execute(stmt)
        scene_ids = list(result.scalars().all())

    total = len(scene_ids)
    results["total"] = total
    job.result = results

    semaphore = asyncio.Semaphore(MAX_CONCURRENT_CAPTIONS)

    async def process_with_semaphore(scene_id: UUID):
        nonlocal processed
        async with semaphore:
            if job.cancelled:
                return
            try:
                async with async_session_factory() as session:
                    stmt = (
                        select(Scene)
                        .options(joinedload(Scene.video))
                        .where(Scene.id == scene_id)
                    )
                    result = await session.execute(stmt)
                    scene = result.scalar_one()
                    await process_scene_caption(session, scene)
                    await session.commit()
                async with lock:
                    results["scenes_captioned"] += 1
            except Exception as e:
                logger.exception(f"Error captioning scene {scene_id}")
                async with lock:
                    results["errors"].append({"scene_id": str(scene_id), "error": str(e)})
            finally:
                async with lock:
                    processed += 1
                    job.result = results
                    job.progress = processed / total if total > 0 else 1.0

    await asyncio.gather(*[process_with_semaphore(sid) for sid in scene_ids])
    job.check_cancelled()
    return results


async def process_scene_caption(session: AsyncSession, scene: Scene) -> None:
    video_path = scene.video.path
    if not video_path:
        raise ValueError(f"Video {scene.video_id} has no video file path")

    path = Path(video_path)
    if not path.exists():
        raise FileNotFoundError(f"Video file not found: {path}")

    clip_bytes = await extract_clip(path, scene.start_time, scene.end_time)

    caption = await generate_caption(clip_bytes, transcript=scene.transcript)
    scene.caption = caption

    embedding = await get_text_embedding(caption)
    scene.caption_embedding = embedding

    scene.processing_tags = scene.processing_tags + ["caption"]
