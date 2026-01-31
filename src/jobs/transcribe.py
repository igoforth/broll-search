import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from src.db.models import Scene
from src.db.session import async_session_factory
from src.jobs.queue import JobHandle
from src.services.transcription import transcribe_audio, unload_model
from src.services.video import (
    extract_audio_bytes,
    extract_subtitles,
    find_subtitle_stream,
)

logger = logging.getLogger(__name__)


async def transcribe_scenes(
    job: JobHandle,
    batch_size: int | None = None,
    video_id: str | None = None,
) -> dict:
    """Transcribe scenes using soft subtitles when available, falling back to AI."""
    results = {"scenes_transcribed": 0, "from_subtitles": 0, "total": 0, "errors": []}
    used_ai = False

    try:
        async with async_session_factory() as session:
            stmt = (
                select(Scene)
                .options(joinedload(Scene.video))
                .where(Scene.processing_status == "pending")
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

            # Cache subtitle stream index per video to avoid repeated probes
            subtitle_streams: dict[UUID, int | None] = {}

            for i, scene in enumerate(scenes):
                job.check_cancelled()
                try:
                    vid = scene.video_id
                    if vid not in subtitle_streams:
                        encoded_path = scene.video.encoded_path
                        if encoded_path and Path(encoded_path).exists():
                            subtitle_streams[vid] = await find_subtitle_stream(
                                Path(encoded_path)
                            )
                        else:
                            subtitle_streams[vid] = None

                    from_subs = await process_scene_transcription(
                        session, scene, subtitle_streams[vid]
                    )
                    results["scenes_transcribed"] += 1
                    if from_subs:
                        results["from_subtitles"] += 1
                    else:
                        used_ai = True
                except Exception as e:
                    logger.exception(f"Error transcribing scene {scene.id}")
                    results["errors"].append({"scene_id": str(scene.id), "error": str(e)})
                finally:
                    job.result = results
                    job.progress = (i + 1) / total if total > 0 else 1.0

            await session.commit()
    finally:
        if used_ai:
            unload_model()

    return results


async def process_scene_transcription(
    session: AsyncSession, scene: Scene, subtitle_stream: int | None
) -> bool:
    """Transcribe a single scene, preferring soft subtitles over AI.

    Returns True if transcript came from subtitles, False if from AI.
    """
    encoded_path = scene.video.encoded_path
    if not encoded_path:
        raise ValueError(f"Video {scene.video_id} has no encoded file")

    path = Path(encoded_path)
    if not path.exists():
        raise FileNotFoundError(f"Encoded video not found: {path}")

    from_subtitles = False

    # Try soft subtitles first
    if subtitle_stream is not None:
        text = await extract_subtitles(path, scene.start_time, scene.end_time, subtitle_stream)
        if text:
            scene.transcript = text
            from_subtitles = True
            logger.debug(f"Scene {scene.id}: used soft subtitles")

    # Fall back to AI transcription
    if not from_subtitles:
        try:
            audio_bytes = await extract_audio_bytes(path, scene.start_time, scene.end_time)
            transcript = await transcribe_audio(audio_bytes)
            scene.transcript = transcript if transcript else None
        except Exception as e:
            logger.warning(f"Transcription failed for scene {scene.id}: {e}")
            scene.transcript = None

    scene.processing_status = "transcribed"
    await session.flush()
    return from_subtitles
