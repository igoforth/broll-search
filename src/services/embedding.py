import asyncio
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import SiglipModel, SiglipImageProcessor, GemmaTokenizerFast

from src.config import get_settings

settings = get_settings()

_model = None
_image_processor = None
_tokenizer = None
_device = None


def _get_model():
    global _model, _image_processor, _tokenizer, _device

    if _model is None:
        _device = "cuda" if torch.cuda.is_available() else "cpu"
        _image_processor = SiglipImageProcessor.from_pretrained(settings.siglip_model)
        _tokenizer = GemmaTokenizerFast.from_pretrained(settings.siglip_model)
        _model = SiglipModel.from_pretrained(settings.siglip_model).to(_device)
        _model.eval()

    return _model, _image_processor, _tokenizer, _device


async def get_image_embedding(image_path: Path) -> list[float]:
    return await asyncio.to_thread(_get_image_embedding_sync, image_path)


def _get_image_embedding_sync(image_path: Path) -> list[float]:
    model, image_processor, tokenizer, device = _get_model()

    image = Image.open(image_path).convert("RGB")
    inputs = image_processor(images=image, return_tensors="pt").to(device)

    with torch.no_grad():
        outputs = model.get_image_features(**inputs)

    embedding = outputs[0].cpu().numpy()
    embedding = embedding / np.linalg.norm(embedding)
    return embedding.tolist()


async def get_text_embedding(text: str) -> list[float]:
    return await asyncio.to_thread(_get_text_embedding_sync, text)


def _get_text_embedding_sync(text: str) -> list[float]:
    model, image_processor, tokenizer, device = _get_model()

    inputs = tokenizer(
        [text],
        return_tensors="pt",
        padding=True,
        truncation=True,
        max_length=64,
    ).to(device)

    with torch.no_grad():
        outputs = model.get_text_features(**inputs)

    embedding = outputs[0].cpu().numpy()
    embedding = embedding / np.linalg.norm(embedding)
    return embedding.tolist()


async def get_image_embedding_from_bytes(image_bytes: bytes) -> list[float]:
    return await asyncio.to_thread(_get_image_embedding_from_bytes_sync, image_bytes)


def _get_image_embedding_from_bytes_sync(image_bytes: bytes) -> list[float]:
    import io

    model, image_processor, tokenizer, device = _get_model()

    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    inputs = image_processor(images=image, return_tensors="pt").to(device)

    with torch.no_grad():
        outputs = model.get_image_features(**inputs)

    embedding = outputs[0].cpu().numpy()
    embedding = embedding / np.linalg.norm(embedding)
    return embedding.tolist()
