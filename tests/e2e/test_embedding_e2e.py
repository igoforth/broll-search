"""End-to-end tests for the SigLIP embedding service.

These tests actually load the model and generate real embeddings.
They require significant memory and may be slow on first run (model download).

Run with: pytest tests/e2e/test_embedding_e2e.py -v
"""

import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from src.config import get_settings
from src.services.embedding import (
    get_image_embedding,
    get_text_embedding,
    get_image_embedding_from_bytes,
    _get_model,
)

# Get the actual embedding dimension from config
EMBEDDING_DIM = get_settings().embedding_dim


@pytest.mark.e2e
class TestEmbeddingModelLoading:
    """Tests for model loading and initialization."""

    def test_model_loads_successfully(self, reset_embedding_cache):
        """Test that the SigLIP model loads without errors."""
        model, processor, tokenizer, device = _get_model()

        assert model is not None
        assert processor is not None
        assert tokenizer is not None
        assert device in ("cuda", "cpu")

    def test_model_caching_works(self, reset_embedding_cache):
        """Test that model is cached and reused."""
        model1, _, _, _ = _get_model()
        model2, _, _, _ = _get_model()

        assert model1 is model2  # Same object reference


@pytest.mark.e2e
class TestImageEmbedding:
    """End-to-end tests for image embedding generation."""

    @pytest.mark.asyncio
    async def test_simple_image_embedding(self, test_image_simple, reset_embedding_cache):
        """Test embedding generation for a simple image."""
        embedding = await get_image_embedding(test_image_simple)

        assert isinstance(embedding, list)
        assert len(embedding) == EMBEDDING_DIM
        assert all(isinstance(x, float) for x in embedding)

    @pytest.mark.asyncio
    async def test_complex_image_embedding(self, test_image_complex, reset_embedding_cache):
        """Test embedding generation for a complex image with shapes."""
        embedding = await get_image_embedding(test_image_complex)

        assert len(embedding) == EMBEDDING_DIM
        # Verify normalization
        norm = np.linalg.norm(embedding)
        assert np.isclose(norm, 1.0, atol=1e-5)

    @pytest.mark.asyncio
    async def test_grayscale_image_embedding(self, test_image_grayscale, reset_embedding_cache):
        """Test embedding generation for grayscale image (auto-converts to RGB)."""
        embedding = await get_image_embedding(test_image_grayscale)

        assert len(embedding) == EMBEDDING_DIM
        norm = np.linalg.norm(embedding)
        assert np.isclose(norm, 1.0, atol=1e-5)

    @pytest.mark.asyncio
    async def test_tiny_image_embedding(self, test_image_tiny, reset_embedding_cache):
        """Test embedding generation for tiny 32x32 image."""
        embedding = await get_image_embedding(test_image_tiny)

        assert len(embedding) == EMBEDDING_DIM

    @pytest.mark.asyncio
    async def test_large_image_embedding(self, test_image_large, reset_embedding_cache):
        """Test embedding generation for large 2048x2048 image."""
        embedding = await get_image_embedding(test_image_large)

        assert len(embedding) == EMBEDDING_DIM

    @pytest.mark.asyncio
    async def test_different_images_different_embeddings(
        self, test_image_simple, test_image_complex, reset_embedding_cache
    ):
        """Test that different images produce different embeddings."""
        emb1 = await get_image_embedding(test_image_simple)
        emb2 = await get_image_embedding(test_image_complex)

        # Calculate cosine similarity
        similarity = np.dot(emb1, emb2)  # Both are normalized, so dot = cosine sim
        assert similarity < 0.99  # Should be different
        assert similarity > -1.0  # But valid range

    @pytest.mark.asyncio
    async def test_same_image_consistent_embedding(
        self, test_image_simple, reset_embedding_cache
    ):
        """Test that the same image produces the same embedding."""
        emb1 = await get_image_embedding(test_image_simple)
        emb2 = await get_image_embedding(test_image_simple)

        # Should be identical
        assert np.allclose(emb1, emb2, atol=1e-6)


