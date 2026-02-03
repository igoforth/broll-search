import logging
from pathlib import Path
from uuid import UUID

from sqlalchemy import select

from src.config import get_settings
from src.db.models import Scene
from src.db.session import async_session_factory
from src.jobs.queue import JobHandle
from src.services.embedding import batch_get_image_embeddings

logger = logging.getLogger(__name__)
settings = get_settings()

_EMBED_BATCH = 16


async def embed_keyframes(
    job: JobHandle,
    batch_size: int | None = None,
    video_id: str | None = None,
) -> dict:
    results = {"scenes_embedded": 0, "total": 0, "errors": []}

    async with async_session_factory() as session:
        stmt = select(Scene.id).where(
            ~Scene.processing_tags.contains(["image"]),
            Scene.keyframe_path.isnot(None),
        )
        if video_id:
            stmt = stmt.where(Scene.video_id == UUID(video_id))
        if batch_size:
            stmt = stmt.limit(batch_size)

        result = await session.execute(stmt)
        scene_ids = list(result.scalars().all())

    total = len(scene_ids)
    results["total"] = total
    job.result = results
    processed = 0

    for i in range(0, len(scene_ids), _EMBED_BATCH):
        job.check_cancelled()
        batch_ids = scene_ids[i : i + _EMBED_BATCH]

        async with async_session_factory() as session:
            stmt = select(Scene).where(Scene.id.in_(batch_ids))
            result = await session.execute(stmt)
            batch = list(result.scalars().all())

            valid_scenes: list[Scene] = []
            valid_paths: list[Path] = []

            for scene in batch:
                try:
                    if not scene.keyframe_path:
                        raise ValueError(f"Scene {scene.id} has no keyframe path")
                    path = Path(scene.keyframe_path)
                    if not path.exists():
                        raise FileNotFoundError(f"Keyframe not found: {path}")
                    valid_scenes.append(scene)
                    valid_paths.append(path)
                except Exception as e:
                    logger.exception(f"Error embedding scene {scene.id}")
                    results["errors"].append(
                        {"scene_id": str(scene.id), "error": str(e)}
                    )

            if valid_paths:
                try:
                    embeddings = await batch_get_image_embeddings(valid_paths)
                    for scene, emb in zip(valid_scenes, embeddings):
                        scene.image_embedding = emb
                        scene.processing_tags = scene.processing_tags + ["image"]
                        results["scenes_embedded"] += 1
                except Exception as e:
                    for scene in valid_scenes:
                        logger.exception(f"Error embedding scene {scene.id}")
                        results["errors"].append(
                            {"scene_id": str(scene.id), "error": str(e)}
                        )

            await session.commit()

        processed += len(batch_ids)
        job.result = results
        job.progress = processed / total if total > 0 else 1.0

    return results
