import base64
from pathlib import Path

import httpx

from src.config import get_settings

settings = get_settings()

CAPTION_PROMPT = """Describe this video frame in one detailed sentence.
Focus on: who is visible, what they're doing, the setting,
and any notable objects or actions. Do not speculate about narrative context."""


async def generate_caption(image_path: Path) -> str:
    with open(image_path, "rb") as f:
        image_data = base64.b64encode(f.read()).decode("utf-8")

    suffix = image_path.suffix.lower()
    media_type = "image/jpeg" if suffix in (".jpg", ".jpeg") else "image/png"

    async with httpx.AsyncClient(timeout=60.0) as client:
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
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{media_type};base64,{image_data}"
                                },
                            },
                            {
                                "type": "text",
                                "text": CAPTION_PROMPT,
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
