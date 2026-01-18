import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import get_settings
from src.db.models import Scene, Video
from src.db.session import async_session_factory
from src.jobs.queue import Job
from src.services.scene_detect import detect_scenes
from src.services.video import extract_keyframe, extract_scene_clip, get_video_metadata

logger = logging.getLogger(__name__)
settings = get_settings()


async def ingest_videos(
    job: Job,
    filename_pattern: str = "*.mp4",
    force_reprocess: bool = False,
) -> dict:
    input_path = settings.input_path
    video_files = list(input_path.glob(filename_pattern))
    video_files.extend(input_path.glob(filename_pattern.replace(".mp4", ".MP4")))

    total = len(video_files)
    processed = 0
    results = {"videos_processed": 0, "scenes_created": 0, "errors": []}

    async with async_session_factory() as session:
        for video_path in video_files:
            try:
                scene_count = await process_video(session, video_path, force_reprocess)
                if scene_count is not None:
                    results["videos_processed"] += 1
                    results["scenes_created"] += scene_count
            except Exception as e:
                logger.exception(f"Error processing {video_path}")
                results["errors"].append({"path": str(video_path), "error": str(e)})

            processed += 1
            job.progress = processed / total if total > 0 else 1.0

    return results


async def process_video(
    session: AsyncSession,
    video_path: Path,
    force_reprocess: bool = False,
) -> int | None:
    stmt = select(Video).where(Video.path == str(video_path))
    result = await session.execute(stmt)
    existing = result.scalar_one_or_none()

    if existing and not force_reprocess:
        if existing.status == "completed":
            logger.info(f"Skipping already processed video: {video_path}")
            return None
        video = existing
    else:
        if existing:
            await session.delete(existing)
            await session.flush()

        video = Video(
            path=str(video_path),
            filename=video_path.name,
            status="processing",
        )
        session.add(video)
        await session.flush()

    try:
        metadata = await get_video_metadata(video_path)
        video.duration_seconds = metadata["duration"]
        video.frame_rate = metadata["frame_rate"]
        video.resolution = metadata["resolution"]

        scenes = await detect_scenes(video_path)
        scene_count = 0

        for idx, (start_time, end_time) in enumerate(scenes):
            scene = Scene(
                video_id=video.id,
                scene_index=idx,
                start_time=start_time,
                end_time=end_time,
                processing_status="pending",
            )

            keyframe_path = await extract_keyframe(
                video_path,
                start_time,
                end_time,
                video.id,
                idx,
            )
            scene.keyframe_path = str(keyframe_path) if keyframe_path else None

            # Extract intermediate clip for Molmo captioning
            intermediate_clip_path = await extract_scene_clip(
                video_path,
                start_time,
                end_time,
                video.id,
                idx,
                intermediate=True,
            )
            scene.scene_clip_path = str(intermediate_clip_path) if intermediate_clip_path else None

            # Extract final clip for download
            final_clip_path = await extract_scene_clip(
                video_path,
                start_time,
                end_time,
                video.id,
                idx,
                intermediate=False,
            )
            scene.scene_path = str(final_clip_path) if final_clip_path else None

            scene.processing_status = "clips_extracted"
            session.add(scene)
            scene_count += 1

        video.status = "completed"
        await session.commit()
        return scene_count

    except Exception as e:
        video.status = "failed"
        video.error_message = str(e)
        await session.commit()
        raise
