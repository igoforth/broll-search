import base64
import json
import logging
import os
from pathlib import Path
from typing import Any

import httpx
from openai import AsyncOpenAI
from openrouter import OpenRouter
from openrouter.utils.retries import BackoffStrategy, RetryConfig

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

# from the video description
# Normalize model for tag extraction
NORMALIZE_MODEL = "tngtech/tng-r1t-chimera:free"
NORMALIZE_PROMPT = (
    "Extract keywords/tags that describe the video. Return 5-15 short tags (1-3 words each)."
)

_client: OpenRouter | None = None
_vllm_client: AsyncOpenAI | None = None


def _get_client() -> OpenRouter:
    """Get or create the OpenRouter client with built-in retry on 429/5xx."""
    global _client
    if _client is None:
        _client = OpenRouter(
            api_key=settings.openrouter_api_key,
            retry_config=RetryConfig(
                strategy="backoff",
                backoff=BackoffStrategy(
                    initial_interval=1000,
                    max_interval=60000,
                    exponent=1.5,
                    max_elapsed_time=300000,
                ),
                retry_connection_errors=True,
            ),
        )
    return _client


def _get_vllm_client() -> AsyncOpenAI:
    """Get or create the vLLM OpenAI-compatible client with CF Access headers."""
    global _vllm_client
    if _vllm_client is None:
        headers: dict[str, str] = {}
        if settings.vllm_cf_access_client_id:
            headers["CF-Access-Client-Id"] = settings.vllm_cf_access_client_id
            headers["CF-Access-Client-Secret"] = settings.vllm_cf_access_client_secret
        _vllm_client = AsyncOpenAI(
            base_url=f"{settings.vllm_base_url}/v1",
            api_key="unused",
            default_headers=headers,
            timeout=httpx.Timeout(120.0, connect=10.0),
        )
    return _vllm_client


CAPTION_PROMPT = """Describe what's happening in this clip. No speculation."""

CAPTION_PROMPT_WITH_AUDIO = """Describe what's happening in this clip. No speculation.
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
    media_type: str = "video/mp4",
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
            If False, send video via configured backend (openrouter or vllm).
    """
    if use_local:
        description = await _generate_local(video_data, transcript)
    elif settings.caption_backend == "vllm":
        description = await _generate_vllm(video_data, media_type, transcript)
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
    media_type: str = "video/mp4",
    transcript: str | None = None,
    remote_model: str = "allenai/molmo-2-8b:free",
) -> str:
    """Generate a description using Molmo via OpenRouter API."""
    encoded = base64.b64encode(video_data).decode("utf-8")

    if transcript and transcript.strip():
        prompt = CAPTION_PROMPT_WITH_AUDIO.format(transcript=transcript.strip())
    else:
        prompt = CAPTION_PROMPT

    client = _get_client()
    completion = await client.chat.send_async(
        model=remote_model,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "video_url",
                        "video_url": {"url": f"data:{media_type};base64,{encoded}"},
                    },
                ],
            }
        ],
        max_tokens=256,
    )

    if not completion.choices:
        raise RuntimeError(f"Remote captioning model returned no choices (model={remote_model})")
    content = completion.choices[0].message.content
    if not isinstance(content, str) or not content:
        raise RuntimeError("Failed to retrieve text content from remote captioning model")
    return content.strip()


async def _generate_vllm(
    video_data: bytes,
    media_type: str = "video/mp4",
    transcript: str | None = None,
) -> str:
    """Generate a description using Molmo via self-hosted vLLM."""
    encoded = base64.b64encode(video_data).decode("utf-8")

    if transcript and transcript.strip():
        prompt = CAPTION_PROMPT_WITH_AUDIO.format(transcript=transcript.strip())
    else:
        prompt = CAPTION_PROMPT

    client = _get_vllm_client()
    completion = await client.chat.completions.create(
        model=settings.caption_model,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "video_url",
                        "video_url": {"url": f"data:{media_type};base64,{encoded}"},
                    },
                ],
            }
        ],
        max_tokens=256,
    )

    if not completion.choices:
        raise RuntimeError(f"vLLM returned no choices (model={settings.caption_model})")
    content = completion.choices[0].message.content
    if not isinstance(content, str) or not content:
        raise RuntimeError("Failed to retrieve text content from vLLM")
    return content.strip()


