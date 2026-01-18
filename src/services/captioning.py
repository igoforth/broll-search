import base64
from pathlib import Path

import httpx

from src.config import get_settings

settings = get_settings()

CAPTION_PROMPT = """Describe this video clip in one detailed sentence.
Focus on: who is visible, what actions they perform, the setting,
and any notable movement or changes. Do not speculate about narrative context."""


async def generate_caption(video_path: Path) -> str:
    """Generate a caption for a video clip using Molmo 2."""
    with open(video_path, "rb") as f:
        video_data = base64.b64encode(f.read()).decode("utf-8")

    suffix = video_path.suffix.lower()
    if suffix in (".mp4", ".m4v"):
        media_type = "video/mp4"
    elif suffix in (".webm",):
        media_type = "video/webm"
    elif suffix in (".mov",):
        media_type = "video/quicktime"
    else:
        media_type = "video/mp4"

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
                            {
                                "type": "text",
                                "text": CAPTION_PROMPT,
                            },
                            {
                                "type": "video_url",
                                "video_url": {
                                    "url": f"data:{media_type};base64,{video_data}"
                                },
                            },
                        ],
                    }
                ],
                "max_tokens": 256,
            },
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"].strip()
