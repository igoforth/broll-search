"""Tests for the embedding service."""

import io
from pathlib import Path
from unittest.mock import MagicMock, patch, AsyncMock

import numpy as np
import pytest
import torch
from PIL import Image

from src.services.embedding import (
    get_image_embedding,
    get_text_embedding,
    get_image_embedding_from_bytes,
    _get_image_embedding_sync,
    _get_text_embedding_sync,
    _get_image_embedding_from_bytes_sync,
    _get_model,
)


class TestEmbeddingDimensions:
    """Test embedding dimension and normalization properties."""

    @pytest.fixture(autouse=True)
    def reset_model_cache(self):
        """Reset the global model cache before each test."""
        import src.services.embedding as emb

        emb._model = None
        emb._image_processor = None
        emb._tokenizer = None
        emb._device = None
        yield

    def test_embedding_is_unit_normalized(self, temp_image_file, mock_siglip_model):
        """Test that returned embeddings are L2 normalized."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            # Mock the processor to return proper input format
            mock_inputs = MagicMock()
            mock_inputs.to = MagicMock(return_value={"pixel_values": torch.randn(1, 3, 384, 384)})
            mock_processor.return_value = mock_inputs

            # Mock model output
            mock_output = torch.randn(1152)
            mock_model.get_image_features = MagicMock(return_value=[mock_output])

            embedding = _get_image_embedding_sync(temp_image_file)

            # Check normalization
            norm = np.linalg.norm(embedding)
            assert np.isclose(norm, 1.0, atol=1e-5), f"Embedding norm should be 1.0, got {norm}"


class TestGetImageEmbedding:
    """Tests for get_image_embedding function."""

    @pytest.fixture(autouse=True)
    def reset_model_cache(self):
        """Reset the global model cache before each test."""
        import src.services.embedding as emb

        emb._model = None
        emb._image_processor = None
        emb._tokenizer = None
        emb._device = None
        yield

    @pytest.mark.asyncio
    async def test_image_embedding_async_wrapper(self, temp_image_file):
        """Test that async wrapper calls sync function in thread."""
        mock_result = [0.1] * 1152

        with patch(
            "src.services.embedding._get_image_embedding_sync", return_value=mock_result
        ):
            result = await get_image_embedding(temp_image_file)
            assert result == mock_result

    def test_image_embedding_invalid_file(self, mock_siglip_model, tmp_path):
        """Test embedding with non-existent file raises error."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            nonexistent = tmp_path / "nonexistent.jpg"
            with pytest.raises(FileNotFoundError):
                _get_image_embedding_sync(nonexistent)

    def test_image_embedding_corrupted_file(self, tmp_path, mock_siglip_model):
        """Test embedding with corrupted image file."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            corrupted = tmp_path / "corrupted.jpg"
            corrupted.write_bytes(b"not a valid image")

            with pytest.raises(Exception):  # PIL will raise various exceptions
                _get_image_embedding_sync(corrupted)


class TestGetTextEmbedding:
    """Tests for get_text_embedding function."""

    @pytest.fixture(autouse=True)
    def reset_model_cache(self):
        """Reset the global model cache before each test."""
        import src.services.embedding as emb

        emb._model = None
        emb._image_processor = None
        emb._tokenizer = None
        emb._device = None
        yield

    @pytest.mark.asyncio
    async def test_text_embedding_async_wrapper(self):
        """Test that async wrapper calls sync function in thread."""
        mock_result = [0.1] * 1152

        with patch(
            "src.services.embedding._get_text_embedding_sync", return_value=mock_result
        ):
            result = await get_text_embedding("test query")
            assert result == mock_result

    def test_text_embedding_empty_string(self, mock_siglip_model):
        """Test embedding with empty string."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            # Mock tokenizer and model output
            mock_inputs = MagicMock()
            mock_inputs.to = MagicMock(return_value={})
            mock_tokenizer.return_value = mock_inputs

            mock_output = torch.randn(1152)
            mock_model.get_text_features = MagicMock(return_value=[mock_output])

            # Should not raise, just return embedding
            embedding = _get_text_embedding_sync("")
            assert len(embedding) == 1152

    def test_text_embedding_very_long_text(self, mock_siglip_model):
        """Test embedding with text exceeding max_length (64 tokens)."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            mock_inputs = MagicMock()
            mock_inputs.to = MagicMock(return_value={})
            mock_tokenizer.return_value = mock_inputs

            mock_output = torch.randn(1152)
            mock_model.get_text_features = MagicMock(return_value=[mock_output])

            very_long_text = "word " * 1000  # Way more than 64 tokens
            embedding = _get_text_embedding_sync(very_long_text)
            assert len(embedding) == 1152

    def test_text_embedding_unicode_characters(self, mock_siglip_model):
        """Test embedding with various unicode characters."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            mock_inputs = MagicMock()
            mock_inputs.to = MagicMock(return_value={})
            mock_tokenizer.return_value = mock_inputs

            mock_output = torch.randn(1152)
            mock_model.get_text_features = MagicMock(return_value=[mock_output])

            unicode_text = "\u4e2d\u6587\u6d4b\u8bd5 \U0001f600 \u00e9\u00e0\u00fc"  # Chinese + emoji + accented chars
            embedding = _get_text_embedding_sync(unicode_text)
            assert len(embedding) == 1152


