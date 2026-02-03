import asyncio
import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.config import get_settings
from src.db.models import Scene, Video
from src.db.session import async_session_factory
from src.jobs.queue import JobHandle
from src.services.scene_detect import detect_scenes
from src.services.video import extract_keyframe, get_video_metadata

logger = logging.getLogger(__name__)
settings = get_settings()


async def ingest_videos(
    job: JobHandle,
    video_id: str | None = None,
    force_reprocess: bool = False,
) -> dict:
    async with async_session_factory() as session:
        stmt = select(Video).options(selectinload(Video.scenes))

        if video_id:
            stmt = stmt.where(Video.id == UUID(video_id))
        elif force_reprocess:
            stmt = stmt.where(Video.status.in_(["pending", "completed", "failed"]))
        else:
            stmt = stmt.where(Video.status == "pending")

        result = await session.execute(stmt)
        videos = list(result.scalars())

    total = len(videos)
    results = {"videos_processed": 0, "total": total, "scenes_created": 0, "errors": []}
    job.result = results

    async with async_session_factory() as session:
        for idx, video in enumerate(videos):
            job.check_cancelled()
            video = await session.merge(video)
            try:
                scene_count = await process_video(session, video, force_reprocess)
                if scene_count is not None:
                    results["videos_processed"] += 1
                    results["scenes_created"] += scene_count
            except Exception:
                logger.exception(f"Error processing {video.filename}")
                results["errors"].append({"path": video.path, "error": str(video.error_message)})

            job.result = results
            job.progress = (idx + 1) / total if total > 0 else 1.0

    return results


async def process_video(
    session: AsyncSession,
    video: Video,
    force_reprocess: bool = False,
) -> int | None:
    video_path = Path(video.path)

    if not force_reprocess and video.status == "completed":
        logger.info(f"Skipping already processed video: {video.filename}")
        return None

    if force_reprocess and video.scenes:
        for scene in video.scenes:
            if scene.keyframe_path:
                Path(scene.keyframe_path).unlink(missing_ok=True)
            await session.delete(scene)
        await session.flush()

    video.status = "processing"
    await session.flush()

    try:
        if not video.duration_seconds:
            metadata = await get_video_metadata(video_path)
            video.duration_seconds = metadata["duration"]
            video.frame_rate = metadata["frame_rate"]
            video.resolution = metadata["resolution"]
            video.title = metadata.get("title")
            video.year = metadata.get("year")
            video.genre = metadata.get("genre")
            video.description = metadata.get("description")
            video.show_name = metadata.get("show_name")
            video.season_number = metadata.get("season_number")
            video.episode_number = metadata.get("episode_number")

        scene_boundaries = await detect_scenes(video_path)

        # Extract keyframes concurrently (single-frame seeks, lightweight)
        keyframes = await asyncio.gather(
            *(
                extract_keyframe(video_path, start, end, video.id, idx)
                for idx, (start, end) in enumerate(scene_boundaries)
            )
        )

        for idx, (start, end) in enumerate(scene_boundaries):
            scene = Scene(
                video_id=video.id,
                scene_index=idx,
                start_time=start,
                end_time=end,
                keyframe_path=str(keyframes[idx]) if keyframes[idx] else None,
            )
            session.add(scene)

        video.status = "completed"
        await session.commit()
        return len(scene_boundaries)

    except Exception as e:
        video.status = "failed"
        video.error_message = str(e)
        await session.commit()
        raise
