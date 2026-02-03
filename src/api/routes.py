import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

import aiofiles
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from sqlalchemy import or_, func, select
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
    VideoFiltersResponse,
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
from src.jobs.queue import JobEventBus, JobQueue
from src.jobs.transcribe import transcribe_scenes
from src.services.captioning import visualize_queries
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


def _get_event_bus() -> JobEventBus:
    if job_queue_module.job_event_bus is None:
        raise RuntimeError("Job event bus not initialized")
    return job_queue_module.job_event_bus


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


def _serialize_job_event(event) -> str:
    return json.dumps({
        "job_id": event.job_id,
        "type": event.type,
        "status": event.status,
        "progress": event.progress,
        "result": event.result,
        "error": event.error,
        "started_at": event.started_at,
        "completed_at": event.completed_at,
    })


_SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


@router.get("/jobs/events")
async def stream_all_job_events(request: Request):
    """SSE stream of all job state changes."""
    bus = _get_event_bus()
    sub_id, queue = bus.subscribe(job_id=None)

    async def generate():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield f"event: job_update\ndata: {_serialize_job_event(event)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            bus.unsubscribe(sub_id)

    return StreamingResponse(generate(), media_type="text/event-stream", headers=_SSE_HEADERS)


@router.get("/jobs/{job_id}/events")
async def stream_job_events(job_id: str, request: Request):
    """SSE stream for a specific job."""
    job = await _get_job_queue().get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    bus = _get_event_bus()
    sub_id, queue = bus.subscribe(job_id=job_id)

    initial = json.dumps({
        "job_id": str(job.id),
        "type": job.type,
        "status": job.status,
        "progress": job.progress,
        "result": job.result,
        "error": job.error,
        "started_at": job.started_at.isoformat() + "Z" if job.started_at else None,
        "completed_at": job.completed_at.isoformat() + "Z" if job.completed_at else None,
    })

    async def generate():
        try:
            yield f"event: job_update\ndata: {initial}\n\n"

            if job.status in ("completed", "failed", "cancelled"):
                return

            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield f"event: job_update\ndata: {_serialize_job_event(event)}\n\n"
                    if event.status in ("completed", "failed", "cancelled"):
                        break
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            bus.unsubscribe(sub_id)

    return StreamingResponse(generate(), media_type="text/event-stream", headers=_SSE_HEADERS)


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
    visualize: Annotated[bool, Form()] = False,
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

    # Visual query rewriting: AI plans per-column search queries for each text segment
    visual_map: dict[int, dict[str, str]] = {}  # index -> {reasoning, transcript_query, caption_query, image_query}
    if visualize:
        text_indices = [i for i, (qtype, _) in enumerate(resolved) if qtype == "text"]
        text_segments = [data for qtype, data in resolved if qtype == "text"]
        if text_segments:
            full_script = " ".join(text_segments)
            vis_results = await visualize_queries(full_script, text_segments)
            for idx, vis in zip(text_indices, vis_results):
                visual_map[idx] = vis

    # Separate text and image queries (preserving indices)
    text_queries = [(i, data) for i, (qtype, data) in enumerate(resolved) if qtype == "text"]
    image_queries = [(i, data) for i, (qtype, data) in enumerate(resolved) if qtype == "image"]

    segments_out: list[SearchSegment] = [None] * len(resolved)  # type: ignore[list-item]

    if not unique_scenes or not segment:
        # Non-unique: search each query independently
        for idx, (qtype, data) in enumerate(resolved):
            vis = visual_map.get(idx)
            results, _ = await search_scenes(
                session,
                query=data,
                query_type=qtype,
                limit=limit,
                threshold=threshold,
                column_queries=vis if vis else None,
            )
            if qtype == "text":
                label = data
            else:
                label = f"[Image {sum(1 for j, _ in image_queries if j <= idx)}]"
            segments_out[idx] = SearchSegment(
                segment_index=idx,
                text=label if isinstance(label, str) else "[Image]",
                query_type=qtype,
                visual_query=vis["image_query"] if vis else None,
                visual_reasoning=vis["reasoning"] if vis and vis["reasoning"] else None,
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

            for global_idx, data in text_queries:
                vis = visual_map.get(global_idx)
                results, _ = await search_scenes(
                    session,
                    query=data,
                    query_type="text",
                    limit=candidates_per,
                    threshold=threshold,
                    column_queries=vis if vis else None,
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
                vis = visual_map.get(global_idx)
                segments_out[global_idx] = SearchSegment(
                    segment_index=global_idx,
                    text=data,
                    query_type="text",
                    visual_query=vis["image_query"] if vis else None,
                    visual_reasoning=vis["reasoning"] if vis and vis["reasoning"] else None,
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
        visualized=visualize and bool(visual_map),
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
        processing_tags=scene.processing_tags,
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
        select(Scene.start_time, Scene.end_time, Scene.scene_index, Video.path, Video.id)
        .join(Video)
        .where(Scene.id == scene_id)
    )
    result = await session.execute(stmt)
    row = result.first()

    if not row:
        raise HTTPException(status_code=404, detail="Scene not found")

    start_time, end_time, scene_index, video_path, video_id = row
    if not video_path:
        raise HTTPException(status_code=404, detail="Video file not available")

    path = Path(video_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Video file not found")

    filename = f"{video_id}_{scene_index:04d}.mp4"
    clip_path = settings.output_path / "clips" / filename
    await extract_clip(path, start_time, end_time, output=clip_path)
    background_tasks.add_task(clip_path.unlink, missing_ok=True)

    return FileResponse(
        clip_path,
        media_type="video/mp4",
        filename=filename,
    )


@router.get("/videos/filters", response_model=VideoFiltersResponse)
async def get_video_filters(
    session: Annotated[AsyncSession, Depends(get_session)],
):
    genres = (await session.execute(
        select(Video.genre).where(Video.genre.isnot(None)).distinct().order_by(Video.genre)
    )).scalars().all()
    years = (await session.execute(
        select(Video.year).where(Video.year.isnot(None)).distinct().order_by(Video.year.desc())
    )).scalars().all()
    show_names = (await session.execute(
        select(Video.show_name).where(Video.show_name.isnot(None)).distinct().order_by(Video.show_name)
    )).scalars().all()

    return VideoFiltersResponse(
        statuses=["pending", "processing", "completed", "failed"],
        genres=list(genres),
        years=list(years),
        show_names=list(show_names),
    )


@router.get("/videos", response_model=VideoListResponse)
async def list_videos(
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: int = Query(24, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: str | None = None,
    genre: str | None = None,
    year: int | None = None,
    show_name: str | None = None,
    search: str | None = None,
):
    # Build filter conditions
    filters = []
    if status:
        filters.append(Video.status == status)
    if genre:
        filters.append(Video.genre == genre)
    if year:
        filters.append(Video.year == year)
    if show_name:
        filters.append(Video.show_name == show_name)
    if search:
        pattern = f"%{search}%"
        filters.append(or_(
            Video.title.ilike(pattern),
            Video.filename.ilike(pattern),
        ))

    # Get total count with filters
    count_stmt = select(func.count(Video.id))
    for f in filters:
        count_stmt = count_stmt.where(f)
    total = (await session.execute(count_stmt)).scalar() or 0

    # Get paginated videos with scene counts
    stmt = (
        select(Video, func.count(Scene.id).label("scene_count"))
        .outerjoin(Scene)
        .group_by(Video.id)
    )
    for f in filters:
        stmt = stmt.where(f)
    stmt = stmt.order_by(Video.created_at.desc()).limit(limit).offset(offset)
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
                title=video.title,
                year=video.year,
                genre=video.genre,
                description=video.description,
                show_name=video.show_name,
                season_number=video.season_number,
                episode_number=video.episode_number,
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
        title=metadata.get("title"),
        year=metadata.get("year"),
        genre=metadata.get("genre"),
        description=metadata.get("description"),
        show_name=metadata.get("show_name"),
        season_number=metadata.get("season_number"),
        episode_number=metadata.get("episode_number"),
        status="pending",
    )
    session.add(video)
    await session.commit()
    await session.refresh(video)

    return {"id": str(video.id), "filename": file.filename}


ALLOWED_VIDEO_EXTS = {".mp4", ".m4v", ".mov", ".avi", ".mkv", ".webm"}


async def _assemble_chunks(chunk_dir: Path, total_chunks: int, dest_path: Path) -> None:
    async with aiofiles.open(dest_path, "wb") as out:
        for i in range(total_chunks):
            chunk_path = chunk_dir / f"{i:06d}"
            async with aiofiles.open(chunk_path, "rb") as inp:
                while block := await inp.read(1024 * 1024):
                    await out.write(block)


@router.post("/videos/upload/chunk")
async def upload_chunk(
    chunk: UploadFile,
    upload_id: Annotated[str, Form()],
    chunk_index: Annotated[int, Form()],
    total_chunks: Annotated[int, Form()],
    filename: Annotated[str, Form()],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    try:
        UUID(upload_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid upload_id")

    if total_chunks < 1 or chunk_index < 0 or chunk_index >= total_chunks:
        raise HTTPException(status_code=400, detail="Invalid chunk_index or total_chunks")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTS:
        raise HTTPException(status_code=400, detail="Unsupported video format")

    chunk_dir = settings.output_path / "_chunks" / upload_id
    chunk_dir.mkdir(parents=True, exist_ok=True)
    chunk_path = chunk_dir / f"{chunk_index:06d}"

    try:
        async with aiofiles.open(chunk_path, "wb") as f:
            while block := await chunk.read(1024 * 1024):
                await f.write(block)
    except Exception:
        chunk_path.unlink(missing_ok=True)
        raise

    if chunk_index < total_chunks - 1:
        received = sum(1 for _ in chunk_dir.iterdir())
        return {"status": "accepted", "chunks_received": received}

    missing = [i for i in range(total_chunks) if not (chunk_dir / f"{i:06d}").exists()]
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing chunks: {missing}")

    settings.input_path.mkdir(parents=True, exist_ok=True)
    disk_name = f"{uuid4()}{ext}"
    dest_path = settings.input_path / disk_name

    import shutil

    try:
        await _assemble_chunks(chunk_dir, total_chunks, dest_path)
        shutil.rmtree(chunk_dir, ignore_errors=True)
    except Exception:
        dest_path.unlink(missing_ok=True)
        shutil.rmtree(chunk_dir, ignore_errors=True)
        raise

    metadata = await get_video_metadata(dest_path)

    video = Video(
        path=str(dest_path),
        filename=filename,
        duration_seconds=metadata["duration"],
        frame_rate=metadata["frame_rate"],
        resolution=metadata["resolution"],
        title=metadata.get("title"),
        year=metadata.get("year"),
        genre=metadata.get("genre"),
        description=metadata.get("description"),
        show_name=metadata.get("show_name"),
        season_number=metadata.get("season_number"),
        episode_number=metadata.get("episode_number"),
        status="pending",
    )
    session.add(video)
    await session.commit()
    await session.refresh(video)

    return {"id": str(video.id), "filename": filename}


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
        title=video.title,
        year=video.year,
        genre=video.genre,
        description=video.description,
        show_name=video.show_name,
        season_number=video.season_number,
        episode_number=video.episode_number,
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
                processing_tags=scene.processing_tags,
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
    tags: str | None = Query(None, alias="processing_tags"),
    search: str | None = None,
    min_duration: float | None = Query(None, ge=0),
    max_duration: float | None = Query(None, ge=0),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    stmt = select(Scene, Video.filename).join(Video)

    if video_id:
        stmt = stmt.where(Scene.video_id == video_id)
    if tags:
        tag_list = [t.strip() for t in tags.split(",") if t.strip()]
        if tag_list:
            stmt = stmt.where(Scene.processing_tags.contains(tag_list))
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(or_(
            Scene.caption.ilike(pattern),
            Scene.transcript.ilike(pattern),
        ))
    duration_expr = Scene.end_time - Scene.start_time
    if min_duration is not None:
        stmt = stmt.where(duration_expr >= min_duration)
    if max_duration is not None:
        stmt = stmt.where(duration_expr <= max_duration)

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
                processing_tags=scene.processing_tags,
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

    searchable_count = (
        await session.execute(
            select(func.count(Scene.id)).where(
                or_(
                    Scene.transcript_embedding.isnot(None),
                    Scene.caption_embedding.isnot(None),
                    Scene.image_embedding.isnot(None),
                )
            )
        )
    ).scalar() or 0

    unprocessed_count = (
        await session.execute(
            select(func.count(Scene.id)).where(Scene.processing_tags == [])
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
        scenes_searchable=searchable_count,
        scenes_unprocessed=unprocessed_count,
        jobs_queued=jobs_queued,
        jobs_running=jobs_running,
    )


