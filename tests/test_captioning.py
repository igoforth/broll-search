"""Tests for the captioning service."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import httpx

from src.services.captioning import (
    generate_caption,
    _get_media_type,
    _get_openai_client,
    MOLMO_PROMPT,
    MOLMO_PROMPT_WITH_AUDIO,
)


class TestGetMediaType:
    """Tests for _get_media_type function."""

    def test_mp4_extension(self):
        """Test MP4 file returns video/mp4."""
        assert _get_media_type(Path("video.mp4")) == "video/mp4"

    def test_m4v_extension(self):
        """Test M4V file returns video/mp4."""
        assert _get_media_type(Path("video.m4v")) == "video/mp4"

    def test_webm_extension(self):
        """Test WebM file returns video/webm."""
        assert _get_media_type(Path("video.webm")) == "video/webm"

    def test_mov_extension(self):
        """Test MOV file returns video/quicktime."""
        assert _get_media_type(Path("video.mov")) == "video/quicktime"

    def test_uppercase_extension(self):
        """Test uppercase extension is handled correctly."""
        assert _get_media_type(Path("VIDEO.MP4")) == "video/mp4"
        assert _get_media_type(Path("VIDEO.MOV")) == "video/quicktime"

    def test_unknown_extension_defaults_to_mp4(self):
        """Test unknown extension defaults to video/mp4."""
        assert _get_media_type(Path("video.avi")) == "video/mp4"
        assert _get_media_type(Path("video.mkv")) == "video/mp4"
        assert _get_media_type(Path("video.unknown")) == "video/mp4"

    def test_no_extension(self):
        """Test file without extension defaults to video/mp4."""
        assert _get_media_type(Path("videofile")) == "video/mp4"

    def test_double_extension(self):
        """Test file with multiple dots uses last extension."""
        assert _get_media_type(Path("video.backup.mp4")) == "video/mp4"
        assert _get_media_type(Path("video.mp4.mov")) == "video/quicktime"


class TestGetOpenAIClient:
    """Tests for _get_openai_client function."""

    @pytest.fixture(autouse=True)
    def reset_client_cache(self):
        """Reset the global client cache before each test."""
        import src.services.captioning as cap

        cap._openai_client = None
        yield

    def test_client_creation(self, mock_settings):
        """Test that client is created with correct configuration."""
        with patch("src.services.captioning.settings", mock_settings):
            with patch("src.services.captioning.AsyncOpenAI") as mock_openai:
                mock_client = MagicMock()
                mock_openai.return_value = mock_client

                client = _get_openai_client()

                mock_openai.assert_called_once_with(
                    base_url="https://openrouter.ai/api/v1",
                    api_key=mock_settings.openrouter_api_key,
                )
                assert client is mock_client

    def test_client_caching(self, mock_settings):
        """Test that client is cached on subsequent calls."""
        with patch("src.services.captioning.settings", mock_settings):
            with patch("src.services.captioning.AsyncOpenAI") as mock_openai:
                mock_client = MagicMock()
                mock_openai.return_value = mock_client

                client1 = _get_openai_client()
                client2 = _get_openai_client()

                assert client1 is client2
                mock_openai.assert_called_once()


class TestGenerateCaption:
    """Tests for generate_caption function."""

    @pytest.fixture(autouse=True)
    def reset_client_cache(self):
        """Reset the global client cache before each test."""
        import src.services.captioning as cap

        cap._openai_client = None
        yield

    @pytest.mark.asyncio
    async def test_caption_without_transcript(
        self, tmp_path, mock_settings, mock_httpx_response, mock_openai_completion
    ):
        """Test caption generation without transcript."""
        video_path = tmp_path / "test.mp4"
        video_path.write_bytes(b"fake video content")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("httpx.AsyncClient") as mock_http,
            patch("src.services.captioning._get_openai_client") as mock_get_client,
        ):
            # Setup HTTP mock
            mock_client = AsyncMock()
            mock_client.post = AsyncMock(return_value=mock_httpx_response)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=None)

            # Setup OpenAI mock
            mock_openai = AsyncMock()
            mock_openai.chat.completions.create = AsyncMock(
                return_value=mock_openai_completion
            )
            mock_get_client.return_value = mock_openai

            caption = await generate_caption(video_path)

            # Should return tags
            assert "person" in caption or "walking" in caption or "park" in caption

            # Verify Molmo prompt was used (without transcript)
            call_args = mock_client.post.call_args
            json_body = call_args.kwargs["json"]
            user_content = json_body["messages"][0]["content"]
            assert any(c.get("text") == MOLMO_PROMPT for c in user_content if "text" in c)

    @pytest.mark.asyncio
    async def test_caption_with_transcript(
        self, tmp_path, mock_settings, mock_httpx_response, mock_openai_completion
    ):
        """Test caption generation with transcript."""
        video_path = tmp_path / "test.mp4"
        video_path.write_bytes(b"fake video content")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("httpx.AsyncClient") as mock_http,
            patch("src.services.captioning._get_openai_client") as mock_get_client,
        ):
            mock_client = AsyncMock()
            mock_client.post = AsyncMock(return_value=mock_httpx_response)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=None)

            mock_openai = AsyncMock()
            mock_openai.chat.completions.create = AsyncMock(
                return_value=mock_openai_completion
            )
            mock_get_client.return_value = mock_openai

            caption = await generate_caption(video_path, transcript="Hello world")

            # Verify transcript was included in prompt
            call_args = mock_client.post.call_args
            json_body = call_args.kwargs["json"]
            user_content = json_body["messages"][0]["content"]
            text_content = next(c["text"] for c in user_content if "text" in c)
            assert "Hello world" in text_content

    @pytest.mark.asyncio
    async def test_caption_api_error(self, tmp_path, mock_settings):
        """Test caption generation when API returns error."""
        video_path = tmp_path / "test.mp4"
        video_path.write_bytes(b"fake video content")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("httpx.AsyncClient") as mock_http,
        ):
            mock_client = AsyncMock()
            mock_response = MagicMock()
            mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
                "API Error", request=MagicMock(), response=MagicMock()
            )
            mock_client.post = AsyncMock(return_value=mock_response)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=None)

            with pytest.raises(httpx.HTTPStatusError):
                await generate_caption(video_path)

    @pytest.mark.asyncio
    async def test_caption_json_parse_error(
        self, tmp_path, mock_settings, mock_httpx_response
    ):
        """Test caption generation when tag extraction returns invalid JSON."""
        video_path = tmp_path / "test.mp4"
        video_path.write_bytes(b"fake video content")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("httpx.AsyncClient") as mock_http,
            patch("src.services.captioning._get_openai_client") as mock_get_client,
        ):
            mock_client = AsyncMock()
            mock_client.post = AsyncMock(return_value=mock_httpx_response)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=None)

            # Return invalid JSON from tag extraction
            mock_completion = MagicMock()
            mock_completion.choices = [
                MagicMock(message=MagicMock(content="not valid json"))
            ]

            mock_openai = AsyncMock()
            mock_openai.chat.completions.create = AsyncMock(return_value=mock_completion)
            mock_get_client.return_value = mock_openai

            caption = await generate_caption(video_path)

            # Should return empty string on JSON parse failure
            assert caption == ""

    @pytest.mark.asyncio
    async def test_caption_empty_tags(self, tmp_path, mock_settings, mock_httpx_response):
        """Test caption generation when tag extraction returns empty tags."""
        video_path = tmp_path / "test.mp4"
        video_path.write_bytes(b"fake video content")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("httpx.AsyncClient") as mock_http,
            patch("src.services.captioning._get_openai_client") as mock_get_client,
        ):
            mock_client = AsyncMock()
            mock_client.post = AsyncMock(return_value=mock_httpx_response)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=None)

            mock_completion = MagicMock()
            mock_completion.choices = [
                MagicMock(message=MagicMock(content='{"tags": []}'))
            ]

            mock_openai = AsyncMock()
            mock_openai.chat.completions.create = AsyncMock(return_value=mock_completion)
            mock_get_client.return_value = mock_openai

            caption = await generate_caption(video_path)

            # Should return empty string for empty tags
            assert caption == ""

    @pytest.mark.asyncio
    async def test_caption_tags_truncated_to_15(
        self, tmp_path, mock_settings, mock_httpx_response
    ):
        """Test that tags are truncated to maximum 15."""
        video_path = tmp_path / "test.mp4"
        video_path.write_bytes(b"fake video content")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("httpx.AsyncClient") as mock_http,
            patch("src.services.captioning._get_openai_client") as mock_get_client,
        ):
            mock_client = AsyncMock()
            mock_client.post = AsyncMock(return_value=mock_httpx_response)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=None)

            # Return 20 tags
            tags = [f"tag{i}" for i in range(20)]
            mock_completion = MagicMock()
            mock_completion.choices = [
                MagicMock(message=MagicMock(content=json.dumps({"tags": tags})))
            ]

            mock_openai = AsyncMock()
            mock_openai.chat.completions.create = AsyncMock(return_value=mock_completion)
            mock_get_client.return_value = mock_openai

            caption = await generate_caption(video_path)

            # Should have exactly 15 tags
            result_tags = caption.split(", ")
            assert len(result_tags) == 15

    @pytest.mark.asyncio
    async def test_caption_tags_lowercased(
        self, tmp_path, mock_settings, mock_httpx_response
    ):
        """Test that tags are converted to lowercase."""
        video_path = tmp_path / "test.mp4"
        video_path.write_bytes(b"fake video content")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("httpx.AsyncClient") as mock_http,
            patch("src.services.captioning._get_openai_client") as mock_get_client,
        ):
            mock_client = AsyncMock()
            mock_client.post = AsyncMock(return_value=mock_httpx_response)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=None)

            mock_completion = MagicMock()
            mock_completion.choices = [
                MagicMock(
                    message=MagicMock(
                        content='{"tags": ["UPPERCASE", "MixedCase", "lowercase"]}'
                    )
                )
            ]

            mock_openai = AsyncMock()
            mock_openai.chat.completions.create = AsyncMock(return_value=mock_completion)
            mock_get_client.return_value = mock_openai

            caption = await generate_caption(video_path)

            assert "uppercase" in caption
            assert "mixedcase" in caption
            assert "lowercase" in caption
            assert "UPPERCASE" not in caption


class TestCaptioningEdgeCases:
    """Edge cases and unconventional scenarios."""

    @pytest.fixture(autouse=True)
    def reset_client_cache(self):
        """Reset the global client cache before each test."""
        import src.services.captioning as cap

        cap._openai_client = None
        yield

    @pytest.mark.asyncio
    async def test_nonexistent_video_file(self, tmp_path, mock_settings):
        """Test caption generation with non-existent file."""
        video_path = tmp_path / "nonexistent.mp4"

        with patch("src.services.captioning.settings", mock_settings):
            with pytest.raises(FileNotFoundError):
                await generate_caption(video_path)

    @pytest.mark.asyncio
    async def test_empty_video_file(
        self, tmp_path, mock_settings, mock_httpx_response, mock_openai_completion
    ):
        """Test caption generation with empty file."""
        video_path = tmp_path / "empty.mp4"
        video_path.write_bytes(b"")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("httpx.AsyncClient") as mock_http,
            patch("src.services.captioning._get_openai_client") as mock_get_client,
        ):
            mock_client = AsyncMock()
            mock_client.post = AsyncMock(return_value=mock_httpx_response)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=None)

            mock_openai = AsyncMock()
            mock_openai.chat.completions.create = AsyncMock(
                return_value=mock_openai_completion
            )
            mock_get_client.return_value = mock_openai

            # Should still attempt to process (API will handle invalid data)
            caption = await generate_caption(video_path)
            assert isinstance(caption, str)

    @pytest.mark.asyncio
    async def test_transcript_with_special_characters(
        self, tmp_path, mock_settings, mock_httpx_response, mock_openai_completion
    ):
        """Test caption generation with special characters in transcript."""
        video_path = tmp_path / "test.mp4"
        video_path.write_bytes(b"fake video content")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("httpx.AsyncClient") as mock_http,
            patch("src.services.captioning._get_openai_client") as mock_get_client,
        ):
            mock_client = AsyncMock()
            mock_client.post = AsyncMock(return_value=mock_httpx_response)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=None)

            mock_openai = AsyncMock()
            mock_openai.chat.completions.create = AsyncMock(
                return_value=mock_openai_completion
            )
            mock_get_client.return_value = mock_openai

            # Transcript with special chars, newlines, quotes
            transcript = 'Hello "world"\n\tTest <script>alert("xss")</script>'
            caption = await generate_caption(video_path, transcript=transcript)

            assert isinstance(caption, str)

    @pytest.mark.asyncio
    async def test_very_long_transcript(
        self, tmp_path, mock_settings, mock_httpx_response, mock_openai_completion
    ):
        """Test caption generation with very long transcript."""
        video_path = tmp_path / "test.mp4"
        video_path.write_bytes(b"fake video content")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("httpx.AsyncClient") as mock_http,
            patch("src.services.captioning._get_openai_client") as mock_get_client,
        ):
            mock_client = AsyncMock()
            mock_client.post = AsyncMock(return_value=mock_httpx_response)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=None)

            mock_openai = AsyncMock()
            mock_openai.chat.completions.create = AsyncMock(
                return_value=mock_openai_completion
            )
            mock_get_client.return_value = mock_openai

            # Very long transcript
            transcript = "word " * 10000
            caption = await generate_caption(video_path, transcript=transcript)

            assert isinstance(caption, str)

    @pytest.mark.asyncio
    async def test_tags_with_commas(
        self, tmp_path, mock_settings, mock_httpx_response
    ):
        """Test handling tags that contain commas."""
        video_path = tmp_path / "test.mp4"
        video_path.write_bytes(b"fake video content")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("httpx.AsyncClient") as mock_http,
            patch("src.services.captioning._get_openai_client") as mock_get_client,
        ):
            mock_client = AsyncMock()
            mock_client.post = AsyncMock(return_value=mock_httpx_response)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=None)

            # Tags with commas
            mock_completion = MagicMock()
            mock_completion.choices = [
                MagicMock(
                    message=MagicMock(
                        content='{"tags": ["hello, world", "one, two, three"]}'
                    )
                )
            ]

            mock_openai = AsyncMock()
            mock_openai.chat.completions.create = AsyncMock(return_value=mock_completion)
            mock_get_client.return_value = mock_openai

            caption = await generate_caption(video_path)

            # Tags with internal commas will result in more items when split
            assert "hello" in caption.lower()

    @pytest.mark.asyncio
    async def test_unicode_tags(
        self, tmp_path, mock_settings, mock_httpx_response
    ):
        """Test handling unicode characters in tags."""
        video_path = tmp_path / "test.mp4"
        video_path.write_bytes(b"fake video content")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("httpx.AsyncClient") as mock_http,
            patch("src.services.captioning._get_openai_client") as mock_get_client,
        ):
            mock_client = AsyncMock()
            mock_client.post = AsyncMock(return_value=mock_httpx_response)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=None)

            mock_completion = MagicMock()
            mock_completion.choices = [
                MagicMock(
                    message=MagicMock(
                        content='{"tags": ["\u4e2d\u6587", "\U0001f600 emoji", "caf\u00e9"]}'
                    )
                )
            ]

            mock_openai = AsyncMock()
            mock_openai.chat.completions.create = AsyncMock(return_value=mock_completion)
            mock_get_client.return_value = mock_openai

            caption = await generate_caption(video_path)

            assert "\u4e2d\u6587" in caption  # Chinese characters
            assert "caf\u00e9" in caption

    @pytest.mark.asyncio
    async def test_malformed_json_with_tags_key(
        self, tmp_path, mock_settings, mock_httpx_response
    ):
        """Test handling JSON that has tags but wrong format."""
        video_path = tmp_path / "test.mp4"
        video_path.write_bytes(b"fake video content")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("httpx.AsyncClient") as mock_http,
            patch("src.services.captioning._get_openai_client") as mock_get_client,
        ):
            mock_client = AsyncMock()
            mock_client.post = AsyncMock(return_value=mock_httpx_response)
            mock_http.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_http.return_value.__aexit__ = AsyncMock(return_value=None)

            # Tags is a string instead of array
            mock_completion = MagicMock()
            mock_completion.choices = [
                MagicMock(message=MagicMock(content='{"tags": "not an array"}'))
            ]

            mock_openai = AsyncMock()
            mock_openai.chat.completions.create = AsyncMock(return_value=mock_completion)
            mock_get_client.return_value = mock_openai

            caption = await generate_caption(video_path)

            # Should handle gracefully
            assert isinstance(caption, str)