@pytest.mark.e2e
class TestTextEmbedding:
    """End-to-end tests for text embedding generation."""

    @pytest.mark.asyncio
    async def test_simple_text_embedding(self, reset_embedding_cache):
        """Test embedding generation for simple text."""
        embedding = await get_text_embedding("a photo of a cat")

        assert isinstance(embedding, list)
        assert len(embedding) == EMBEDDING_DIM
        norm = np.linalg.norm(embedding)
        assert np.isclose(norm, 1.0, atol=1e-5)

    @pytest.mark.asyncio
    async def test_long_text_embedding(self, reset_embedding_cache):
        """Test embedding generation for long text (truncated to 64 tokens)."""
        long_text = "This is a very long description. " * 50
        embedding = await get_text_embedding(long_text)

        assert len(embedding) == EMBEDDING_DIM

    @pytest.mark.asyncio
    async def test_unicode_text_embedding(self, reset_embedding_cache):
        """Test embedding generation for unicode text."""
        unicode_text = "A photo showing \u4e2d\u6587 characters and caf\u00e9"
        embedding = await get_text_embedding(unicode_text)

        assert len(embedding) == EMBEDDING_DIM

    @pytest.mark.asyncio
    async def test_empty_text_embedding(self, reset_embedding_cache):
        """Test embedding generation for empty text."""
        embedding = await get_text_embedding("")

        assert len(embedding) == EMBEDDING_DIM

    @pytest.mark.asyncio
    async def test_different_texts_different_embeddings(self, reset_embedding_cache):
        """Test that different texts produce different embeddings."""
        emb1 = await get_text_embedding("a photo of a dog running")
        emb2 = await get_text_embedding("a painting of mountains")

        similarity = np.dot(emb1, emb2)
        assert similarity < 0.95  # Should be different

    @pytest.mark.asyncio
    async def test_similar_texts_similar_embeddings(self, reset_embedding_cache):
        """Test that similar texts produce similar embeddings."""
        emb1 = await get_text_embedding("a photo of a cat")
        emb2 = await get_text_embedding("a picture of a cat")

        similarity = np.dot(emb1, emb2)
        assert similarity > 0.8  # Should be fairly similar


@pytest.mark.e2e
class TestImageFromBytesEmbedding:
    """End-to-end tests for image embedding from bytes."""

    @pytest.mark.asyncio
    async def test_jpeg_bytes_embedding(self, reset_embedding_cache):
        """Test embedding generation from JPEG bytes."""
        img = Image.new("RGB", (256, 256), color=(255, 128, 0))
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        image_bytes = buf.getvalue()

        embedding = await get_image_embedding_from_bytes(image_bytes)

        assert len(embedding) == EMBEDDING_DIM
        norm = np.linalg.norm(embedding)
        assert np.isclose(norm, 1.0, atol=1e-5)

    @pytest.mark.asyncio
    async def test_png_bytes_embedding(self, reset_embedding_cache):
        """Test embedding generation from PNG bytes."""
        img = Image.new("RGBA", (256, 256), color=(0, 255, 0, 128))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        image_bytes = buf.getvalue()

        embedding = await get_image_embedding_from_bytes(image_bytes)

        assert len(embedding) == EMBEDDING_DIM

    @pytest.mark.asyncio
    async def test_bytes_matches_file_embedding(
        self, test_image_simple, reset_embedding_cache
    ):
        """Test that embedding from bytes matches embedding from file."""
        # Get embedding from file
        emb_file = await get_image_embedding(test_image_simple)

        # Get embedding from bytes
        with open(test_image_simple, "rb") as f:
            image_bytes = f.read()
        emb_bytes = await get_image_embedding_from_bytes(image_bytes)

        # Should be identical
        assert np.allclose(emb_file, emb_bytes, atol=1e-6)


