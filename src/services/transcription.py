import asyncio
import logging
import tempfile
from pathlib import Path
from typing import Any

import torch
from transformers import VoxtralForConditionalGeneration, VoxtralProcessor

from src.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_model: Any = None
_processor: Any = None
_device: str | None = None

VOXTRAL_REPO = "mistralai/Voxtral-Mini-3B-2507"


async def _extract_audio(video_path: Path, output_path: Path) -> bool:
    """Extract audio from video file using ffmpeg."""
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "16000",
        "-ac",
        "1",
        str(output_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await proc.communicate()
    return proc.returncode == 0


def _get_model() -> tuple[Any, Any, str]:
    global _model, _processor, _device

    if _model is None:
        _device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.bfloat16 if _device == "cuda" else torch.float32

        logger.info(f"Loading Voxtral model on {_device} with {dtype}")
        _processor = VoxtralProcessor.from_pretrained(VOXTRAL_REPO)
        _model = VoxtralForConditionalGeneration.from_pretrained(
            VOXTRAL_REPO,
            dtype=dtype,
            device_map=_device,
        )
        logger.info("Voxtral model loaded")

    if _model is None or _processor is None or _device is None:
        raise RuntimeError("Failed to load Voxtral model")

    return _model, _processor, _device


def unload_model() -> None:
    """Unload the Voxtral model to free GPU memory."""
    global _model, _processor, _device
    if _model is not None:
        logger.info("Unloading Voxtral model")
        del _model
        _model = None
        _processor = None
        _device = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        logger.info("Voxtral model unloaded")


async def transcribe_audio(audio_path: Path, language: str = "en") -> str:
    """Transcribe audio from a video/audio file using Voxtral."""
    # Extract audio to temp wav file if it's a video
    suffix = audio_path.suffix.lower()
    tmp_path = None
    if suffix in (".mp4", ".m4v", ".mov", ".webm", ".mkv", ".avi"):
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        if not await _extract_audio(audio_path, tmp_path):
            raise RuntimeError(f"Failed to extract audio from {audio_path}")
        audio_file = tmp_path
    else:
        audio_file = audio_path

    try:
        return await asyncio.to_thread(_run_inference, audio_file, language)
    finally:
        if tmp_path and tmp_path.exists():
            tmp_path.unlink()


def _run_inference(audio_file: Path, language: str) -> str:
    model, processor, device = _get_model()

    inputs = processor.apply_transcription_request(
        language=language,
        audio=str(audio_file),
        model_id=VOXTRAL_REPO,
    )
    inputs = inputs.to(device)

    with torch.no_grad():
        outputs = model.generate(**inputs, max_new_tokens=500)

    decoded = processor.batch_decode(
        outputs[:, inputs.input_ids.shape[1] :],
        skip_special_tokens=True,
    )

    if not decoded:
        raise TypeError("Failed to decode transcription output")

    return decoded[0].strip()