async def _extract_tags(description: str) -> str:
    """Extract keyword tags from description using OpenRouter normalize model."""
    client = _get_client()
    completion = await client.chat.send_async(
        model=NORMALIZE_MODEL,
        messages=[
            {"role": "system", "content": NORMALIZE_PROMPT},
            {"role": "user", "content": description},
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "video_tags",
                "strict": True,
                "schema_": {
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
        # reasoning={"effort": "none"},
    )

    if not completion.choices:
        raise RuntimeError(f"Tag extraction model returned no choices (model={NORMALIZE_MODEL})")
    content = completion.choices[0].message.content
    try:
        if isinstance(content, str) and content:
            result = json.loads(content)
            tags = result.get("tags", [])
            if tags:
                return ", ".join(tag.lower() for tag in tags[:15])
            raise ValueError("Failed to extract tags")
        raise ValueError("Empty content returned")
    except json.JSONDecodeError:
        logger.warning(f"Failed to parse JSON response: {content}")
        raise ValueError(f"Failed to parse JSON response: {content}")


VISUALIZE_PROMPT = (
    "You are a B-roll search planner for a video library. Given a script, you plan what "
    "footage to search for each segment.\n\n"
    "For each segment, reason about:\n"
    "- What is the subject matter? (show, topic, characters, setting)\n"
    "- What would actually appear on screen as B-roll for this narration?\n"
    "- Resolve names, metaphors, and references to concrete visual elements\n"
    "- What objects, people, settings, actions, and moods would a viewer see?\n\n"
    "Return three specialized search queries per segment:\n"
    "- transcript_query: Words and dialogue you'd expect to HEAR in matching footage. "
    "Spoken lines, narration, keywords from audio.\n"
    "- caption_query: Actions and events you'd expect to SEE described in a caption. "
    "What people are doing, movements, interactions.\n"
    "- image_query: 5-15 visual tags (1-3 words each) describing what a keyframe photo "
    "would show. Objects, people, settings, colors, composition.\n\n"
    "Examples:\n\n"
    'Segment: "She\'s ruthless, witty and utterly unapologetic, delivering some of Archer\'s '
    'darkest humor while occasionally revealing a heart."\n'
    "Reasoning: This describes Malory Archer from the animated show. She's sharp-tongued in "
    "the office with rare softer moments.\n"
    "transcript_query: Do you want ants? Because that's how you get ants. You're not my supervisor!\n"
    "caption_query: woman berating coworkers, drinking while talking, brief vulnerable expression\n"
    "image_query: animated woman, sharp expression, office, cocktail glass, stern look, "
    "brief tender moment\n\n"
    'Segment: "Revenue was up 15% year over year, driven by strong growth in cloud services."\n'
    "Reasoning: Financial narration about business growth. Audio would mention earnings, "
    "visuals would show corporate imagery.\n"
    "transcript_query: Revenue increased fifteen percent driven by strong cloud adoption\n"
    "caption_query: presenter showing financial results, audience watching graph, scrolling data\n"
    "image_query: upward trending graph, financial charts, data center, server room, "
    "business meeting, laptop screen\n\n"
    'Segment: "The city never sleeps, and neither does its army of delivery drivers racing '
    'through the neon-lit streets."\n'
    "Reasoning: Urban nightlife and delivery logistics. Audio might capture city ambience, "
    "visuals are city streets at night with vehicles.\n"
    "transcript_query: Where's my order? Estimated arrival eight minutes. Out for delivery.\n"
    "caption_query: delivery rider weaving through traffic, cars passing neon signs at night\n"
    "image_query: city night, neon lights, delivery bike, busy street, urban traffic, "
    "glowing signs, motion blur"
)


async def visualize_queries(
    full_script: str,
    segments: list[str],
) -> list[dict[str, str]]:
    """Rewrite text segments into specialized search queries per embedding type.

    The LLM sees the full script for context and plans what footage to search
    for each segment, resolving names, metaphors, and ambiguous references.

    Returns list of dicts with keys:
        reasoning, transcript_query, caption_query, image_query
    On failure, returns dicts with original text for all query fields.
    """
    if not segments:
        return []

    numbered = "\n".join(f"{i + 1}. {seg}" for i, seg in enumerate(segments))
    user_message = f"Full script:\n\"\"\"\n{full_script}\n\"\"\"\n\nSegments to visualize:\n{numbered}"

    client = _get_client()
    try:
        completion = await client.chat.send_async(
            model=NORMALIZE_MODEL,
            messages=[
                {"role": "system", "content": VISUALIZE_PROMPT},
                {"role": "user", "content": user_message},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "visual_queries",
                    "strict": True,
                    "schema_": {
                        "type": "object",
                        "properties": {
                            "segments": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "reasoning": {
                                            "type": "string",
                                            "description": "Brief explanation of visual interpretation",
                                        },
                                        "transcript_query": {
                                            "type": "string",
                                            "description": "Words and dialogue expected in matching audio/transcripts",
                                        },
                                        "caption_query": {
                                            "type": "string",
                                            "description": "Actions and events for caption matching",
                                        },
                                        "image_query": {
                                            "type": "string",
                                            "description": "Comma-separated visual tags for keyframe image search",
                                        },
                                    },
                                    "required": ["reasoning", "transcript_query", "caption_query", "image_query"],
                                    "additionalProperties": False,
                                },
                                "description": "One visual description per input segment",
                            }
                        },
                        "required": ["segments"],
                        "additionalProperties": False,
                    },
                },
            },
            max_tokens=4000,
        )

        if not completion.choices:
            raise RuntimeError("Visual query model returned no choices")

        content = completion.choices[0].message.content
        if not isinstance(content, str) or not content:
            raise ValueError("Empty content returned")

        result = json.loads(content)
        vis_segments = result.get("segments", [])

        if len(vis_segments) != len(segments):
            logger.warning(
                f"Visual query count mismatch: expected {len(segments)}, got {len(vis_segments)}"
            )
            raise ValueError("Segment count mismatch")

        return [
            {
                "reasoning": seg.get("reasoning", ""),
                "transcript_query": seg.get("transcript_query", ""),
                "caption_query": seg.get("caption_query", ""),
                "image_query": seg.get("image_query", ""),
            }
            for seg in vis_segments
        ]

    except Exception as e:
        logger.warning(f"Visual query rewriting failed, using original text: {e}")
        return [
            {"reasoning": "", "transcript_query": seg, "caption_query": seg, "image_query": seg}
            for seg in segments
        ]
