import asyncio
import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from src.db.models import Scene
from src.db.session import async_session_factory
from src.jobs.queue import JobCancelledError, JobHandle
from src.services.embedding import get_text_embedding
from src.services.transcription import transcribe_audio, unload_model
from src.services.video import (
    extract_audio_bytes,
    extract_subtitles,
    find_subtitle_stream,
)

logger = logging.getLogger(__name__)

# Audio extractions to buffer ahead of GPU inference
_PREFETCH = 3


async def transcribe_scenes(
    job: JobHandle,
    batch_size: int | None = None,
    video_id: str | None = None,
) -> dict:
    """Transcribe scenes with pipelined audio extraction and GPU inference.

    Soft subtitles are preferred and handled inline by the producer.
    Scenes requiring AI transcription go through a producer/consumer
    pipeline so ffmpeg I/O overlaps with Voxtral inference.
    """
    results = {"scenes_transcribed": 0, "from_subtitles": 0, "total": 0, "errors": []}
    used_ai = False

    try:
        async with async_session_factory() as session:
            session.expire_on_commit = False
            stmt = (
                select(Scene)
                .options(joinedload(Scene.video))
                .where(~Scene.processing_tags.contains(["transcript"]))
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

            if not scenes:
                return results

            # Cache subtitle stream index per video
            subtitle_streams: dict[UUID, int | None] = {}

            # Shared progress counter updated by both coroutines
            completed = 0

            # Pipeline queue: (scene, audio_bytes) items, None as sentinel
            audio_queue: asyncio.Queue[tuple[Scene, bytes] | None] = asyncio.Queue(
                maxsize=_PREFETCH
            )

            def _update_progress():
                nonlocal completed
                completed += 1
                job.result = results
                job.progress = completed / total if total > 0 else 1.0

            async def _resolve_subtitle_stream(scene: Scene) -> int | None:
                vid = scene.video_id
                if vid not in subtitle_streams:
                    video_path = scene.video.path
                    if video_path and Path(video_path).exists():
                        subtitle_streams[vid] = await find_subtitle_stream(
                            Path(video_path)
                        )
                    else:
                        subtitle_streams[vid] = None
                return subtitle_streams[vid]

            async def producer():
                """Handle subtitle scenes inline; extract audio for AI scenes."""
                for scene in scenes:
                    job.check_cancelled()
                    try:
                        sub_stream = await _resolve_subtitle_stream(scene)

                        video_path = scene.video.path
                        if not video_path:
                            raise ValueError(
                                f"Video {scene.video_id} has no video file path"
                            )
                        path = Path(video_path)
                        if not path.exists():
                            raise FileNotFoundError(
                                f"Video file not found: {path}"
                            )

                        # Fast path: soft subtitles
                        if sub_stream is not None:
                            text = await extract_subtitles(
                                path, scene.start_time, scene.end_time, sub_stream
                            )
                            if text:
                                scene.transcript = text
                                scene.transcript_embedding = await get_text_embedding(text)
                                scene.processing_tags = scene.processing_tags + ["transcript"]
                                await session.commit()
                                results["scenes_transcribed"] += 1
                                results["from_subtitles"] += 1
                                _update_progress()
                                continue

                        # Slow path: extract audio for AI transcription
                        audio_bytes = await extract_audio_bytes(
                            path, scene.start_time, scene.end_time
                        )
                        await audio_queue.put((scene, audio_bytes))

                    except JobCancelledError:
                        raise
                    except Exception as e:
                        logger.exception(f"Error preparing scene {scene.id}")
                        results["errors"].append(
                            {"scene_id": str(scene.id), "error": str(e)}
                        )
                        _update_progress()

                # Signal consumer to stop
                await audio_queue.put(None)

            async def consumer():
                """Transcribe queued audio with Voxtral (GPU-bound)."""
                nonlocal used_ai
                while True:
                    item = await audio_queue.get()
                    if item is None:
                        break

                    scene, audio_bytes = item
                    try:
                        job.check_cancelled()
                        transcript = await transcribe_audio(audio_bytes)
                        scene.transcript = transcript if transcript else None
                        if transcript:
                            scene.transcript_embedding = await get_text_embedding(transcript)
                        used_ai = True
                    except JobCancelledError:
                        raise
                    except Exception as e:
                        logger.warning(
                            f"Transcription failed for scene {scene.id}: {e}"
                        )
                        scene.transcript = None

                    scene.processing_tags = scene.processing_tags + ["transcript"]
                    await session.commit()
                    results["scenes_transcribed"] += 1
                    _update_progress()

            try:
                async with asyncio.TaskGroup() as tg:
                    tg.create_task(producer())
                    tg.create_task(consumer())
            except* JobCancelledError:
                raise JobCancelledError(f"Job {job.id} was cancelled")
    finally:
        if used_ai:
            unload_model()

    return results