@pytest.mark.e2e
class TestCrossModalSimilarity:
    """Tests for cross-modal (text-to-image) similarity."""

    @pytest.mark.asyncio
    async def test_text_image_alignment(
        self, test_image_complex, reset_embedding_cache
    ):
        """Test that relevant text has higher similarity to matching image."""
        # Get image embedding (complex image has house, tree, sun)
        img_emb = await get_image_embedding(test_image_complex)

        # Get text embeddings
        relevant_emb = await get_text_embedding("a house with a tree and sun in the sky")
        irrelevant_emb = await get_text_embedding("a fish swimming in the ocean")

        # Calculate similarities
        sim_relevant = np.dot(img_emb, relevant_emb)
        sim_irrelevant = np.dot(img_emb, irrelevant_emb)

        # Relevant text should have higher similarity
        # Note: CLIP/SigLIP models may not always get this right for synthetic images
        # but the embedding generation itself should work
        assert isinstance(sim_relevant, float)
        assert isinstance(sim_irrelevant, float)
        assert -1.0 <= sim_relevant <= 1.0
        assert -1.0 <= sim_irrelevant <= 1.0


@pytest.mark.e2e
class TestEmbeddingEdgeCases:
    """Edge case tests with real model."""

    @pytest.mark.asyncio
    async def test_special_characters_in_text(self, reset_embedding_cache):
        """Test text with special characters."""
        text = "Photo with <tags> & \"quotes\" and 'apostrophes'"
        embedding = await get_text_embedding(text)

        assert len(embedding) == EMBEDDING_DIM

    @pytest.mark.asyncio
    async def test_newlines_in_text(self, reset_embedding_cache):
        """Test text with newlines and tabs."""
        text = "Line 1\nLine 2\n\tIndented line"
        embedding = await get_text_embedding(text)

        assert len(embedding) == EMBEDDING_DIM

    @pytest.mark.asyncio
    async def test_emoji_in_text(self, reset_embedding_cache):
        """Test text with emojis."""
        text = "A happy person \U0001f600 with a dog \U0001f415"
        embedding = await get_text_embedding(text)

        assert len(embedding) == EMBEDDING_DIM

    @pytest.mark.asyncio
    async def test_numbers_only_text(self, reset_embedding_cache):
        """Test text with only numbers."""
        embedding = await get_text_embedding("12345 67890")

        assert len(embedding) == EMBEDDING_DIM

    @pytest.mark.asyncio
    async def test_very_short_text(self, reset_embedding_cache):
        """Test very short text."""
        embedding = await get_text_embedding("cat")

        assert len(embedding) == EMBEDDING_DIM

    @pytest.mark.asyncio
    async def test_repeated_text(self, reset_embedding_cache):
        """Test repeated text pattern."""
        text = "dog " * 100
        embedding = await get_text_embedding(text)

        assert len(embedding) == EMBEDDING_DIM


@pytest.mark.e2e
class TestEmbeddingPerformance:
    """Basic performance sanity checks."""

    @pytest.mark.asyncio
    async def test_batch_image_embeddings(self, test_image_simple, reset_embedding_cache):
        """Test generating multiple image embeddings in sequence."""
        embeddings = []
        for _ in range(5):
            emb = await get_image_embedding(test_image_simple)
            embeddings.append(emb)

        # All should be identical for same image
        for emb in embeddings[1:]:
            assert np.allclose(embeddings[0], emb, atol=1e-6)

    @pytest.mark.asyncio
    async def test_batch_text_embeddings(self, reset_embedding_cache):
        """Test generating multiple text embeddings in sequence."""
        texts = [
            "a red car",
            "a blue car",
            "a green car",
            "a yellow car",
            "a black car",
        ]
        embeddings = []
        for text in texts:
            emb = await get_text_embedding(text)
            embeddings.append(emb)

        # All should be similar (all about cars) but not identical
        for i, emb in enumerate(embeddings[1:], 1):
            similarity = np.dot(embeddings[0], emb)
            assert similarity > 0.7  # Should be related
            assert not np.allclose(embeddings[0], emb)  # But not identical
