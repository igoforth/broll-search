"""Tests for transcription service."""

import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import torch

from src.services.transcription import (
    transcribe_audio,
    _transcribe_audio_sync,
    _extract_audio,
    _get_model,
)


class TestExtractAudio:
    """Tests for _extract_audio function."""

    def test_extract_audio_success(self, tmp_path):
        """Test successful audio extraction."""
        video_path = tmp_path / "test.mp4"
        output_path = tmp_path / "output.wav"

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)

            result = _extract_audio(video_path, output_path)

            assert result is True
            mock_run.assert_called_once()
            call_args = mock_run.call_args[0][0]
            assert "ffmpeg" in call_args
            assert "-vn" in call_args  # No video
            assert "-ar" in call_args  # Sample rate
            assert "16000" in call_args  # 16kHz

    def test_extract_audio_failure(self, tmp_path):
        """Test audio extraction failure."""
        video_path = tmp_path / "test.mp4"
        output_path = tmp_path / "output.wav"

        with patch("subprocess.run") as mock_run:
            mock_run.side_effect = subprocess.CalledProcessError(
                1, "ffmpeg", stderr="Error"
            )

            result = _extract_audio(video_path, output_path)

            assert result is False


class TestGetModel:
    """Tests for _get_model function."""

    @pytest.fixture(autouse=True)
    def reset_model_cache(self):
        """Reset the global model cache before each test."""
        import src.services.transcription as trans

        trans._model = None
        trans._processor = None
        trans._device = None
        yield

    def test_model_lazy_loading(self):
        """Test that model is loaded on first call."""
        mock_model = MagicMock()
        mock_processor = MagicMock()

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ) as mock_model_load,
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ) as mock_proc_load,
        ):
            model, processor, device = _get_model()

            mock_model_load.assert_called_once()
            mock_proc_load.assert_called_once()
            assert device == "cpu"  # Always CPU for Voxtral

    def test_model_caching(self):
        """Test that model is cached on subsequent calls."""
        mock_model = MagicMock()
        mock_processor = MagicMock()

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ) as mock_model_load,
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ),
        ):
            _get_model()
            _get_model()

            assert mock_model_load.call_count == 1


class TestTranscribeAudio:
    """Tests for transcribe_audio function."""

    @pytest.fixture(autouse=True)
    def reset_model_cache(self):
        """Reset the global model cache before each test."""
        import src.services.transcription as trans

        trans._model = None
        trans._processor = None
        trans._device = None
        yield

    @pytest.mark.asyncio
    async def test_transcribe_audio_async_wrapper(self, tmp_path):
        """Test async wrapper calls sync function."""
        audio_path = tmp_path / "test.wav"
        audio_path.touch()

        with patch(
            "src.services.transcription._transcribe_audio_sync",
            return_value="Hello world",
        ):
            result = await transcribe_audio(audio_path)
            assert result == "Hello world"

    def test_transcribe_audio_file(self, tmp_path):
        """Test transcription of audio file."""
        audio_path = tmp_path / "test.wav"
        audio_path.touch()

        mock_model = MagicMock()
        mock_processor = MagicMock()

        mock_inputs = MagicMock()
        mock_inputs.to = MagicMock(return_value=mock_inputs)
        mock_inputs.input_ids = MagicMock()
        mock_inputs.input_ids.shape = (1, 100)
        mock_processor.apply_transcription_request.return_value = mock_inputs

        mock_outputs = torch.tensor([[1, 2, 3, 4, 5]])
        mock_model.generate = MagicMock(return_value=mock_outputs)

        mock_processor.batch_decode = MagicMock(return_value=["Hello world"])

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ),
        ):
            result = _transcribe_audio_sync(audio_path)

            assert result == "Hello world"

    def test_transcribe_video_file_extracts_audio(self, tmp_path):
        """Test that video files have audio extracted first."""
        video_path = tmp_path / "test.mp4"
        video_path.touch()

        mock_model = MagicMock()
        mock_processor = MagicMock()

        mock_inputs = MagicMock()
        mock_inputs.to = MagicMock(return_value=mock_inputs)
        mock_inputs.input_ids = MagicMock()
        mock_inputs.input_ids.shape = (1, 100)
        mock_processor.apply_transcription_request.return_value = mock_inputs

        mock_outputs = torch.tensor([[1, 2, 3, 4, 5]])
        mock_model.generate = MagicMock(return_value=mock_outputs)

        mock_processor.batch_decode = MagicMock(return_value=["Transcribed text"])

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.transcription._extract_audio", return_value=True
            ) as mock_extract,
        ):
            result = _transcribe_audio_sync(video_path)

            mock_extract.assert_called_once()
            assert result == "Transcribed text"

    def test_transcribe_video_extraction_failure(self, tmp_path):
        """Test transcription when audio extraction fails."""
        video_path = tmp_path / "test.mp4"
        video_path.touch()

        mock_model = MagicMock()
        mock_processor = MagicMock()

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.transcription._extract_audio", return_value=False
            ),
        ):
            result = _transcribe_audio_sync(video_path)

            assert result == ""

    def test_transcribe_with_language_parameter(self, tmp_path):
        """Test transcription with language parameter."""
        audio_path = tmp_path / "test.wav"
        audio_path.touch()

        mock_model = MagicMock()
        mock_processor = MagicMock()

        mock_inputs = MagicMock()
        mock_inputs.to = MagicMock(return_value=mock_inputs)
        mock_inputs.input_ids = MagicMock()
        mock_inputs.input_ids.shape = (1, 100)
        mock_processor.apply_transcription_request.return_value = mock_inputs

        mock_outputs = torch.tensor([[1, 2, 3, 4, 5]])
        mock_model.generate = MagicMock(return_value=mock_outputs)

        mock_processor.batch_decode = MagicMock(return_value=["Bonjour"])

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ),
        ):
            result = _transcribe_audio_sync(audio_path, language="fr")

            # Verify language was passed
            call_kwargs = mock_processor.apply_transcription_request.call_args.kwargs
            assert call_kwargs["language"] == "fr"

    def test_transcribe_strips_whitespace(self, tmp_path):
        """Test that transcription result is stripped."""
        audio_path = tmp_path / "test.wav"
        audio_path.touch()

        mock_model = MagicMock()
        mock_processor = MagicMock()

        mock_inputs = MagicMock()
        mock_inputs.to = MagicMock(return_value=mock_inputs)
        mock_inputs.input_ids = MagicMock()
        mock_inputs.input_ids.shape = (1, 100)
        mock_processor.apply_transcription_request.return_value = mock_inputs

        mock_outputs = torch.tensor([[1, 2, 3, 4, 5]])
        mock_model.generate = MagicMock(return_value=mock_outputs)

        mock_processor.batch_decode = MagicMock(return_value=["  Hello world  \n"])

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ),
        ):
            result = _transcribe_audio_sync(audio_path)

            assert result == "Hello world"


