import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Scene
from src.db.session import async_session_factory
from src.jobs.queue import JobHandle
from src.services.transcription import transcribe_audio, unload_model

logger = logging.getLogger(__name__)


async def transcribe_scenes(
    job: JobHandle,
    batch_size: int | None = None,
    video_id: str | None = None,
) -> dict:
    """Transcribe audio from scene clips sequentially (one at a time)."""
    results = {"scenes_transcribed": 0, "total": 0, "errors": []}

    async with async_session_factory() as session:
        stmt = select(Scene).where(Scene.processing_status.in_(["pending", "clips_extracted"]))
        if video_id:
            stmt = stmt.where(Scene.video_id == UUID(video_id))
        if batch_size:
            stmt = stmt.limit(batch_size)

        result = await session.execute(stmt)
        scenes = list(result.scalars().all())
        total = len(scenes)
        results["total"] = total
        job.result = results

        for i, scene in enumerate(scenes):
            try:
                await process_scene_transcription(session, scene)
                results["scenes_transcribed"] += 1
            except Exception as e:
                logger.exception(f"Error transcribing scene {scene.id}")
                results["errors"].append({"scene_id": str(scene.id), "error": str(e)})
            finally:
                job.result = results
                job.progress = (i + 1) / total if total > 0 else 1.0

        await session.commit()

    # Unload model to free GPU memory for subsequent jobs
    unload_model()

    return results


async def process_scene_transcription(session: AsyncSession, scene: Scene) -> None:
    """Transcribe a single scene's audio."""
    if not scene.scene_path:
        raise ValueError(f"Scene {scene.id} has no clip path")

    clip_path = Path(scene.scene_path)
    if not clip_path.exists():
        raise FileNotFoundError(f"Scene clip not found: {clip_path}")

    try:
        transcript = await transcribe_audio(clip_path)
        scene.transcript = transcript if transcript else None
    except Exception as e:
        logger.warning(f"Transcription failed for scene {scene.id}: {e}")
        scene.transcript = None

    scene.processing_status = "transcribed"
    await session.flush()
