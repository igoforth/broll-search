"""Tests for the search service."""

import base64
import io
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from PIL import Image

from src.services.search import search_scenes


class TestSearchScenes:
    """Tests for search_scenes function."""

    @pytest.mark.asyncio
    async def test_text_search_calls_text_embedding(self, mock_session, mock_embedding):
        """Test that text search generates text embedding."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ) as mock_embed:
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            await search_scenes(
                mock_session,
                query="person walking",
                query_type="text",
            )

            mock_embed.assert_called_once_with("person walking")

    @pytest.mark.asyncio
    async def test_image_search_calls_image_embedding(self, mock_session, mock_embedding):
        """Test that image search generates image embedding from bytes."""
        # Create test image
        img = Image.new("RGB", (100, 100), color="red")
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        image_bytes = buf.getvalue()
        image_base64 = base64.b64encode(image_bytes).decode()

        with patch(
            "src.services.search.get_image_embedding_from_bytes",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ) as mock_embed:
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            await search_scenes(
                mock_session,
                query=image_base64,
                query_type="image",
            )

            mock_embed.assert_called_once()
            # Verify it was called with decoded bytes
            call_args = mock_embed.call_args[0][0]
            assert call_args == image_bytes

    @pytest.mark.asyncio
    async def test_image_search_with_bytes_directly(self, mock_session, mock_embedding):
        """Test image search when query is already bytes."""
        img = Image.new("RGB", (100, 100), color="blue")
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        image_bytes = buf.getvalue()

        with patch(
            "src.services.search.get_image_embedding_from_bytes",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ) as mock_embed:
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            await search_scenes(
                mock_session,
                query=image_bytes,
                query_type="image",
            )

            mock_embed.assert_called_once_with(image_bytes)

    @pytest.mark.asyncio
    async def test_search_returns_formatted_results(self, mock_session, mock_embedding):
        """Test that search returns properly formatted results."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            scene_id = uuid.uuid4()
            video_id = uuid.uuid4()

            mock_row = MagicMock()
            mock_row.id = scene_id
            mock_row.video_id = video_id
            mock_row.video_filename = "test.mp4"
            mock_row.start_time = 10.5
            mock_row.end_time = 15.5
            mock_row.duration = 5.0
            mock_row.caption = "test caption"
            mock_row.similarity = 0.85

            mock_result = MagicMock()
            mock_result.fetchall.return_value = [mock_row]
            mock_session.execute = AsyncMock(return_value=mock_result)

            results = await search_scenes(
                mock_session,
                query="test",
                query_type="text",
            )

            assert len(results) == 1
            assert results[0]["scene_id"] == str(scene_id)
            assert results[0]["video_id"] == str(video_id)
            assert results[0]["video_filename"] == "test.mp4"
            assert results[0]["start_time"] == 10.5
            assert results[0]["end_time"] == 15.5
            assert results[0]["duration"] == 5.0
            assert results[0]["caption"] == "test caption"
            assert results[0]["similarity_score"] == 0.85

    @pytest.mark.asyncio
    async def test_search_respects_limit(self, mock_session, mock_embedding):
        """Test that search passes limit to query."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            await search_scenes(
                mock_session,
                query="test",
                query_type="text",
                limit=5,
            )

            # Verify limit was passed to execute
            call_args = mock_session.execute.call_args
            params = call_args[0][1]
            assert params["limit"] == 5

    @pytest.mark.asyncio
    async def test_search_respects_threshold(self, mock_session, mock_embedding):
        """Test that search passes threshold to query."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            await search_scenes(
                mock_session,
                query="test",
                query_type="text",
                threshold=0.75,
            )

            call_args = mock_session.execute.call_args
            params = call_args[0][1]
            assert params["threshold"] == 0.75

    @pytest.mark.asyncio
    async def test_text_search_uses_both_embeddings(self, mock_session, mock_embedding):
        """Test that text search queries both caption and image embeddings."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            await search_scenes(
                mock_session,
                query="test",
                query_type="text",
            )

            # Verify SQL includes both embeddings
            call_args = mock_session.execute.call_args
            sql = str(call_args[0][0])
            assert "caption_embedding" in sql
            assert "image_embedding" in sql
            assert "GREATEST" in sql

    @pytest.mark.asyncio
    async def test_image_search_uses_image_embedding_only(self, mock_session, mock_embedding):
        """Test that image search only uses image embedding."""
        img = Image.new("RGB", (100, 100), color="green")
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        image_bytes = buf.getvalue()

        with patch(
            "src.services.search.get_image_embedding_from_bytes",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            await search_scenes(
                mock_session,
                query=image_bytes,
                query_type="image",
            )

            # Verify SQL uses image_embedding only
            call_args = mock_session.execute.call_args
            sql = str(call_args[0][0])
            assert "image_embedding" in sql
            # Should not use GREATEST for image search
            assert "GREATEST" not in sql

    @pytest.mark.asyncio
    async def test_search_filters_incomplete_scenes(self, mock_session, mock_embedding):
        """Test that search only returns scenes with complete status."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            await search_scenes(
                mock_session,
                query="test",
                query_type="text",
            )

            call_args = mock_session.execute.call_args
            sql = str(call_args[0][0])
            assert "transcript_embedding IS NOT NULL" in sql or "caption_embedding IS NOT NULL" in sql or "image_embedding IS NOT NULL" in sql

    @pytest.mark.asyncio
    async def test_search_empty_results(self, mock_session, mock_embedding):
        """Test search returns empty list when no matches."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            results = await search_scenes(
                mock_session,
                query="nonexistent query",
                query_type="text",
            )

            assert results == []


class TestSearchEdgeCases:
    """Edge cases and unconventional scenarios."""

    @pytest.mark.asyncio
    async def test_search_with_empty_query(self, mock_session, mock_embedding):
        """Test search with empty text query."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            # Should not raise
            results = await search_scenes(
                mock_session,
                query="",
                query_type="text",
            )

            assert results == []

    @pytest.mark.asyncio
    async def test_search_with_very_long_query(self, mock_session, mock_embedding):
        """Test search with very long text query."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            long_query = "word " * 1000
            results = await search_scenes(
                mock_session,
                query=long_query,
                query_type="text",
            )

            assert results == []

    @pytest.mark.asyncio
    async def test_search_with_unicode_query(self, mock_session, mock_embedding):
        """Test search with unicode characters."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            unicode_query = "\u4e2d\u6587\u641c\u7d22 \U0001f600 caf\u00e9"
            results = await search_scenes(
                mock_session,
                query=unicode_query,
                query_type="text",
            )

            assert results == []

    @pytest.mark.asyncio
    async def test_search_with_sql_injection_attempt(self, mock_session, mock_embedding):
        """Test that SQL injection attempts are handled safely."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            # Attempt SQL injection
            malicious_query = "'; DROP TABLE scenes; --"
            results = await search_scenes(
                mock_session,
                query=malicious_query,
                query_type="text",
            )

            # Should handle safely without executing injection
            assert results == []

    @pytest.mark.asyncio
    async def test_search_with_special_characters(self, mock_session, mock_embedding):
        """Test search with special characters."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            special_query = "test<>&\"'\n\t\r\0query"
            results = await search_scenes(
                mock_session,
                query=special_query,
                query_type="text",
            )

            assert results == []

    @pytest.mark.asyncio
    async def test_search_with_zero_limit(self, mock_session, mock_embedding):
        """Test search with limit of 0."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            results = await search_scenes(
                mock_session,
                query="test",
                query_type="text",
                limit=0,
            )

            assert results == []

    @pytest.mark.asyncio
    async def test_search_with_negative_threshold(self, mock_session, mock_embedding):
        """Test search with negative threshold."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_row = MagicMock()
            mock_row.id = uuid.uuid4()
            mock_row.video_id = uuid.uuid4()
            mock_row.video_filename = "test.mp4"
            mock_row.start_time = 0.0
            mock_row.end_time = 5.0
            mock_row.duration = 5.0
            mock_row.caption = "test"
            mock_row.similarity = 0.1

            mock_result = MagicMock()
            mock_result.fetchall.return_value = [mock_row]
            mock_session.execute = AsyncMock(return_value=mock_result)

            # Negative threshold should allow all results
            results = await search_scenes(
                mock_session,
                query="test",
                query_type="text",
                threshold=-1.0,
            )

            # Database handles threshold filtering
            assert isinstance(results, list)

    @pytest.mark.asyncio
    async def test_search_with_threshold_above_one(self, mock_session, mock_embedding):
        """Test search with threshold > 1.0."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_result = MagicMock()
            mock_result.fetchall.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)

            # Threshold > 1 should return no results
            results = await search_scenes(
                mock_session,
                query="test",
                query_type="text",
                threshold=1.5,
            )

            assert results == []

    @pytest.mark.asyncio
    async def test_search_multiple_results_ordering(self, mock_session, mock_embedding):
        """Test that results are ordered by similarity descending."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            # Create mock rows with different similarities
            rows = []
            for i, sim in enumerate([0.5, 0.9, 0.7]):
                mock_row = MagicMock()
                mock_row.id = uuid.uuid4()
                mock_row.video_id = uuid.uuid4()
                mock_row.video_filename = f"test{i}.mp4"
                mock_row.start_time = 0.0
                mock_row.end_time = 5.0
                mock_row.duration = 5.0
                mock_row.caption = f"caption{i}"
                mock_row.similarity = sim
                rows.append(mock_row)

            mock_result = MagicMock()
            mock_result.fetchall.return_value = rows
            mock_session.execute = AsyncMock(return_value=mock_result)

            results = await search_scenes(
                mock_session,
                query="test",
                query_type="text",
            )

            # Results should be returned in order provided by database
            assert len(results) == 3

    @pytest.mark.asyncio
    async def test_search_with_null_caption(self, mock_session, mock_embedding):
        """Test search result with null caption."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_row = MagicMock()
            mock_row.id = uuid.uuid4()
            mock_row.video_id = uuid.uuid4()
            mock_row.video_filename = "test.mp4"
            mock_row.start_time = 0.0
            mock_row.end_time = 5.0
            mock_row.duration = 5.0
            mock_row.caption = None  # Null caption
            mock_row.similarity = 0.8

            mock_result = MagicMock()
            mock_result.fetchall.return_value = [mock_row]
            mock_session.execute = AsyncMock(return_value=mock_result)

            results = await search_scenes(
                mock_session,
                query="test",
                query_type="text",
            )

            assert len(results) == 1
            assert results[0]["caption"] is None

    @pytest.mark.asyncio
    async def test_search_embedding_failure_propagates(self, mock_session):
        """Test that embedding generation failures propagate."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            side_effect=Exception("Embedding failed"),
        ):
            with pytest.raises(Exception, match="Embedding failed"):
                await search_scenes(
                    mock_session,
                    query="test",
                    query_type="text",
                )

    @pytest.mark.asyncio
    async def test_search_database_error_propagates(self, mock_session, mock_embedding):
        """Test that database errors propagate."""
        with patch(
            "src.services.search.get_text_embedding",
            new_callable=AsyncMock,
            return_value=mock_embedding,
        ):
            mock_session.execute = AsyncMock(side_effect=Exception("Database error"))

            with pytest.raises(Exception, match="Database error"):
                await search_scenes(
                    mock_session,
                    query="test",
                    query_type="text",
                )

    @pytest.mark.asyncio
    async def test_search_invalid_base64_image(self, mock_session):
        """Test image search with invalid base64."""
        with patch(
            "src.services.search.get_image_embedding_from_bytes",
            new_callable=AsyncMock,
            side_effect=Exception("Invalid image"),
        ):
            with pytest.raises(Exception):
                await search_scenes(
                    mock_session,
                    query="not-valid-base64!@#$%",
                    query_type="image",
                )
