import time
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.schemas import (
    CaptionRequest,
    EmbedRequest,
    HealthResponse,
    IngestRequest,
    JobResponse,
    JobStatusResponse,
    SceneResponse,
    SearchRequest,
    SearchResponse,
    SearchResult,
    VideoResponse,
)
from src.db.models import Scene, Video
from src.db.session import get_session
from src.jobs import queue as job_queue_module
from src.jobs.caption import caption_scenes
from src.jobs.embed import embed_keyframes
from src.jobs.ingest import ingest_videos
from src.services.search import search_scenes

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check(session: Annotated[AsyncSession, Depends(get_session)]):
    try:
        await session.execute(select(1))
        db_status = "ok"
    except Exception:
        db_status = "error"

    queued = sum(1 for j in job_queue_module.job_queue.jobs.values() if j.status.value == "queued")

    return HealthResponse(
        status="ok",
        database=db_status,
        jobs_queued=queued,
    )


@router.post("/jobs/ingest", response_model=JobResponse)
async def start_ingest(request: IngestRequest):
    job = await job_queue_module.job_queue.enqueue(
        "ingest",
        ingest_videos,
        filename_pattern=request.filename_pattern,
        force_reprocess=request.force_reprocess,
    )
    return JobResponse(job_id=job.id, status=job.status.value, type=job.type)


@router.post("/jobs/caption", response_model=JobResponse)
async def start_caption(request: CaptionRequest):
    job = await job_queue_module.job_queue.enqueue(
        "caption",
        caption_scenes,
        batch_size=request.batch_size,
        video_id=request.video_id,
    )
    return JobResponse(job_id=job.id, status=job.status.value, type=job.type)


@router.post("/jobs/embed", response_model=JobResponse)
async def start_embed(request: EmbedRequest):
    job = await job_queue_module.job_queue.enqueue(
        "embed",
        embed_keyframes,
        batch_size=request.batch_size,
        video_id=request.video_id,
    )
    return JobResponse(job_id=job.id, status=job.status.value, type=job.type)


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    job = job_queue_module.job_queue.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobStatusResponse(
        job_id=job.id,
        type=job.type,
        status=job.status.value,
        progress=job.progress,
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

    results = await search_scenes(
        session,
        query=query,
        query_type=request.query_type,
        limit=request.limit,
        threshold=request.threshold,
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
        total=len(results),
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


@router.get("/videos", response_model=list[VideoResponse])
async def list_videos(
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: int = 50,
    offset: int = 0,
):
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

    return [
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
    ]
