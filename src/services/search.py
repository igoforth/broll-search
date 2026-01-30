import base64
from typing import Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.services.embedding import get_image_embedding_from_bytes, get_text_embedding


async def search_scenes(
    session: AsyncSession,
    query: str | bytes,
    query_type: Literal["text", "image"],
    limit: int = 20,
    offset: int = 0,
    threshold: float = 0.5,
    exclude_scene_ids: list[str] | None = None,
) -> tuple[list[dict], int]:
    """
    Search for scenes matching a query.

    Args:
        session: Database session
        query: Text string or image bytes/base64
        query_type: "text" or "image"
        limit: Max results to return
        offset: Number of results to skip (for pagination)
        threshold: Minimum similarity score
        exclude_scene_ids: Scene IDs to exclude from results

    Returns:
        Tuple of (results list, total count matching threshold)
    """
    if query_type == "text":
        if not isinstance(query, str):
            raise TypeError("Text search requires a string query")
        embedding = await get_text_embedding(query)
    else:
        if isinstance(query, str):
            query = base64.b64decode(query)
        embedding = await get_image_embedding_from_bytes(query)

    embedding_str = "[" + ",".join(map(str, embedding)) + "]"

    # Build exclusion clause
    exclude_clause = ""
    params: dict = {
        "embedding": embedding_str,
        "threshold": threshold,
        "limit": limit,
        "offset": offset,
    }

    if exclude_scene_ids:
        exclude_clause = "AND s.id NOT IN (SELECT unnest(CAST(:exclude_ids AS uuid[])))"
        params["exclude_ids"] = exclude_scene_ids

    # Text queries search both caption and image embeddings
    if query_type == "text":
        similarity_expr = """GREATEST(
            1 - (s.caption_embedding <=> CAST(:embedding AS vector)),
            1 - (s.image_embedding <=> CAST(:embedding AS vector))
        )"""
        threshold_clause = f"""AND (
            1 - (s.caption_embedding <=> CAST(:embedding AS vector)) > :threshold
            OR 1 - (s.image_embedding <=> CAST(:embedding AS vector)) > :threshold
        )"""
    else:
        similarity_expr = "1 - (s.image_embedding <=> CAST(:embedding AS vector))"
        threshold_clause = f"AND {similarity_expr} > :threshold"

    # Main query with pagination
    sql = text(f"""
        SELECT
            s.id,
            s.video_id,
            v.filename as video_filename,
            s.start_time,
            s.end_time,
            s.end_time - s.start_time as duration,
            s.caption,
            {similarity_expr} as similarity
        FROM scenes s
        JOIN videos v ON s.video_id = v.id
        WHERE s.processing_status = 'complete'
            {exclude_clause}
            {threshold_clause}
        ORDER BY similarity DESC
        LIMIT :limit OFFSET :offset
    """)

    result = await session.execute(sql, params)
    rows = result.fetchall()

    scenes = [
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

    # Count total matching results
    count_sql = text(f"""
        SELECT COUNT(*) as total
        FROM scenes s
        JOIN videos v ON s.video_id = v.id
        WHERE s.processing_status = 'complete'
            {exclude_clause}
            {threshold_clause}
    """)

    count_result = await session.execute(count_sql, params)
    total = count_result.scalar() or 0

    return scenes, total
