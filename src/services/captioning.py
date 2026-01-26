import json
import logging
import os
from pathlib import Path

from aiolimiter import AsyncLimiter
from openai import AsyncOpenAI

# Disable torch.compile before importing torch
os.environ["TORCH_COMPILE_DISABLE"] = "1"
os.environ["TORCHDYNAMO_DISABLE"] = "1"

import torch

# Also disable dynamo at runtime
torch._dynamo.config.suppress_errors = True
torch._dynamo.config.disable = True

from transformers import AutoModelForImageTextToText, AutoProcessor

from src.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Global model cache
_processor: AutoProcessor | None = None
_model: AutoModelForImageTextToText | None = None

# Rate limiter for OpenRouter API (free models: 20 RPM)
_free_model_limiter = AsyncLimiter(20, 60)

# Normalize model for tag extraction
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


CAPTION_PROMPT = """Describe this video clip in one detailed sentence. \
Focus on: who is visible, what actions they perform, \
the setting, and any notable movement or changes. \
Do not speculate about narrative context."""

CAPTION_PROMPT_WITH_AUDIO = """Describe this video clip in one detailed sentence. \
Focus on: who is visible, what actions they perform, \
the setting, and any notable movement or changes. \
Do not speculate about narrative context.
Audio transcript: "{transcript}" """

def _load_model() -> tuple[AutoProcessor, AutoModelForImageTextToText]:
    """Load and cache the Molmo 2 model."""
    global _processor, _model

    if _processor is None or _model is None:
        logger.info(f"Loading caption model: {settings.caption_model}")

        _processor = AutoProcessor.from_pretrained(
            settings.caption_model,
            trust_remote_code=True,
            dtype="auto",
            device_map="auto"
        )

        # Load directly to GPU with explicit dtype
        _model = AutoModelForImageTextToText.from_pretrained(
            settings.caption_model,
            trust_remote_code=True,
            # device_map="cuda:0",
            # torch_dtype=torch.bfloat16,
            dtype="auto",
            device_map="auto"
        )

        logger.info("Caption model loaded")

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


async def generate_caption(video_path: Path, transcript: str | None = None) -> str:
    """Generate a caption for a video clip using local Molmo 2 model."""
    processor, model = _load_model()

    # Build prompt with optional transcript
    if transcript and transcript.strip():
        prompt = CAPTION_PROMPT_WITH_AUDIO.format(transcript=transcript.strip())
    else:
        prompt = CAPTION_PROMPT

    # Build message with video
    messages = [
        {
            "role": "user",
            "content": [
                dict(type= "text", text=prompt),
                dict(type= "video", video=str(video_path)),
            ],
        }
    ]

    # Process inputs
    inputs = processor.apply_chat_template(
        messages,
        tokenize=True,
        add_generation_prompt=True,
        return_tensors="pt",
        return_dict=True,
    )
    inputs = {k: v.to(model.device) for k, v in inputs.items()}

    # Generate description
    with torch.inference_mode():
        generated_ids = model.generate(**inputs, max_new_tokens=256)

    generated_tokens = generated_ids[0, inputs["input_ids"].size(1) :]
    description = processor.tokenizer.decode(generated_tokens, skip_special_tokens=True)

    logger.debug(f"Generated description: {description}")

    # Extract tags from description using normalize model (OpenRouter)
    tags = await _extract_tags(description)

    return tags


async def _extract_tags(description: str) -> str:
    """Extract keyword tags from description using OpenRouter normalize model."""
    async with _free_model_limiter:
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
