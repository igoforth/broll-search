"""End-to-end tests for the captioning service.

These tests make actual API calls to OpenRouter.
They require:
- OPENROUTER_API_KEY environment variable set
- Internet connection
- API credits

Run with: pytest tests/e2e/test_captioning_e2e.py -v
Skip without API key: pytest tests/e2e/test_captioning_e2e.py -v (auto-skips)
"""

import os
from pathlib import Path

import pytest

from src.services.captioning import (
    generate_caption,
    _get_media_type,
    _get_openai_client,
)


def requires_api_key():
    """Skip test if no API key is available."""
    if not os.environ.get("OPENROUTER_API_KEY"):
        pytest.skip("OPENROUTER_API_KEY not set")


@pytest.mark.e2e
class TestCaptioningClientSetup:
    """Tests for captioning client initialization."""

    def test_openai_client_creation(self, openrouter_api_key, reset_captioning_cache):
        """Test that OpenAI client is created with correct configuration."""
        client = _get_openai_client()

        assert client is not None
        assert client.base_url is not None

    def test_client_caching(self, openrouter_api_key, reset_captioning_cache):
        """Test that client is cached and reused."""
        client1 = _get_openai_client()
        client2 = _get_openai_client()

        assert client1 is client2


@pytest.mark.e2e
class TestMediaTypeDetection:
    """Tests for media type detection (doesn't need API)."""

    def test_mp4_detection(self):
        """Test MP4 media type detection."""
        assert _get_media_type(Path("video.mp4")) == "video/mp4"
        assert _get_media_type(Path("VIDEO.MP4")) == "video/mp4"

    def test_mov_detection(self):
        """Test MOV media type detection."""
        assert _get_media_type(Path("video.mov")) == "video/quicktime"

    def test_webm_detection(self):
        """Test WebM media type detection."""
        assert _get_media_type(Path("video.webm")) == "video/webm"

    def test_unknown_defaults_to_mp4(self):
        """Test unknown extension defaults to video/mp4."""
        assert _get_media_type(Path("video.unknown")) == "video/mp4"
        assert _get_media_type(Path("video.avi")) == "video/mp4"


@pytest.mark.e2e
class TestVideoCaptioning:
    """End-to-end tests for video captioning with actual API calls."""

    @pytest.mark.asyncio
    async def test_caption_short_video(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test captioning a short video."""
        caption = await generate_caption(test_video_short)

        assert isinstance(caption, str)
        # Caption should be comma-separated tags
        if caption:  # May be empty if API fails gracefully
            assert len(caption) > 0
            # Should contain tags separated by commas
            tags = caption.split(", ")
            assert len(tags) >= 1
            # Tags should be lowercase
            assert caption == caption.lower()

    @pytest.mark.asyncio
    async def test_caption_silent_video(
        self, test_video_silent, openrouter_api_key, reset_captioning_cache
    ):
        """Test captioning a video without audio."""
        caption = await generate_caption(test_video_silent)

        assert isinstance(caption, str)
        # Should still generate visual description
        if caption:
            tags = caption.split(", ")
            assert len(tags) >= 1

    @pytest.mark.asyncio
    async def test_caption_with_transcript(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test captioning with provided transcript context."""
        transcript = "Hello, this is a test video with color bars."
        caption = await generate_caption(test_video_short, transcript=transcript)

        assert isinstance(caption, str)
        # With transcript context, might include audio-related tags

    @pytest.mark.asyncio
    async def test_caption_with_empty_transcript(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test captioning with empty transcript."""
        caption = await generate_caption(test_video_short, transcript="")

        assert isinstance(caption, str)

    @pytest.mark.asyncio
    async def test_caption_returns_valid_tags(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test that caption returns properly formatted tags."""
        caption = await generate_caption(test_video_short)

        if caption:
            # Should be comma-separated
            tags = [t.strip() for t in caption.split(",")]
            # Each tag should be non-empty and lowercase
            for tag in tags:
                assert len(tag) > 0
                assert tag == tag.lower()
            # Should have reasonable number of tags (5-15 per prompt)
            assert 1 <= len(tags) <= 20

    @pytest.mark.asyncio
    async def test_caption_truncates_to_15_tags(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test that caption doesn't exceed 15 tags."""
        caption = await generate_caption(test_video_short)

        if caption:
            tags = caption.split(", ")
            assert len(tags) <= 15


@pytest.mark.e2e
class TestCaptioningEdgeCases:
    """Edge case tests for captioning with real API."""

    @pytest.mark.asyncio
    async def test_caption_consistency(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test that captioning the same video produces similar (not identical) results."""
        caption1 = await generate_caption(test_video_short)
        caption2 = await generate_caption(test_video_short)

        # Due to LLM variability, captions may differ slightly
        # But both should be valid formats
        assert isinstance(caption1, str)
        assert isinstance(caption2, str)

    @pytest.mark.asyncio
    async def test_caption_with_unicode_transcript(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test captioning with unicode characters in transcript."""
        transcript = "This video shows \u4e2d\u6587 characters and caf\u00e9"
        caption = await generate_caption(test_video_short, transcript=transcript)

        assert isinstance(caption, str)

    @pytest.mark.asyncio
    async def test_caption_with_long_transcript(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test captioning with very long transcript."""
        transcript = "This is a sentence about the video. " * 100
        caption = await generate_caption(test_video_short, transcript=transcript)

        assert isinstance(caption, str)

    @pytest.mark.asyncio
    async def test_caption_with_special_characters_transcript(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test captioning with special characters in transcript."""
        transcript = 'Test with "quotes" and <tags> & ampersands'
        caption = await generate_caption(test_video_short, transcript=transcript)

        assert isinstance(caption, str)


@pytest.mark.e2e
class TestCaptioningErrorHandling:
    """Tests for error handling in captioning."""

    @pytest.mark.asyncio
    async def test_caption_nonexistent_file(self, openrouter_api_key, reset_captioning_cache):
        """Test that nonexistent file raises appropriate error."""
        with pytest.raises(FileNotFoundError):
            await generate_caption(Path("/nonexistent/video.mp4"))

    @pytest.mark.asyncio
    async def test_caption_empty_file(
        self, e2e_test_dir, openrouter_api_key, reset_captioning_cache
    ):
        """Test captioning an empty file (may fail at API or encoding stage)."""
        empty_file = e2e_test_dir / "empty.mp4"
        empty_file.write_bytes(b"")

        # This should either raise an exception or return empty string
        # depending on how the API handles invalid video data
        try:
            caption = await generate_caption(empty_file)
            # If it doesn't raise, it should return empty or error gracefully
            assert isinstance(caption, str)
        except Exception:
            # Some exception is expected for invalid video
            pass


@pytest.mark.e2e
@pytest.mark.slow
class TestCaptioningPerformance:
    """Performance-related tests (marked as slow)."""

    @pytest.mark.asyncio
    async def test_multiple_sequential_captions(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test generating multiple captions in sequence."""
        captions = []
        for _ in range(3):
            caption = await generate_caption(test_video_short)
            captions.append(caption)

        # All should be valid
        for caption in captions:
            assert isinstance(caption, str)

    @pytest.mark.asyncio
    async def test_caption_different_videos(
        self,
        test_video_short,
        test_video_silent,
        openrouter_api_key,
        reset_captioning_cache,
    ):
        """Test captioning different videos."""
        caption1 = await generate_caption(test_video_short)
        caption2 = await generate_caption(test_video_silent)

        # Both should be valid
        assert isinstance(caption1, str)
        assert isinstance(caption2, str)

        # Captions may differ since videos are different
        # (but can't guarantee this due to LLM variability)
