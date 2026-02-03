import asyncio
import io
import threading
from pathlib import Path

import torch
from PIL import Image
from transformers import AutoModel

from src.config import get_settings

settings = get_settings()

_model = None
_device = None
_lock = threading.RLock()


def _get_model():
    global _model, _device

    if _model is not None:
        return _model, _device

    with _lock:
        if _model is not None:
            return _model, _device

        _device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.bfloat16 if _device == "cuda" else torch.float32
        _model = AutoModel.from_pretrained(
            settings.clip_model,
            trust_remote_code=True,
            torch_dtype=dtype,
            device_map=None,
            low_cpu_mem_usage=False,
        ).to(_device)
        _model.eval()

    return _model, _device


def _with_lock(fn):
    """Run a model inference function under the lock.

    The model's internal state (rotary embedding cache) is not thread-safe,
    so concurrent encode_text/encode_image calls must be serialized.
    """

    def wrapper(*args, **kwargs):
        with _lock:
            return fn(*args, **kwargs)

    return wrapper


async def get_image_embedding(image_path: Path) -> list[float]:
    return await asyncio.to_thread(_get_image_embedding_sync, image_path)


@_with_lock
def _get_image_embedding_sync(image_path: Path) -> list[float]:
    model, device = _get_model()

    image = Image.open(image_path).convert("RGB")
    embedding = model.encode_image([image])

    return embedding[0].tolist()


async def get_text_embedding(text: str) -> list[float]:
    return await asyncio.to_thread(_get_text_embedding_sync, text)


@_with_lock
def _get_text_embedding_sync(text: str) -> list[float]:
    model, device = _get_model()

    embedding = model.encode_text([text])

    return embedding[0].tolist()


async def batch_get_text_embeddings(texts: list[str]) -> list[list[float]]:
    return await asyncio.to_thread(_batch_get_text_embeddings_sync, texts)


@_with_lock
def _batch_get_text_embeddings_sync(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []

    model, device = _get_model()

    embeddings = model.encode_text(texts)

    return [emb.tolist() for emb in embeddings]


async def batch_get_image_embeddings(image_paths: list[Path]) -> list[list[float]]:
    return await asyncio.to_thread(_batch_get_image_embeddings_sync, image_paths)


@_with_lock
def _batch_get_image_embeddings_sync(image_paths: list[Path]) -> list[list[float]]:
    if not image_paths:
        return []

    model, device = _get_model()

    images = [Image.open(p).convert("RGB") for p in image_paths]
    embeddings = model.encode_image(images)

    return [emb.tolist() for emb in embeddings]


async def get_image_embedding_from_bytes(image_bytes: bytes) -> list[float]:
    return await asyncio.to_thread(_get_image_embedding_from_bytes_sync, image_bytes)


@_with_lock
def _get_image_embedding_from_bytes_sync(image_bytes: bytes) -> list[float]:
    model, device = _get_model()

    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    embedding = model.encode_image([image])

    return embedding[0].tolist()
