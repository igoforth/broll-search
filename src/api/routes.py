import logging
import time
from pathlib import Path
from typing import Annotated
from uuid import UUID

import aiofiles
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

# from sqlalchemy import delete as sql_delete
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.schemas import (
    BrollSegment,
    BrollSuggestionRequest,
    BrollSuggestionResponse,
    DeleteRequest,
    DeleteResponse,
    HealthResponse,
    JobListResponse,
    JobRequest,
    JobResponse,
    JobStatusResponse,
    SceneListResponse,
    SceneResponse,
    SearchRequest,
    SearchResponse,
    SearchResult,
    StatsResponse,
    VideoDetailResponse,
    VideoListResponse,
    VideoResponse,
)
from src.config import get_settings
from src.db.models import Job, Scene, Video
from src.db.session import get_session
from src.jobs import queue as job_queue_module
from src.jobs.caption import caption_scenes
from src.jobs.embed import embed_keyframes
from src.jobs.ingest import ingest_videos
from src.jobs.transcribe import transcribe_scenes
from src.services.search import search_scenes
from src.services.transcript import segment_transcript

logger = logging.getLogger(__name__)

settings = get_settings()

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check(session: Annotated[AsyncSession, Depends(get_session)]):
    try:
        await session.execute(select(1))
        db_status = "ok"
    except Exception:
        db_status = "error"

    queued = (
        await session.execute(
            select(func.count(Job.id)).where(Job.status == "queued")
        )
    ).scalar() or 0

    return HealthResponse(
        status="ok",
        database=db_status,
        jobs_queued=queued,
    )


@router.post("/jobs", response_model=JobResponse)
async def create_job(request: JobRequest):
    handlers = {
        "ingest": (ingest_videos, {"filename_pattern": request.filename_pattern, "force_reprocess": request.force_reprocess}),
        "transcribe": (transcribe_scenes, {"batch_size": request.batch_size, "video_id": request.video_id}),
        "caption": (caption_scenes, {"batch_size": request.batch_size, "video_id": request.video_id}),
        "embed": (embed_keyframes, {"batch_size": request.batch_size, "video_id": request.video_id}),
    }

    handler, kwargs = handlers[request.type]
    job = await job_queue_module.job_queue.enqueue(request.type, handler, **kwargs)
    return JobResponse(job_id=str(job.id), status=job.status, type=job.type)


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    job = await job_queue_module.job_queue.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobStatusResponse(
        job_id=str(job.id),
        type=job.type,
        status=job.status,
        progress=job.progress,
        result=job.result,
        started_at=job.started_at,
        completed_at=job.completed_at,
        error=job.error,
    )


