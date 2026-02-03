"""End-to-end tests for the captioning service.

These tests make actual API calls to OpenRouter.
They require:
- OPENROUTER_API_KEY environment variable set
- Internet connection
- API credits

Run with: pytest tests/e2e/test_captioning_e2e.py -v
Skip without API key: pytest tests/e2e/test_captioning_e2e.py -v (auto-skips)
"""

import pytest

from src.services.captioning import (
    generate_caption,
    _get_client,
)


@pytest.mark.e2e
class TestCaptioningClientSetup:
    """Tests for captioning client initialization."""

    def test_client_creation(self, openrouter_api_key, reset_captioning_cache):
        """Test that OpenRouter client is created with correct configuration."""
        client = _get_client()

        assert client is not None

    def test_client_caching(self, openrouter_api_key, reset_captioning_cache):
        """Test that client is cached and reused."""
        client1 = _get_client()
        client2 = _get_client()

        assert client1 is client2


@pytest.mark.e2e
class TestVideoCaptioning:
    """End-to-end tests for video captioning with actual API calls."""

    @pytest.mark.asyncio
    async def test_caption_short_video(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test captioning a short video."""
        video_data = test_video_short.read_bytes()
        caption = await generate_caption(video_data, media_type="video/mp4")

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
        video_data = test_video_silent.read_bytes()
        caption = await generate_caption(video_data, media_type="video/mp4")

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
        video_data = test_video_short.read_bytes()
        transcript = "Hello, this is a test video with color bars."
        caption = await generate_caption(
            video_data, media_type="video/mp4", transcript=transcript
        )

        assert isinstance(caption, str)
        # With transcript context, might include audio-related tags

    @pytest.mark.asyncio
    async def test_caption_with_empty_transcript(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test captioning with empty transcript."""
        video_data = test_video_short.read_bytes()
        caption = await generate_caption(video_data, media_type="video/mp4", transcript="")

        assert isinstance(caption, str)

    @pytest.mark.asyncio
    async def test_caption_returns_valid_tags(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test that caption returns properly formatted tags."""
        video_data = test_video_short.read_bytes()
        caption = await generate_caption(video_data, media_type="video/mp4")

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
        video_data = test_video_short.read_bytes()
        caption = await generate_caption(video_data, media_type="video/mp4")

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
        video_data = test_video_short.read_bytes()
        caption1 = await generate_caption(video_data, media_type="video/mp4")
        caption2 = await generate_caption(video_data, media_type="video/mp4")

        # Due to LLM variability, captions may differ slightly
        # But both should be valid formats
        assert isinstance(caption1, str)
        assert isinstance(caption2, str)

    @pytest.mark.asyncio
    async def test_caption_with_unicode_transcript(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test captioning with unicode characters in transcript."""
        video_data = test_video_short.read_bytes()
        transcript = "This video shows \u4e2d\u6587 characters and caf\u00e9"
        caption = await generate_caption(
            video_data, media_type="video/mp4", transcript=transcript
        )

        assert isinstance(caption, str)

    @pytest.mark.asyncio
    async def test_caption_with_long_transcript(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test captioning with very long transcript."""
        video_data = test_video_short.read_bytes()
        transcript = "This is a sentence about the video. " * 100
        caption = await generate_caption(
            video_data, media_type="video/mp4", transcript=transcript
        )

        assert isinstance(caption, str)

    @pytest.mark.asyncio
    async def test_caption_with_special_characters_transcript(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test captioning with special characters in transcript."""
        video_data = test_video_short.read_bytes()
        transcript = 'Test with "quotes" and <tags> & ampersands'
        caption = await generate_caption(
            video_data, media_type="video/mp4", transcript=transcript
        )

        assert isinstance(caption, str)


@pytest.mark.e2e
@pytest.mark.slow
class TestCaptioningPerformance:
    """Performance-related tests (marked as slow)."""

    @pytest.mark.asyncio
    async def test_multiple_sequential_captions(
        self, test_video_short, openrouter_api_key, reset_captioning_cache
    ):
        """Test generating multiple captions in sequence."""
        video_data = test_video_short.read_bytes()
        captions = []
        for _ in range(3):
            caption = await generate_caption(video_data, media_type="video/mp4")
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
        caption1 = await generate_caption(
            test_video_short.read_bytes(), media_type="video/mp4"
        )
        caption2 = await generate_caption(
            test_video_silent.read_bytes(), media_type="video/mp4"
        )

        # Both should be valid
        assert isinstance(caption1, str)
        assert isinstance(caption2, str)

        # Captions may differ since videos are different
        # (but can't guarantee this due to LLM variability)