class TestGetImageEmbeddingFromBytes:
    """Tests for get_image_embedding_from_bytes function."""

    @pytest.fixture(autouse=True)
    def reset_model_cache(self):
        """Reset the global model cache before each test."""
        import src.services.embedding as emb

        emb._model = None
        emb._image_processor = None
        emb._tokenizer = None
        emb._device = None
        yield

    @pytest.mark.asyncio
    async def test_bytes_embedding_async_wrapper(self):
        """Test that async wrapper calls sync function in thread."""
        mock_result = [0.1] * 1152

        with patch(
            "src.services.embedding._get_image_embedding_from_bytes_sync",
            return_value=mock_result,
        ):
            # Create valid image bytes
            img = Image.new("RGB", (100, 100), color="blue")
            buf = io.BytesIO()
            img.save(buf, format="JPEG")
            image_bytes = buf.getvalue()

            result = await get_image_embedding_from_bytes(image_bytes)
            assert result == mock_result

    def test_bytes_embedding_invalid_bytes(self, mock_siglip_model):
        """Test embedding with invalid image bytes."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            invalid_bytes = b"not an image at all"
            with pytest.raises(Exception):
                _get_image_embedding_from_bytes_sync(invalid_bytes)

    def test_bytes_embedding_empty_bytes(self, mock_siglip_model):
        """Test embedding with empty bytes."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            with pytest.raises(Exception):
                _get_image_embedding_from_bytes_sync(b"")

    def test_bytes_embedding_different_formats(self, mock_siglip_model):
        """Test embedding works with different image formats."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            mock_inputs = MagicMock()
            mock_inputs.to = MagicMock(return_value={})
            mock_processor.return_value = mock_inputs

            mock_output = torch.randn(1152)
            mock_model.get_image_features = MagicMock(return_value=[mock_output])

            for fmt in ["JPEG", "PNG", "BMP"]:
                img = Image.new("RGB", (100, 100), color="green")
                buf = io.BytesIO()
                img.save(buf, format=fmt)
                image_bytes = buf.getvalue()

                embedding = _get_image_embedding_from_bytes_sync(image_bytes)
                assert len(embedding) == 1152


class TestModelCaching:
    """Tests for model lazy-loading and caching."""

    @pytest.fixture(autouse=True)
    def reset_model_cache(self):
        """Reset the global model cache before each test."""
        import src.services.embedding as emb

        emb._model = None
        emb._image_processor = None
        emb._tokenizer = None
        emb._device = None
        yield

    def test_model_lazy_loading(self, mock_siglip_model):
        """Test that model is loaded only on first call."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ) as model_patch,
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            # First call should load model
            _get_model()
            assert model_patch.call_count == 1

            # Second call should use cached model
            _get_model()
            assert model_patch.call_count == 1

    def test_device_selection_cuda(self, mock_siglip_model):
        """Test that CUDA is selected when available."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=True),
        ):
            _, _, _, device = _get_model()
            assert device == "cuda"

    def test_device_selection_cpu_fallback(self, mock_siglip_model):
        """Test that CPU is selected when CUDA not available."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            _, _, _, device = _get_model()
            assert device == "cpu"


