import json
import logging
import time
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

import aiofiles
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.schemas import (
    DeleteRequest,
    DeleteResponse,
    HealthResponse,
    JobListResponse,
    JobRequest,
    JobResponse,
    JobStatusResponse,
    QueryItem,
    SceneDetailResponse,
    SceneListResponse,
    SceneResponse,
    SearchResult,
    SearchSegment,
    SmartSearchResponse,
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
from src.jobs.queue import JobQueue
from src.jobs.transcribe import transcribe_scenes
from src.services.search import search_scenes
from src.services.transcript import segment_transcript
from src.services.video import extract_clip, get_video_metadata

logger = logging.getLogger(__name__)

settings = get_settings()

router = APIRouter()


def _get_job_queue() -> JobQueue:
    if job_queue_module.job_queue is None:
        raise RuntimeError("Job queue not initialized")
    return job_queue_module.job_queue


@router.get("/health", response_model=HealthResponse)
async def health_check(session: Annotated[AsyncSession, Depends(get_session)]):
    try:
        await session.execute(select(1))
        db_status = "ok"
    except Exception:
        db_status = "error"

    queued = (
        await session.execute(select(func.count(Job.id)).where(Job.status == "queued"))
    ).scalar() or 0

    return HealthResponse(
        status="ok",
        database=db_status,
        jobs_queued=queued,
    )


@router.post("/jobs", response_model=JobResponse)
async def create_job(request: JobRequest):
    handlers = {
        "ingest": (
            ingest_videos,
            {"video_id": request.video_id, "force_reprocess": request.force_reprocess},
        ),
        "transcribe": (
            transcribe_scenes,
            {"batch_size": request.batch_size, "video_id": request.video_id},
        ),
        "caption": (
            caption_scenes,
            {"batch_size": request.batch_size, "video_id": request.video_id},
        ),
        "embed": (
            embed_keyframes,
            {"batch_size": request.batch_size, "video_id": request.video_id},
        ),
    }

    handler, kwargs = handlers[request.type]
    job = await _get_job_queue().enqueue(request.type, handler, **kwargs)
    return JobResponse(job_id=str(job.id), status=job.status, type=job.type)


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    job = await _get_job_queue().get(job_id)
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
    job, was_cancelled = await _get_job_queue().cancel(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if not was_cancelled:
        raise HTTPException(
            status_code=409,
            detail=f"Job cannot be cancelled (status: {job.status})",
        )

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


@router.post("/search", response_model=SmartSearchResponse)
async def search(
    session: Annotated[AsyncSession, Depends(get_session)],
    queries: Annotated[str, Form()],
    segment: Annotated[bool, Form()] = False,
    unique_scenes: Annotated[bool, Form()] = False,
    limit: Annotated[int, Form()] = 5,
    threshold: Annotated[float, Form()] = 0.2,
    images: Annotated[list[UploadFile], File()] = [],
):
    start_time = time.time()

    # Parse and validate queries
    try:
        raw_queries = json.loads(queries)
        query_items = [QueryItem(**q) for q in raw_queries]
    except (json.JSONDecodeError, Exception) as e:
        raise HTTPException(status_code=400, detail=f"Invalid queries JSON: {e}")

    if not query_items:
        raise HTTPException(status_code=400, detail="At least one query item is required")

    image_count = sum(1 for q in query_items if q.type == "image")
    if image_count != len(images):
        raise HTTPException(
            status_code=400,
            detail=f"Expected {image_count} image files, got {len(images)}",
        )

    # Validate text items have text
    for q in query_items:
        if q.type == "text" and not q.text:
            raise HTTPException(status_code=400, detail="Text query items require a text field")

    # Read image files into bytes, map to image items in order
    image_bytes_list: list[bytes] = []
    for img_file in images:
        image_bytes_list.append(await img_file.read())

    # Build resolved query list maintaining document order
    resolved: list[tuple[str, str | bytes]] = []  # (type, data)
    image_idx = 0
    for q in query_items:
        if q.type == "text":
            resolved.append(("text", q.text))
        else:
            resolved.append(("image", image_bytes_list[image_idx]))
            image_idx += 1

    # If segmenting, expand text items into sentences
    if segment:
        expanded: list[tuple[str, str | bytes]] = []
        for qtype, data in resolved:
            if qtype == "text":
                sentences = segment_transcript(data)
                for sentence in sentences:
                    expanded.append(("text", sentence))
            else:
                expanded.append(("image", data))
        resolved = expanded

    # Separate text and image queries (preserving indices)
    text_queries = [(i, data) for i, (qtype, data) in enumerate(resolved) if qtype == "text"]
    image_queries = [(i, data) for i, (qtype, data) in enumerate(resolved) if qtype == "image"]

    segments_out: list[SearchSegment] = [None] * len(resolved)  # type: ignore[list-item]

    if not unique_scenes or not segment:
        # Non-unique: search each query independently
        for idx, (qtype, data) in enumerate(resolved):
            results, _ = await search_scenes(
                session,
                query=data,
                query_type=qtype,
                limit=limit,
                threshold=threshold,
            )
            label = data if qtype == "text" else f"[Image {sum(1 for j, _ in image_queries if j <= idx)}]"
            segments_out[idx] = SearchSegment(
                segment_index=idx,
                text=label if isinstance(label, str) else "[Image]",
                query_type=qtype,
                suggestions=[
                    SearchResult(**r, thumbnail_url=f"/scenes/{r['scene_id']}/thumbnail")
                    for r in results
                ],
            )
    else:
        # Unique mode for text queries
        if text_queries:
            candidates_per = limit * 3
            segment_candidates: list[list[dict]] = []

            for _, data in text_queries:
                results, _ = await search_scenes(
                    session,
                    query=data,
                    query_type="text",
                    limit=candidates_per,
                    threshold=threshold,
                )
                segment_candidates.append(results)

            # Assign each scene to its best-matching text segment
            scene_best: dict[str, tuple[int, float, dict]] = {}
            for local_idx, candidates in enumerate(segment_candidates):
                for scene in candidates:
                    sid = scene["scene_id"]
                    score = scene["similarity_score"]
                    if sid not in scene_best or score > scene_best[sid][1]:
                        scene_best[sid] = (local_idx, score, scene)

            # Group by segment
            grouped: dict[int, list[dict]] = {i: [] for i in range(len(text_queries))}
            for sid, (local_idx, score, scene) in scene_best.items():
                grouped[local_idx].append(scene)

            # Build text segments
            for local_idx, (global_idx, data) in enumerate(text_queries):
                scenes = grouped[local_idx]
                scenes.sort(key=lambda s: s["similarity_score"], reverse=True)
                scenes = scenes[:limit]
                segments_out[global_idx] = SearchSegment(
                    segment_index=global_idx,
                    text=data,
                    query_type="text",
                    suggestions=[
                        SearchResult(**s, thumbnail_url=f"/scenes/{s['scene_id']}/thumbnail")
                        for s in scenes
                    ],
                )

        # Collect all used scene IDs from text results for image dedup
        used_ids: list[str] = []
        for seg in segments_out:
            if seg is not None:
                used_ids.extend(s.scene_id for s in seg.suggestions)

        # Image queries with exclusion
        img_counter = 0
        for global_idx, data in image_queries:
            img_counter += 1
            results, _ = await search_scenes(
                session,
                query=data,
                query_type="image",
                limit=limit,
                threshold=threshold,
                exclude_scene_ids=used_ids or None,
            )
            segments_out[global_idx] = SearchSegment(
                segment_index=global_idx,
                text=f"[Image {img_counter}]" if len(image_queries) > 1 else "[Image]",
                query_type="image",
                suggestions=[
                    SearchResult(**r, thumbnail_url=f"/scenes/{r['scene_id']}/thumbnail")
                    for r in results
                ],
            )
            # Add image results to used_ids for subsequent images
            used_ids.extend(r["scene_id"] for r in results)

    query_time_ms = (time.time() - start_time) * 1000

    return SmartSearchResponse(
        segments=[s for s in segments_out if s is not None],
        query_time_ms=query_time_ms,
        segmented=segment,
        unique_mode=unique_scenes and segment,
    )


@router.get("/scenes/{scene_id}", response_model=SceneDetailResponse)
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

    return SceneDetailResponse(
        id=str(scene.id),
        video_id=str(scene.video_id),
        video_filename=video_filename,
        scene_index=scene.scene_index,
        start_time=scene.start_time,
        end_time=scene.end_time,
        duration=scene.duration,
        caption=scene.caption,
        processing_status=scene.processing_status,
        transcript=scene.transcript,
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

    return FileResponse(path, media_type="image/webp")


@router.get("/scenes/{scene_id}/download")
async def download_scene(
    scene_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
    background_tasks: BackgroundTasks,
):
    stmt = (
        select(Scene.start_time, Scene.end_time, Scene.scene_index, Video.encoded_path, Video.id)
        .join(Video)
        .where(Scene.id == scene_id)
    )
    result = await session.execute(stmt)
    row = result.first()

    if not row:
        raise HTTPException(status_code=404, detail="Scene not found")

    start_time, end_time, scene_index, encoded_path, video_id = row
    if not encoded_path:
        raise HTTPException(status_code=404, detail="Encoded video not available")

    path = Path(encoded_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Encoded video file not found")

    filename = f"{video_id}_{scene_index:04d}.webm"
    clip_path = settings.output_path / "clips" / filename
    await extract_clip(path, start_time, end_time, output=clip_path)
    background_tasks.add_task(clip_path.unlink, missing_ok=True)

    return FileResponse(
        clip_path,
        media_type="video/webm",
        filename=filename,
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
async def upload_video(
    file: UploadFile,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    ext = Path(file.filename).suffix.lower()
    if ext not in (".mp4", ".m4v", ".mov", ".avi", ".mkv", ".webm"):
        raise HTTPException(status_code=400, detail="Unsupported video format")

    settings.input_path.mkdir(parents=True, exist_ok=True)

    disk_name = f"{uuid4()}{ext}"
    dest_path = settings.input_path / disk_name

    try:
        async with aiofiles.open(dest_path, "wb") as f:
            while chunk := await file.read(1024 * 1024):
                await f.write(chunk)
    except Exception:
        if dest_path.exists():
            dest_path.unlink()
        raise

    metadata = await get_video_metadata(dest_path)

    video = Video(
        path=str(dest_path),
        filename=file.filename,
        duration_seconds=metadata["duration"],
        frame_rate=metadata["frame_rate"],
        resolution=metadata["resolution"],
        status="pending",
    )
    session.add(video)
    await session.commit()
    await session.refresh(video)

    return {"id": str(video.id), "filename": file.filename}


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
                processing_status=scene.processing_status,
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

    return FileResponse(path, media_type="image/webp")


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

            if video.encoded_path:
                Path(video.encoded_path).unlink(missing_ok=True)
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

    stmt = (
        stmt.order_by(Video.created_at.desc(), Scene.scene_index.asc()).limit(limit).offset(offset)
    )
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
                processing_status=scene.processing_status,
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
    jobs = await _get_job_queue().list_jobs(status=status)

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
        await session.execute(select(func.count(Job.id)).where(Job.status == "queued"))
    ).scalar() or 0

    jobs_running = (
        await session.execute(select(func.count(Job.id)).where(Job.status == "running"))
    ).scalar() or 0

    return StatsResponse(
        total_videos=video_count,
        total_scenes=scene_count,
        scenes_pending=pending_count,
        scenes_complete=complete_count,
        jobs_queued=jobs_queued,
        jobs_running=jobs_running,
    )


