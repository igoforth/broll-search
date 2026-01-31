import base64
import json
import logging
import os
from pathlib import Path
from typing import Any, cast

from aiolimiter import AsyncLimiter
from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionUserMessageParam

# Disable torch.compile before importing torch
os.environ["TORCH_COMPILE_DISABLE"] = "1"
os.environ["TORCHDYNAMO_DISABLE"] = "1"

import torch

# Also disable dynamo at runtime
torch._dynamo.config.suppress_errors = True
torch._dynamo.config.disable = True

from transformers import AutoModelForImageTextToText, AutoProcessor  # noqa: E402

from src.config import get_settings  # noqa: E402

logger = logging.getLogger(__name__)
settings = get_settings()

# Global model cache (typed as Any because trust_remote_code=True returns dynamic classes)
_processor: Any = None
_model: Any = None

# Rate limiters for OpenRouter API
# _free_model_limiter = AsyncLimiter(20, 60) # for reference (we are paid user)
_paid_model_limiter = AsyncLimiter(60, 60)

# Normalize model for tag extraction
NORMALIZE_MODEL = "tngtech/tng-r1t-chimera:free"
NORMALIZE_PROMPT = (
    "Extract keywords/tags from the video description. Return 5-15 short tags (1-3 words each)."
)

_openai_client: AsyncOpenAI | None = None


def _get_openai_client() -> AsyncOpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = AsyncOpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=settings.openrouter_api_key,
        )
    return _openai_client


CAPTION_PROMPT = """Describe this video clip in one detailed sentence. \
Focus on: who is visible, what actions they perform, \
the setting, and any notable movement or changes. \
Do not speculate about narrative context."""

CAPTION_PROMPT_WITH_AUDIO = """Describe this video clip in one detailed sentence. \
Focus on: who is visible, what actions they perform, \
the setting, and any notable movement or changes. \
Do not speculate about narrative context.
Audio transcript: "{transcript}" """


def _load_model() -> tuple[Any, Any]:
    """Load and cache the Molmo 2 model."""
    global _processor, _model

    if _processor is None or _model is None:
        logger.info(f"Loading caption model: {settings.caption_model}")

        _processor = AutoProcessor.from_pretrained(
            settings.caption_model,
            trust_remote_code=True,
            use_fast=False,
            dtype=torch.bfloat16,
            device_map="auto",
        )

        _model = AutoModelForImageTextToText.from_pretrained(
            settings.caption_model,
            trust_remote_code=True,
            dtype=torch.bfloat16,
            device_map="auto",
        )

        logger.info("Caption model loaded")

    if _processor is None or _model is None:
        raise RuntimeError("Failed to load caption model")

    return _processor, _model


def unload_model() -> None:
    """Unload the model to free GPU memory."""
    global _processor, _model
    if _model is not None:
        del _model
        _model = None
    if _processor is not None:
        del _processor
        _processor = None
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    logger.info("Caption model unloaded")


async def generate_caption(
    video_data: bytes,
    media_type: str = "video/webm",
    transcript: str | None = None,
    use_local: bool = False,
    remote_model: str = "allenai/molmo-2-8b:free",
) -> str:
    """Generate a caption for a video clip.

    Args:
        video_data: Raw video bytes.
        media_type: MIME type of the video data.
        transcript: Optional audio transcript for context.
        use_local: If True, run Molmo locally via transformers.
            If False, send video to Molmo via OpenRouter API.
    """
    if use_local:
        description = await _generate_local(video_data, transcript)
    else:
        description = await _generate_remote(video_data, media_type, transcript, remote_model)

    logger.debug(f"Generated description: {description}")

    tags = await _extract_tags(description)
    return tags


async def _generate_local(video_data: bytes, transcript: str | None = None) -> str:
    """Generate a description using local Molmo model."""
    import tempfile

    processor, model = _load_model()

    if transcript and transcript.strip():
        prompt = CAPTION_PROMPT_WITH_AUDIO.format(transcript=transcript.strip())
    else:
        prompt = CAPTION_PROMPT

    # Molmo processor requires a file path
    with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
        tmp.write(video_data)
        tmp_path = tmp.name

    try:
        messages = [
            {
                "role": "user",
                "content": [
                    dict(type="text", text=prompt),
                    dict(type="video", video=tmp_path),
                ],
            }
        ]

        inputs = processor.apply_chat_template(
            messages,
            tokenize=True,
            add_generation_prompt=True,
            return_tensors="pt",
            return_dict=True,
        )
        inputs = {k: v.to(model.device) for k, v in inputs.items()}

        with torch.inference_mode():
            generated_ids = model.generate(**inputs, max_new_tokens=256)

        generated_tokens = generated_ids[0, inputs["input_ids"].size(1) :]
        return processor.tokenizer.decode(generated_tokens, skip_special_tokens=True)
    finally:
        Path(tmp_path).unlink(missing_ok=True)


async def _generate_remote(
    video_data: bytes,
    media_type: str = "video/webm",
    transcript: str | None = None,
    remote_model: str = "allenai/molmo-2-8b:free",
) -> str:
    """Generate a description using Molmo via OpenRouter API."""
    encoded = base64.b64encode(video_data).decode("utf-8")

    if transcript and transcript.strip():
        prompt = CAPTION_PROMPT_WITH_AUDIO.format(transcript=transcript.strip())
    else:
        prompt = CAPTION_PROMPT

    client = _get_openai_client()
    async with _paid_model_limiter:
        completion = await client.chat.completions.create(
            model=remote_model,
            messages=[
                cast(
                    ChatCompletionUserMessageParam,
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "video_url",
                                "video_url": {"url": f"data:{media_type};base64,{encoded}"},
                            },
                        ],
                    },
                )
            ],
            max_tokens=256,
        )

    content = completion.choices[0].message.content
    if not content:
        raise RuntimeError("Failed to retrieve text content from remote captioning model")
    return content.strip()


async def _extract_tags(description: str) -> str:
    """Extract keyword tags from description using OpenRouter normalize model."""
    async with _paid_model_limiter:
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