@router.delete("/jobs/{job_id}", response_model=JobStatusResponse)
async def cancel_job(job_id: str):
    job = await job_queue_module.job_queue.cancel(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobStatusResponse(
        job_id=str(job.id),
        type=job.type,
        status=job.status,
        progress=job.progress,
        result=job.result,
        started_at=job.started_at,
        completed_at=job.completed_at,
        error=job.error,
    )


@router.post("/search", response_model=SearchResponse)
async def search(
    request: SearchRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    start_time = time.time()

    if request.query_type == "text":
        if not request.query:
            raise HTTPException(status_code=400, detail="query is required for text search")
        query = request.query
    else:
        if not request.image_base64:
            raise HTTPException(
                status_code=400, detail="image_base64 is required for image search"
            )
        query = request.image_base64

    results, total = await search_scenes(
        session,
        query=query,
        query_type=request.query_type,
        limit=request.limit,
        offset=request.offset,
        threshold=request.threshold,
        exclude_scene_ids=request.exclude_scene_ids or None,
    )

    query_time_ms = (time.time() - start_time) * 1000

    return SearchResponse(
        results=[
            SearchResult(
                **r,
                thumbnail_url=f"/scenes/{r['scene_id']}/thumbnail",
            )
            for r in results
        ],
        total=total,
        query_time_ms=query_time_ms,
    )


@router.get("/scenes/{scene_id}", response_model=SceneResponse)
async def get_scene(
    scene_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    stmt = select(Scene, Video.filename).join(Video).where(Scene.id == scene_id)
    result = await session.execute(stmt)
    row = result.first()

    if not row:
        raise HTTPException(status_code=404, detail="Scene not found")

    scene, video_filename = row

    return SceneResponse(
        id=str(scene.id),
        video_id=str(scene.video_id),
        video_filename=video_filename,
        scene_index=scene.scene_index,
        start_time=scene.start_time,
        end_time=scene.end_time,
        duration=scene.duration,
        caption=scene.caption,
        thumbnail_url=f"/scenes/{scene.id}/thumbnail",
        download_url=f"/scenes/{scene.id}/download",
    )


@router.get("/scenes/{scene_id}/thumbnail")
async def get_scene_thumbnail(
    scene_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    stmt = select(Scene.keyframe_path).where(Scene.id == scene_id)
    result = await session.execute(stmt)
    keyframe_path = result.scalar_one_or_none()

    if not keyframe_path:
        raise HTTPException(status_code=404, detail="Scene or thumbnail not found")

    path = Path(keyframe_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Thumbnail file not found")

    return FileResponse(path, media_type="image/jpeg")


@router.get("/scenes/{scene_id}/download")
async def download_scene(
    scene_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    stmt = select(Scene.scene_path).where(Scene.id == scene_id)
    result = await session.execute(stmt)
    scene_path = result.scalar_one_or_none()

    if not scene_path:
        raise HTTPException(status_code=404, detail="Scene or clip not found")

    path = Path(scene_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Scene file not found")

    return FileResponse(
        path,
        media_type="video/mp4",
        filename=path.name,
    )


@router.get("/videos", response_model=VideoListResponse)
async def list_videos(
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: int = Query(24, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    # Get total count
    count_stmt = select(func.count(Video.id))
    total = (await session.execute(count_stmt)).scalar() or 0

    # Get paginated videos with scene counts
    stmt = (
        select(Video, func.count(Scene.id).label("scene_count"))
        .outerjoin(Scene)
        .group_by(Video.id)
        .order_by(Video.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    result = await session.execute(stmt)
    rows = result.all()

    return VideoListResponse(
        videos=[
            VideoResponse(
                id=str(video.id),
                path=video.path,
                filename=video.filename,
                duration_seconds=video.duration_seconds,
                frame_rate=video.frame_rate,
                resolution=video.resolution,
                status=video.status,
                scene_count=scene_count,
                created_at=video.created_at,
            )
            for video, scene_count in rows
        ],
        total=total,
    )


@router.post("/videos/upload")
async def upload_video(file: UploadFile):
    logger.info(f"Upload started: filename={file.filename}, content_type={file.content_type}")

    if not file.filename:
        logger.warning("Upload rejected: no filename")
        raise HTTPException(status_code=400, detail="No filename provided")

    if not file.filename.lower().endswith((".mp4", ".m4v", ".mov", ".avi", ".mkv", ".webm")):
        logger.warning(f"Upload rejected: unsupported format for {file.filename}")
        raise HTTPException(status_code=400, detail="Unsupported video format")

    settings.input_path.mkdir(parents=True, exist_ok=True)

    dest_path = settings.input_path / file.filename
    if dest_path.exists():
        logger.warning(f"Upload rejected: file already exists at {dest_path}")
        raise HTTPException(status_code=409, detail="File already exists")

    logger.info(f"Writing upload to {dest_path}")
    bytes_written = 0
    chunk_count = 0

    try:
        async with aiofiles.open(dest_path, "wb") as f:
            logger.debug("File opened for writing")
            while True:
                logger.debug(f"Reading chunk {chunk_count + 1}...")
                try:
                    chunk = await file.read(1024 * 1024)
                except Exception as e:
                    logger.error(f"Error reading chunk {chunk_count + 1}: {e}", exc_info=True)
                    raise

                if not chunk:
                    logger.debug("No more chunks to read")
                    break

                chunk_count += 1
                bytes_written += len(chunk)
                logger.debug(f"Writing chunk {chunk_count}: {len(chunk)} bytes (total: {bytes_written})")

                try:
                    await f.write(chunk)
                except Exception as e:
                    logger.error(f"Error writing chunk {chunk_count}: {e}", exc_info=True)
                    raise

        logger.info(f"File write complete: {bytes_written} bytes in {chunk_count} chunks")
    except Exception as e:
        logger.error(f"Upload failed during write: {e}", exc_info=True)
        if dest_path.exists():
            dest_path.unlink()
            logger.info(f"Cleaned up partial file: {dest_path}")
        raise

    response = {"filename": file.filename, "path": str(dest_path)}
    logger.info(f"Upload successful, returning response: {response}")
    return response


@router.get("/videos/{video_id}", response_model=VideoDetailResponse)
async def get_video(
    video_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    stmt = select(Video).options(selectinload(Video.scenes)).where(Video.id == video_id)
    result = await session.execute(stmt)
    video = result.scalar_one_or_none()

    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    return VideoDetailResponse(
        id=str(video.id),
        path=video.path,
        filename=video.filename,
        duration_seconds=video.duration_seconds,
        frame_rate=video.frame_rate,
        resolution=video.resolution,
        status=video.status,
        error_message=video.error_message,
        created_at=video.created_at,
        scenes=[
            SceneResponse(
                id=str(scene.id),
                video_id=str(scene.video_id),
                video_filename=video.filename,
                scene_index=scene.scene_index,
                start_time=scene.start_time,
                end_time=scene.end_time,
                duration=scene.duration,
                caption=scene.caption,
                thumbnail_url=f"/scenes/{scene.id}/thumbnail",
                download_url=f"/scenes/{scene.id}/download",
            )
            for scene in sorted(video.scenes, key=lambda s: s.scene_index)
        ],
    )


@router.get("/videos/{video_id}/thumbnail")
async def get_video_thumbnail(
    video_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Return the first scene's keyframe as the video thumbnail."""
    stmt = (
        select(Scene.keyframe_path)
        .where(Scene.video_id == video_id)
        .order_by(Scene.scene_index)
        .limit(1)
    )
    result = await session.execute(stmt)
    keyframe_path = result.scalar_one_or_none()

    if not keyframe_path:
        raise HTTPException(status_code=404, detail="No thumbnail available for this video")

    path = Path(keyframe_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Thumbnail file not found")

    return FileResponse(path, media_type="image/jpeg")


@router.delete("/videos", response_model=DeleteResponse)
async def delete_videos(
    request: DeleteRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    deleted = 0
    errors: list[str] = []

    for video_id_str in request.ids:
        try:
            video_id = UUID(video_id_str)
            stmt = select(Video).options(selectinload(Video.scenes)).where(Video.id == video_id)
            result = await session.execute(stmt)
            video = result.scalar_one_or_none()

            if not video:
                errors.append(f"{video_id_str}: not found")
                continue

            for scene in video.scenes:
                if scene.keyframe_path:
                    Path(scene.keyframe_path).unlink(missing_ok=True)
                if scene.scene_clip_path:
                    Path(scene.scene_clip_path).unlink(missing_ok=True)
                if scene.scene_path:
                    Path(scene.scene_path).unlink(missing_ok=True)

            video_path = Path(video.path)
            if video_path.exists():
                video_path.unlink()

            await session.delete(video)
            deleted += 1
        except ValueError:
            errors.append(f"{video_id_str}: invalid UUID")
        except Exception as e:
            errors.append(f"{video_id_str}: {str(e)}")

    await session.commit()

    return DeleteResponse(deleted=deleted, failed=len(errors), errors=errors)


@router.get("/scenes", response_model=SceneListResponse)
async def list_scenes(
    session: Annotated[AsyncSession, Depends(get_session)],
    video_id: UUID | None = None,
    status: str | None = Query(None, alias="processing_status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    stmt = select(Scene, Video.filename).join(Video)

    if video_id:
        stmt = stmt.where(Scene.video_id == video_id)
    if status:
        stmt = stmt.where(Scene.processing_status == status)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await session.execute(count_stmt)).scalar() or 0

    stmt = stmt.order_by(Video.created_at.desc(), Scene.scene_index.asc()).limit(limit).offset(offset)
    result = await session.execute(stmt)
    rows = result.all()

    return SceneListResponse(
        scenes=[
            SceneResponse(
                id=str(scene.id),
                video_id=str(scene.video_id),
                video_filename=video_filename,
                scene_index=scene.scene_index,
                start_time=scene.start_time,
                end_time=scene.end_time,
                duration=scene.duration,
                caption=scene.caption,
                thumbnail_url=f"/scenes/{scene.id}/thumbnail",
                download_url=f"/scenes/{scene.id}/download",
            )
            for scene, video_filename in rows
        ],
        total=total,
    )


@router.delete("/scenes", response_model=DeleteResponse)
async def delete_scenes(
    request: DeleteRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    deleted = 0
    errors: list[str] = []

    for scene_id_str in request.ids:
        try:
            scene_id = UUID(scene_id_str)
            stmt = select(Scene).where(Scene.id == scene_id)
            result = await session.execute(stmt)
            scene = result.scalar_one_or_none()

            if not scene:
                errors.append(f"{scene_id_str}: not found")
                continue

            if scene.keyframe_path:
                Path(scene.keyframe_path).unlink(missing_ok=True)
            if scene.scene_clip_path:
                Path(scene.scene_clip_path).unlink(missing_ok=True)
            if scene.scene_path:
                Path(scene.scene_path).unlink(missing_ok=True)

            await session.delete(scene)
            deleted += 1
        except ValueError:
            errors.append(f"{scene_id_str}: invalid UUID")
        except Exception as e:
            errors.append(f"{scene_id_str}: {str(e)}")

    await session.commit()

    return DeleteResponse(deleted=deleted, failed=len(errors), errors=errors)


@router.get("/jobs", response_model=JobListResponse)
async def list_jobs(
    status: str | None = None,
):
    jobs = await job_queue_module.job_queue.list_jobs(status=status)

    return JobListResponse(
        jobs=[
            JobStatusResponse(
                job_id=str(job.id),
                type=job.type,
                status=job.status,
                progress=job.progress,
                result=job.result,
                started_at=job.started_at,
                completed_at=job.completed_at,
                error=job.error,
            )
            for job in jobs
        ],
        total=len(jobs),
    )


@router.get("/stats", response_model=StatsResponse)
async def get_stats(
    session: Annotated[AsyncSession, Depends(get_session)],
):
    video_count = (await session.execute(select(func.count(Video.id)))).scalar() or 0
    scene_count = (await session.execute(select(func.count(Scene.id)))).scalar() or 0

    pending_count = (
        await session.execute(
            select(func.count(Scene.id)).where(Scene.processing_status == "pending")
        )
    ).scalar() or 0

    complete_count = (
        await session.execute(
            select(func.count(Scene.id)).where(Scene.processing_status == "complete")
        )
    ).scalar() or 0

    jobs_queued = (
        await session.execute(
            select(func.count(Job.id)).where(Job.status == "queued")
        )
    ).scalar() or 0

    jobs_running = (
        await session.execute(
            select(func.count(Job.id)).where(Job.status == "running")
        )
    ).scalar() or 0

    return StatsResponse(
        total_videos=video_count,
        total_scenes=scene_count,
        scenes_pending=pending_count,
        scenes_complete=complete_count,
        jobs_queued=jobs_queued,
        jobs_running=jobs_running,
    )


@router.post("/suggest-broll", response_model=BrollSuggestionResponse)
async def suggest_broll(
    request: BrollSuggestionRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    start_time = time.time()

    segments = segment_transcript(request.transcript)

    if not request.unique_scenes:
        # Standard mode: each segment gets independent results
        results: list[BrollSegment] = []
        for idx, segment_text in enumerate(segments):
            search_results, _ = await search_scenes(
                session,
                query=segment_text,
                query_type="text",
                limit=request.suggestions_per_segment,
                threshold=request.threshold,
            )
            results.append(
                BrollSegment(
                    segment_index=idx,
                    text=segment_text,
                    suggestions=[
                        SearchResult(
                            **r,
                            thumbnail_url=f"/scenes/{r['scene_id']}/thumbnail",
                        )
                        for r in search_results
                    ],
                )
            )
    else:
        # Unique mode: assign each scene to its highest-scoring segment
        # Step 1: Search all segments, fetch extra candidates for assignment
        candidates_per_segment = request.suggestions_per_segment * 3
        segment_candidates: list[list[dict]] = []

        for segment_text in segments:
            search_results, _ = await search_scenes(
                session,
                query=segment_text,
                query_type="text",
                limit=candidates_per_segment,
                threshold=request.threshold,
            )
            segment_candidates.append(search_results)

        # Step 2: For each scene, find its best segment (highest similarity)
        # scene_id -> (best_segment_idx, best_score, scene_data)
        scene_best_segment: dict[str, tuple[int, float, dict]] = {}

        for seg_idx, candidates in enumerate(segment_candidates):
            for scene in candidates:
                scene_id = scene["scene_id"]
                score = scene["similarity_score"]
                if scene_id not in scene_best_segment:
                    scene_best_segment[scene_id] = (seg_idx, score, scene)
                elif score > scene_best_segment[scene_id][1]:
                    scene_best_segment[scene_id] = (seg_idx, score, scene)

        # Step 3: Group scenes by their assigned segment
        segment_scenes: dict[int, list[dict]] = {i: [] for i in range(len(segments))}
        for scene_id, (seg_idx, score, scene) in scene_best_segment.items():
            segment_scenes[seg_idx].append(scene)

        # Step 4: Sort each segment's scenes by similarity and limit
        results = []
        for idx, segment_text in enumerate(segments):
            scenes = segment_scenes[idx]
            scenes.sort(key=lambda s: s["similarity_score"], reverse=True)
            scenes = scenes[: request.suggestions_per_segment]

            results.append(
                BrollSegment(
                    segment_index=idx,
                    text=segment_text,
                    suggestions=[
                        SearchResult(
                            **s,
                            thumbnail_url=f"/scenes/{s['scene_id']}/thumbnail",
                        )
                        for s in scenes
                    ],
                )
            )

    processing_time_ms = (time.time() - start_time) * 1000

    return BrollSuggestionResponse(
        segments=results,
        processing_time_ms=processing_time_ms,
        unique_mode=request.unique_scenes,
    )
