import base64
import json
import logging
from pathlib import Path

import httpx
from aiolimiter import AsyncLimiter
from openai import AsyncOpenAI

from src.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Rate limiters for OpenRouter API
# Free models (:free suffix): 20 requests per minute
# Paid models: higher limits, using 60 RPM as safe default
_free_model_limiter = AsyncLimiter(20, 60)  # 20 requests per 60 seconds
_paid_model_limiter = AsyncLimiter(60, 60)  # 60 requests per 60 seconds

ORIG_PROMPT = """Describe this video clip in one detailed sentence. \
           Focus on: who is visible, what actions they perform, \
           the setting, and any notable movement or changes. \
           Do not speculate about narrative context."""
ORIG_PROMPT_WITH_AUDIO = """Describe this video clip in one detailed sentence. \
           Focus on: who is visible, what actions they perform, \
           the setting, and any notable movement or changes. \
           Do not speculate about narrative context."""
MOLMO_PROMPT = "Describe what you see: subjects, actions, setting, mood."
MOLMO_PROMPT_WITH_AUDIO = """Describe what you see: subjects, actions, setting, mood.
Audio: "{transcript}" """

NORMALIZE_MODEL = "tngtech/tng-r1t-chimera:free"
NORMALIZE_PROMPT = "Extract keywords/tags from the video description. Return 5-15 short tags (1-3 words each)."

_openai_client: AsyncOpenAI | None = None


def _get_openai_client() -> AsyncOpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = AsyncOpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=settings.openrouter_api_key,
        )
    return _openai_client


def _get_media_type(video_path: Path) -> str:
    suffix = video_path.suffix.lower()
    if suffix in (".mp4", ".m4v"):
        return "video/mp4"
    elif suffix in (".webm",):
        return "video/webm"
    elif suffix in (".mov",):
        return "video/quicktime"
    return "video/mp4"


def _get_limiter_for_model(model: str) -> AsyncLimiter:
    """Return appropriate rate limiter based on model type."""
    if model.endswith(":free"):
        return _free_model_limiter
    return _paid_model_limiter


async def generate_caption(video_path: Path, transcript: str | None = None) -> str:
    """Generate a caption for a video clip using two-stage AI process."""
    with open(video_path, "rb") as f:
        video_data = base64.b64encode(f.read()).decode("utf-8")

    media_type = _get_media_type(video_path)

    if transcript:
        molmo_prompt = MOLMO_PROMPT_WITH_AUDIO.format(transcript=transcript)
    else:
        molmo_prompt = ORIG_PROMPT

    # Stage 1: Get verbose description from caption model
    caption_limiter = _get_limiter_for_model(settings.caption_model)
    async with caption_limiter:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.openrouter_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.caption_model,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": molmo_prompt},
                                {
                                    "type": "video_url",
                                    "video_url": {
                                        "url": f"data:{media_type};base64,{video_data}"
                                    },
                                },
                            ],
                        },
                    ],
                    "max_tokens": 200,
                },
            )
            response.raise_for_status()
            description = response.json()["choices"][0]["message"]["content"].strip()

    # Stage 2: Extract structured tags using normalize model (free tier)
    normalize_limiter = _get_limiter_for_model(NORMALIZE_MODEL)
    async with normalize_limiter:
        client = _get_openai_client()
        completion = await client.chat.completions.create(
            model=NORMALIZE_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": NORMALIZE_PROMPT,
                },
                {"role": "user", "content": description},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "video_tags",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "tags": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of 5-15 keyword tags describing the video",
                            }
                        },
                        "required": ["tags"],
                        "additionalProperties": False,
                    },
                },
            },
            max_tokens=2000,
            extra_body={"reasoning": {"exclude": True}},
        )

    content = completion.choices[0].message.content
    try:
        if content:
            result = json.loads(content)
            tags = result.get("tags", [])
            if tags:
                return ", ".join(tag.lower() for tag in tags[:15])
            raise ValueError("Failed to extract tags")
        raise ValueError("Empty content returned")
    except json.JSONDecodeError:
        logger.warning(f"Failed to parse JSON response: {content}")
        raise ValueError(f"Failed to parse JSON response: {content}")
