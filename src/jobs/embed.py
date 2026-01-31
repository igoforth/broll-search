import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

from src.config import get_settings
from src.db.models import Scene
from src.db.session import async_session_factory
from src.jobs.queue import JobHandle
from src.services.embedding import get_image_embedding

logger = logging.getLogger(__name__)
settings = get_settings()


async def embed_keyframes(
    job: JobHandle,
    batch_size: int | None = None,
    video_id: str | None = None,
) -> dict:
    results = {"scenes_embedded": 0, "total": 0, "errors": []}

    async with async_session_factory() as session:
        stmt = select(Scene).where(Scene.processing_status == "captioned")
        if video_id:
            stmt = stmt.where(Scene.video_id == UUID(video_id))
        if batch_size:
            stmt = stmt.limit(batch_size)

        result = await session.execute(stmt)
        scenes = list(result.scalars().all())

        total = len(scenes)
        results["total"] = total
        job.result = results
        processed = 0

        for scene in scenes:
            job.check_cancelled()
            try:
                if not scene.keyframe_path:
                    raise ValueError(f"Scene {scene.id} has no keyframe path")

                keyframe_path = Path(scene.keyframe_path)
                if not keyframe_path.exists():
                    raise FileNotFoundError(f"Keyframe not found: {keyframe_path}")

                embedding = await get_image_embedding(keyframe_path)
                scene.image_embedding = embedding
                scene.processing_status = "complete"
                results["scenes_embedded"] += 1

            except Exception as e:
                logger.exception(f"Error embedding scene {scene.id}")
                results["errors"].append({"scene_id": str(scene.id), "error": str(e)})

            processed += 1
            job.result = results
            job.progress = processed / total if total > 0 else 1.0

        await session.commit()

    return results
