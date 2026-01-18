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

logger = logging.getLogger(__name__)
settings = get_settings()


async def caption_scenes(
    job: Job,
    batch_size: int = 50,
    video_id: str | None = None,
) -> dict:
    results = {"scenes_captioned": 0, "errors": []}

    async with async_session_factory() as session:
        stmt = select(Scene).where(
            Scene.processing_status.in_(["pending", "keyframe_extracted"])
        )
        if video_id:
            stmt = stmt.where(Scene.video_id == UUID(video_id))
        stmt = stmt.limit(batch_size)

        result = await session.execute(stmt)
        scenes = list(result.scalars().all())

        total = len(scenes)
        processed = 0

        for scene in scenes:
            try:
                await process_scene_caption(session, scene)
                results["scenes_captioned"] += 1
            except Exception as e:
                logger.exception(f"Error captioning scene {scene.id}")
                results["errors"].append({"scene_id": str(scene.id), "error": str(e)})

            processed += 1
            job.progress = processed / total if total > 0 else 1.0

        await session.commit()

    return results


async def process_scene_caption(session: AsyncSession, scene: Scene) -> None:
    if not scene.keyframe_path:
        raise ValueError(f"Scene {scene.id} has no keyframe path")

    keyframe_path = Path(scene.keyframe_path)
    if not keyframe_path.exists():
        raise FileNotFoundError(f"Keyframe not found: {keyframe_path}")

    caption = await generate_caption(keyframe_path)
    scene.caption = caption

    embedding = await get_text_embedding(caption)
    scene.caption_embedding = embedding

    scene.processing_status = "captioned"

    if settings.delete_intermediates:
        pass

    await session.flush()
