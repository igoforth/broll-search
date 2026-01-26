import asyncio
import logging
import subprocess
import tempfile
from pathlib import Path

import torch
from transformers import VoxtralForConditionalGeneration, VoxtralProcessor

from src.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_model = None
_processor = None
_device = None

VOXTRAL_REPO = "mistralai/Voxtral-Mini-3B-2507"


def _extract_audio(video_path: Path, output_path: Path) -> bool:
    """Extract audio from video file using ffmpeg."""
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(video_path),
                "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
                str(output_path)
            ],
            capture_output=True,
            check=True,
        )
        return True
    except subprocess.CalledProcessError:
        return False


def _get_model():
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
    return await asyncio.to_thread(_transcribe_audio_sync, audio_path, language)


def _transcribe_audio_sync(audio_path: Path, language: str = "en") -> str:
    model, processor, device = _get_model()

    if not processor or not device:
        raise TypeError("Processor or device not found for audio transcription")

    # Extract audio to temp wav file if it's a video
    suffix = audio_path.suffix.lower()
    if suffix in (".mp4", ".m4v", ".mov", ".webm", ".mkv", ".avi"):
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        if not _extract_audio(audio_path, tmp_path):
            raise TypeError(f"Failed to extract audio from {audio_path}")
        audio_file = tmp_path
    else:
        audio_file = audio_path
        tmp_path = None

    try:
        inputs = processor.apply_transcription_request(
            language=language,
            audio=str(audio_file),
            model_id=VOXTRAL_REPO,
        )
        inputs = inputs.to(device)

        with torch.no_grad():
            outputs = model.generate(**inputs, max_new_tokens=500)

        decoded = processor.batch_decode(
            outputs[:, inputs.input_ids.shape[1]:],
            skip_special_tokens=True,
        )

        if not decoded:
            raise TypeError("Failed to decode transcription output")

        return decoded[0].strip()
    finally:
        if tmp_path and tmp_path.exists():
            tmp_path.unlink()
