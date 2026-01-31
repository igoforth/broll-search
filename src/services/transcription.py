import asyncio
import logging
import tempfile
from pathlib import Path
from typing import Any

import torch
from transformers import VoxtralForConditionalGeneration, VoxtralProcessor

logger = logging.getLogger(__name__)

_model: Any = None
_processor: Any = None
_device: str | None = None

VOXTRAL_REPO = "mistralai/Voxtral-Mini-3B-2507"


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


async def transcribe_audio(audio_wav: bytes, language: str = "en") -> str:
    """Transcribe WAV audio bytes using Voxtral.

    Args:
        audio_wav: Raw WAV audio bytes (16kHz, mono, PCM s16le).
        language: Language code for transcription.
    """
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp.write(audio_wav)
        tmp_path = Path(tmp.name)

    try:
        return await asyncio.to_thread(_run_inference, tmp_path, language)
    finally:
        tmp_path.unlink(missing_ok=True)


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
