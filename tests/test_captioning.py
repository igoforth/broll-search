"""Tests for the captioning service."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.services.captioning import (
    CAPTION_PROMPT,
    CAPTION_PROMPT_WITH_AUDIO,
    _extract_tags,
    _get_client,
    generate_caption,
)


def _mock_response(content: str) -> MagicMock:
    """Create a mock ChatResponse with the given content."""
    response = MagicMock()
    response.choices = [MagicMock(message=MagicMock(content=content))]
    return response


def _mock_empty_response() -> MagicMock:
    """Create a mock ChatResponse with no choices."""
    response = MagicMock()
    response.choices = []
    return response


@pytest.fixture
def mock_client():
    """Create a mock OpenRouter client."""
    client = MagicMock()
    client.chat = MagicMock()
    client.chat.send_async = AsyncMock()
    return client


class TestGetClient:
    """Tests for _get_client function."""

    @pytest.fixture(autouse=True)
    def reset_client_cache(self):
        import src.services.captioning as cap

        cap._client = None
        yield

    def test_client_creation(self, mock_settings):
        with patch("src.services.captioning.settings", mock_settings):
            with patch("src.services.captioning.OpenRouter") as mock_or:
                mock_instance = MagicMock()
                mock_or.return_value = mock_instance

                client = _get_client()

                mock_or.assert_called_once()
                assert mock_or.call_args.kwargs["api_key"] == mock_settings.openrouter_api_key
                assert client is mock_instance

    def test_client_caching(self, mock_settings):
        with patch("src.services.captioning.settings", mock_settings):
            with patch("src.services.captioning.OpenRouter") as mock_or:
                mock_or.return_value = MagicMock()

                client1 = _get_client()
                client2 = _get_client()

                assert client1 is client2
                mock_or.assert_called_once()

    def test_client_has_retry_config(self, mock_settings):
        with patch("src.services.captioning.settings", mock_settings):
            with patch("src.services.captioning.OpenRouter") as mock_or:
                mock_or.return_value = MagicMock()

                _get_client()

                call_kwargs = mock_or.call_args.kwargs
                assert "retry_config" in call_kwargs
                retry_config = call_kwargs["retry_config"]
                assert retry_config.strategy == "backoff"


class TestGenerateCaption:
    """Tests for generate_caption function."""

    @pytest.fixture(autouse=True)
    def reset_client_cache(self):
        import src.services.captioning as cap

        cap._client = None
        yield

    @pytest.mark.asyncio
    async def test_caption_without_transcript(self, mock_settings, mock_client):
        mock_client.chat.send_async.side_effect = [
            _mock_response("A person walking in a sunny park."),
            _mock_response('{"tags": ["person", "walking", "park", "outdoor", "sunny"]}'),
        ]

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            caption = await generate_caption(b"fake video data")

        assert "person" in caption
        assert "walking" in caption
        assert "park" in caption

        # Verify the description call used CAPTION_PROMPT (without transcript)
        first_call = mock_client.chat.send_async.call_args_list[0]
        messages = first_call.kwargs["messages"]
        user_content = messages[0]["content"]
        text_part = next(c["text"] for c in user_content if c.get("type") == "text")
        assert text_part == CAPTION_PROMPT

    @pytest.mark.asyncio
    async def test_caption_with_transcript(self, mock_settings, mock_client):
        mock_client.chat.send_async.side_effect = [
            _mock_response("A person talking in a park."),
            _mock_response('{"tags": ["person", "talking", "park"]}'),
        ]

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            caption = await generate_caption(b"fake video data", transcript="Hello world")

        # Verify transcript was included in the remote call
        first_call = mock_client.chat.send_async.call_args_list[0]
        messages = first_call.kwargs["messages"]
        user_content = messages[0]["content"]
        text_part = next(c["text"] for c in user_content if c.get("type") == "text")
        assert "Hello world" in text_part

    @pytest.mark.asyncio
    async def test_caption_empty_transcript_uses_base_prompt(self, mock_settings, mock_client):
        mock_client.chat.send_async.side_effect = [
            _mock_response("A person in a park."),
            _mock_response('{"tags": ["person", "park"]}'),
        ]

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            await generate_caption(b"fake video data", transcript="")

        first_call = mock_client.chat.send_async.call_args_list[0]
        messages = first_call.kwargs["messages"]
        user_content = messages[0]["content"]
        text_part = next(c["text"] for c in user_content if c.get("type") == "text")
        assert text_part == CAPTION_PROMPT

    @pytest.mark.asyncio
    async def test_caption_no_choices_raises(self, mock_settings, mock_client):
        mock_client.chat.send_async.return_value = _mock_empty_response()

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            with pytest.raises(RuntimeError, match="returned no choices"):
                await generate_caption(b"fake video data")

    @pytest.mark.asyncio
    async def test_caption_empty_content_raises(self, mock_settings, mock_client):
        mock_client.chat.send_async.return_value = _mock_response("")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            with pytest.raises(RuntimeError, match="Failed to retrieve text content"):
                await generate_caption(b"fake video data")

    @pytest.mark.asyncio
    async def test_caption_tags_truncated_to_15(self, mock_settings, mock_client):
        tags = [f"tag{i}" for i in range(20)]
        mock_client.chat.send_async.side_effect = [
            _mock_response("A detailed scene description."),
            _mock_response(json.dumps({"tags": tags})),
        ]

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            caption = await generate_caption(b"fake video data")

        result_tags = caption.split(", ")
        assert len(result_tags) == 15

    @pytest.mark.asyncio
    async def test_caption_tags_lowercased(self, mock_settings, mock_client):
        mock_client.chat.send_async.side_effect = [
            _mock_response("A scene with mixed case tags."),
            _mock_response('{"tags": ["UPPERCASE", "MixedCase", "lowercase"]}'),
        ]

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            caption = await generate_caption(b"fake video data")

        assert "uppercase" in caption
        assert "mixedcase" in caption
        assert "lowercase" in caption
        assert "UPPERCASE" not in caption


class TestExtractTags:
    """Tests for _extract_tags function."""

    @pytest.fixture(autouse=True)
    def reset_client_cache(self):
        import src.services.captioning as cap

        cap._client = None
        yield

    @pytest.mark.asyncio
    async def test_tags_extracted(self, mock_settings, mock_client):
        mock_client.chat.send_async.return_value = _mock_response(
            '{"tags": ["person", "walking", "park"]}'
        )

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            tags = await _extract_tags("A person walking in a park.")

        assert tags == "person, walking, park"

    @pytest.mark.asyncio
    async def test_empty_tags_raises(self, mock_settings, mock_client):
        mock_client.chat.send_async.return_value = _mock_response('{"tags": []}')

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            with pytest.raises(ValueError, match="Failed to extract tags"):
                await _extract_tags("test description")

    @pytest.mark.asyncio
    async def test_invalid_json_raises(self, mock_settings, mock_client):
        mock_client.chat.send_async.return_value = _mock_response("not valid json")

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            with pytest.raises(ValueError, match="Failed to parse JSON"):
                await _extract_tags("test description")

    @pytest.mark.asyncio
    async def test_no_choices_raises(self, mock_settings, mock_client):
        mock_client.chat.send_async.return_value = _mock_empty_response()

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            with pytest.raises(RuntimeError, match="returned no choices"):
                await _extract_tags("test description")

    @pytest.mark.asyncio
    async def test_uses_reasoning_effort_none(self, mock_settings, mock_client):
        mock_client.chat.send_async.return_value = _mock_response('{"tags": ["test"]}')

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            await _extract_tags("test description")

        call_kwargs = mock_client.chat.send_async.call_args.kwargs
        assert call_kwargs["reasoning"] == {"effort": "none"}

    @pytest.mark.asyncio
    async def test_uses_json_schema_response_format(self, mock_settings, mock_client):
        mock_client.chat.send_async.return_value = _mock_response('{"tags": ["test"]}')

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            await _extract_tags("test description")

        call_kwargs = mock_client.chat.send_async.call_args.kwargs
        assert call_kwargs["response_format"]["type"] == "json_schema"


class TestCaptioningEdgeCases:
    """Edge cases and unconventional scenarios."""

    @pytest.fixture(autouse=True)
    def reset_client_cache(self):
        import src.services.captioning as cap

        cap._client = None
        yield

    @pytest.mark.asyncio
    async def test_transcript_with_special_characters(self, mock_settings, mock_client):
        mock_client.chat.send_async.side_effect = [
            _mock_response("A scene with special content."),
            _mock_response('{"tags": ["scene", "special"]}'),
        ]

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            transcript = 'Hello "world"\n\tTest <script>alert("xss")</script>'
            caption = await generate_caption(b"fake video data", transcript=transcript)

        assert isinstance(caption, str)

    @pytest.mark.asyncio
    async def test_very_long_transcript(self, mock_settings, mock_client):
        mock_client.chat.send_async.side_effect = [
            _mock_response("A long video scene."),
            _mock_response('{"tags": ["long", "video"]}'),
        ]

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            transcript = "word " * 10000
            caption = await generate_caption(b"fake video data", transcript=transcript)

        assert isinstance(caption, str)

    @pytest.mark.asyncio
    async def test_tags_with_commas(self, mock_settings, mock_client):
        mock_client.chat.send_async.return_value = _mock_response(
            '{"tags": ["hello, world", "one, two, three"]}'
        )

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            tags = await _extract_tags("test description")

        assert "hello" in tags.lower()

    @pytest.mark.asyncio
    async def test_unicode_tags(self, mock_settings, mock_client):
        mock_client.chat.send_async.return_value = _mock_response(
            '{"tags": ["\u4e2d\u6587", "\U0001f600 emoji", "caf\u00e9"]}'
        )

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            tags = await _extract_tags("test description")

        assert "\u4e2d\u6587" in tags
        assert "caf\u00e9" in tags

    @pytest.mark.asyncio
    async def test_malformed_json_tags_not_array(self, mock_settings, mock_client):
        mock_client.chat.send_async.return_value = _mock_response(
            '{"tags": "not an array"}'
        )

        with (
            patch("src.services.captioning.settings", mock_settings),
            patch("src.services.captioning._get_client", return_value=mock_client),
        ):
            # When tags is a string, iterating gives characters; doesn't crash
            tags = await _extract_tags("test description")
            assert isinstance(tags, str)