class TestEmbeddingEdgeCases:
    """Edge cases and unconventional scenarios."""

    @pytest.fixture(autouse=True)
    def reset_model_cache(self):
        """Reset the global model cache before each test."""
        import src.services.embedding as emb

        emb._model = None
        emb._image_processor = None
        emb._tokenizer = None
        emb._device = None
        yield

    def test_grayscale_image_converted_to_rgb(self, tmp_path, mock_siglip_model):
        """Test that grayscale images are converted to RGB."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        # Create grayscale image
        img = Image.new("L", (100, 100), color=128)  # Grayscale
        img_path = tmp_path / "grayscale.jpg"
        img.save(img_path)

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            mock_inputs = MagicMock()
            mock_inputs.to = MagicMock(return_value={})
            mock_processor.return_value = mock_inputs

            mock_output = torch.randn(1152)
            mock_model.get_image_features = MagicMock(return_value=[mock_output])

            # Should convert to RGB without error
            embedding = _get_image_embedding_sync(img_path)
            assert len(embedding) == 1152

    def test_rgba_image_converted_to_rgb(self, tmp_path, mock_siglip_model):
        """Test that RGBA images are converted to RGB."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        # Create RGBA image with transparency
        img = Image.new("RGBA", (100, 100), color=(255, 0, 0, 128))
        img_path = tmp_path / "rgba.png"
        img.save(img_path)

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            mock_inputs = MagicMock()
            mock_inputs.to = MagicMock(return_value={})
            mock_processor.return_value = mock_inputs

            mock_output = torch.randn(1152)
            mock_model.get_image_features = MagicMock(return_value=[mock_output])

            # Should convert to RGB without error
            embedding = _get_image_embedding_sync(img_path)
            assert len(embedding) == 1152

    def test_very_small_image(self, tmp_path, mock_siglip_model):
        """Test embedding with 1x1 pixel image."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        img = Image.new("RGB", (1, 1), color="red")
        img_path = tmp_path / "tiny.jpg"
        img.save(img_path)

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            mock_inputs = MagicMock()
            mock_inputs.to = MagicMock(return_value={})
            mock_processor.return_value = mock_inputs

            mock_output = torch.randn(1152)
            mock_model.get_image_features = MagicMock(return_value=[mock_output])

            # Should handle tiny image
            embedding = _get_image_embedding_sync(img_path)
            assert len(embedding) == 1152

    def test_very_large_image(self, tmp_path, mock_siglip_model):
        """Test embedding with very large image."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        # Create 10000x10000 image (100 megapixels)
        img = Image.new("RGB", (10000, 10000), color="blue")
        img_path = tmp_path / "huge.jpg"
        img.save(img_path)

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            mock_inputs = MagicMock()
            mock_inputs.to = MagicMock(return_value={})
            mock_processor.return_value = mock_inputs

            mock_output = torch.randn(1152)
            mock_model.get_image_features = MagicMock(return_value=[mock_output])

            # Should handle large image (processor will resize)
            embedding = _get_image_embedding_sync(img_path)
            assert len(embedding) == 1152

    def test_text_with_only_whitespace(self, mock_siglip_model):
        """Test embedding with whitespace-only text."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            mock_inputs = MagicMock()
            mock_inputs.to = MagicMock(return_value={})
            mock_tokenizer.return_value = mock_inputs

            mock_output = torch.randn(1152)
            mock_model.get_text_features = MagicMock(return_value=[mock_output])

            embedding = _get_text_embedding_sync("   \t\n   ")
            assert len(embedding) == 1152

    def test_text_with_special_tokens(self, mock_siglip_model):
        """Test embedding with text containing potential special tokens."""
        mock_model, mock_processor, mock_tokenizer = mock_siglip_model

        with (
            patch(
                "src.services.embedding.SiglipModel.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.embedding.SiglipImageProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.embedding.GemmaTokenizerFast.from_pretrained",
                return_value=mock_tokenizer,
            ),
            patch("src.services.embedding.torch.cuda.is_available", return_value=False),
        ):
            mock_inputs = MagicMock()
            mock_inputs.to = MagicMock(return_value={})
            mock_tokenizer.return_value = mock_inputs

            mock_output = torch.randn(1152)
            mock_model.get_text_features = MagicMock(return_value=[mock_output])

            # Text with potential special tokens
            text = "[CLS] <s> </s> [SEP] [PAD] <unk> [MASK]"
            embedding = _get_text_embedding_sync(text)
            assert len(embedding) == 1152
