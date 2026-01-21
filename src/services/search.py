import base64
from typing import Literal
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Scene, Video
from src.services.embedding import get_image_embedding_from_bytes, get_text_embedding


async def search_scenes(
    session: AsyncSession,
    query: str | bytes,
    query_type: Literal["text", "image"],
    limit: int = 20,
    threshold: float = 0.5,
) -> list[dict]:
    if query_type == "text":
        embedding = await get_text_embedding(query)
    else:
        if isinstance(query, str):
            query = base64.b64decode(query)
        embedding = await get_image_embedding_from_bytes(query)

    embedding_str = "[" + ",".join(map(str, embedding)) + "]"

    if query_type == "text":
        sql = text("""
            SELECT
                s.id,
                s.video_id,
                v.filename as video_filename,
                s.start_time,
                s.end_time,
                s.end_time - s.start_time as duration,
                s.caption,
                GREATEST(
                    1 - (s.caption_embedding <=> CAST(:embedding AS vector)),
                    1 - (s.siglip_embedding <=> CAST(:embedding AS vector))
                ) as similarity
            FROM scenes s
            JOIN videos v ON s.video_id = v.id
            WHERE s.processing_status = 'complete'
                AND (
                    1 - (s.caption_embedding <=> CAST(:embedding AS vector)) > :threshold
                    OR 1 - (s.siglip_embedding <=> CAST(:embedding AS vector)) > :threshold
                )
            ORDER BY similarity DESC
            LIMIT :limit
        """)
    else:
        sql = text("""
            SELECT
                s.id,
                s.video_id,
                v.filename as video_filename,
                s.start_time,
                s.end_time,
                s.end_time - s.start_time as duration,
                s.caption,
                1 - (s.siglip_embedding <=> CAST(:embedding AS vector)) as similarity
            FROM scenes s
            JOIN videos v ON s.video_id = v.id
            WHERE s.processing_status = 'complete'
                AND 1 - (s.siglip_embedding <=> CAST(:embedding AS vector)) > :threshold
            ORDER BY similarity DESC
            LIMIT :limit
        """)

    result = await session.execute(
        sql,
        {"embedding": embedding_str, "threshold": threshold, "limit": limit},
    )

    rows = result.fetchall()
    return [
        {
            "scene_id": str(row.id),
            "video_id": str(row.video_id),
            "video_filename": row.video_filename,
            "start_time": row.start_time,
            "end_time": row.end_time,
            "duration": row.duration,
            "caption": row.caption,
            "similarity_score": float(row.similarity),
        }
        for row in rows
    ]