class TestTranscriptionEdgeCases:
    """Edge cases and unconventional scenarios."""

    @pytest.fixture(autouse=True)
    def reset_model_cache(self):
        """Reset the global model cache before each test."""
        import src.services.transcription as trans

        trans._model = None
        trans._processor = None
        trans._device = None
        yield

    def test_transcribe_empty_result(self, tmp_path):
        """Test transcription returning empty result."""
        audio_path = tmp_path / "test.wav"
        audio_path.touch()

        mock_model = MagicMock()
        mock_processor = MagicMock()

        mock_inputs = MagicMock()
        mock_inputs.to = MagicMock(return_value=mock_inputs)
        mock_inputs.input_ids = MagicMock()
        mock_inputs.input_ids.shape = (1, 100)
        mock_processor.apply_transcription_request.return_value = mock_inputs

        mock_outputs = torch.tensor([[1, 2, 3, 4, 5]])
        mock_model.generate = MagicMock(return_value=mock_outputs)

        mock_processor.batch_decode = MagicMock(return_value=[])

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ),
        ):
            result = _transcribe_audio_sync(audio_path)

            assert result == ""

    def test_transcribe_various_video_formats(self, tmp_path):
        """Test transcription recognizes various video formats."""
        video_formats = [".mp4", ".m4v", ".mov", ".webm", ".mkv", ".avi"]

        mock_model = MagicMock()
        mock_processor = MagicMock()

        mock_inputs = MagicMock()
        mock_inputs.to = MagicMock(return_value=mock_inputs)
        mock_inputs.input_ids = MagicMock()
        mock_inputs.input_ids.shape = (1, 100)
        mock_processor.apply_transcription_request.return_value = mock_inputs

        mock_outputs = torch.tensor([[1, 2, 3, 4, 5]])
        mock_model.generate = MagicMock(return_value=mock_outputs)
        mock_processor.batch_decode = MagicMock(return_value=["text"])

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.transcription._extract_audio", return_value=True
            ) as mock_extract,
        ):
            for ext in video_formats:
                mock_extract.reset_mock()
                video_path = tmp_path / f"video{ext}"
                video_path.touch()

                _transcribe_audio_sync(video_path)

                mock_extract.assert_called_once()

    def test_transcribe_audio_format_no_extraction(self, tmp_path):
        """Test that audio formats don't need extraction."""
        audio_formats = [".wav", ".flac", ".mp3"]

        mock_model = MagicMock()
        mock_processor = MagicMock()

        mock_inputs = MagicMock()
        mock_inputs.to = MagicMock(return_value=mock_inputs)
        mock_inputs.input_ids = MagicMock()
        mock_inputs.input_ids.shape = (1, 100)
        mock_processor.apply_transcription_request.return_value = mock_inputs

        mock_outputs = torch.tensor([[1, 2, 3, 4, 5]])
        mock_model.generate = MagicMock(return_value=mock_outputs)
        mock_processor.batch_decode = MagicMock(return_value=["text"])

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.transcription._extract_audio"
            ) as mock_extract,
        ):
            for ext in audio_formats:
                mock_extract.reset_mock()
                audio_path = tmp_path / f"audio{ext}"
                audio_path.touch()

                _transcribe_audio_sync(audio_path)

                mock_extract.assert_not_called()

    def test_transcribe_uppercase_extension(self, tmp_path):
        """Test transcription with uppercase extension."""
        video_path = tmp_path / "test.MP4"
        video_path.touch()

        mock_model = MagicMock()
        mock_processor = MagicMock()

        mock_inputs = MagicMock()
        mock_inputs.to = MagicMock(return_value=mock_inputs)
        mock_inputs.input_ids = MagicMock()
        mock_inputs.input_ids.shape = (1, 100)
        mock_processor.apply_transcription_request.return_value = mock_inputs

        mock_outputs = torch.tensor([[1, 2, 3, 4, 5]])
        mock_model.generate = MagicMock(return_value=mock_outputs)
        mock_processor.batch_decode = MagicMock(return_value=["text"])

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.transcription._extract_audio", return_value=True
            ) as mock_extract,
        ):
            _transcribe_audio_sync(video_path)

            # Should still extract audio (uppercase is handled)
            mock_extract.assert_called_once()

    def test_transcribe_temp_file_cleanup(self, tmp_path):
        """Test that temporary audio file is cleaned up."""
        video_path = tmp_path / "test.mp4"
        video_path.touch()

        mock_model = MagicMock()
        mock_processor = MagicMock()

        mock_inputs = MagicMock()
        mock_inputs.to = MagicMock(return_value=mock_inputs)
        mock_inputs.input_ids = MagicMock()
        mock_inputs.input_ids.shape = (1, 100)
        mock_processor.apply_transcription_request.return_value = mock_inputs

        mock_outputs = torch.tensor([[1, 2, 3, 4, 5]])
        mock_model.generate = MagicMock(return_value=mock_outputs)
        mock_processor.batch_decode = MagicMock(return_value=["text"])

        extracted_paths = []

        def capture_extract(video, output):
            output.touch()
            extracted_paths.append(output)
            return True

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ),
            patch(
                "src.services.transcription._extract_audio",
                side_effect=capture_extract,
            ),
        ):
            _transcribe_audio_sync(video_path)

            # Temp file should be cleaned up
            for path in extracted_paths:
                assert not path.exists()

    def test_transcribe_unicode_in_result(self, tmp_path):
        """Test transcription with unicode characters in result."""
        audio_path = tmp_path / "test.wav"
        audio_path.touch()

        mock_model = MagicMock()
        mock_processor = MagicMock()

        mock_inputs = MagicMock()
        mock_inputs.to = MagicMock(return_value=mock_inputs)
        mock_inputs.input_ids = MagicMock()
        mock_inputs.input_ids.shape = (1, 100)
        mock_processor.apply_transcription_request.return_value = mock_inputs

        mock_outputs = torch.tensor([[1, 2, 3, 4, 5]])
        mock_model.generate = MagicMock(return_value=mock_outputs)

        unicode_text = "\u4e2d\u6587\u8bed\u97f3 \U0001f600 caf\u00e9"
        mock_processor.batch_decode = MagicMock(return_value=[unicode_text])

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ),
        ):
            result = _transcribe_audio_sync(audio_path)

            assert result == unicode_text

    def test_transcribe_model_generation_error(self, tmp_path):
        """Test handling of model generation error."""
        audio_path = tmp_path / "test.wav"
        audio_path.touch()

        mock_model = MagicMock()
        mock_processor = MagicMock()

        mock_inputs = MagicMock()
        mock_inputs.to = MagicMock(return_value=mock_inputs)
        mock_inputs.input_ids = MagicMock()
        mock_inputs.input_ids.shape = (1, 100)
        mock_processor.apply_transcription_request.return_value = mock_inputs

        mock_model.generate = MagicMock(side_effect=Exception("Model error"))

        with (
            patch(
                "src.services.transcription.VoxtralForConditionalGeneration.from_pretrained",
                return_value=mock_model,
            ),
            patch(
                "src.services.transcription.VoxtralProcessor.from_pretrained",
                return_value=mock_processor,
            ),
        ):
            with pytest.raises(Exception, match="Model error"):
                _transcribe_audio_sync(audio_path)
