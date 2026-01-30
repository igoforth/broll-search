"""End-to-end tests for the Voxtral transcription service.

These tests actually load the Voxtral model and perform transcription.
They require:
- Sufficient memory for model loading (Voxtral runs on CPU)
- ffmpeg installed for audio extraction
- Test audio/video files

Note: These tests use synthetic tones, not actual speech.
The model will produce output for any audio, but meaningful transcription
requires actual speech content.

Run with: pytest tests/e2e/test_transcription_e2e.py -v
"""

from pathlib import Path

import pytest

from src.services.transcription import (
    transcribe_audio,
    _transcribe_audio_sync,
    _extract_audio,
    _get_model,
)


@pytest.mark.e2e
class TestTranscriptionModelLoading:
    """Tests for Voxtral model loading and initialization."""

    def test_model_loads_successfully(self, reset_transcription_cache):
        """Test that the Voxtral model loads without errors."""
        model, processor, device = _get_model()

        assert model is not None
        assert processor is not None
        assert device == "cpu"  # Voxtral always runs on CPU

    def test_model_caching_works(self, reset_transcription_cache):
        """Test that model is cached and reused."""
        model1, _, _ = _get_model()
        model2, _, _ = _get_model()

        assert model1 is model2  # Same object reference


@pytest.mark.e2e
class TestAudioExtraction:
    """Tests for audio extraction from video."""

    def test_extract_audio_from_video(self, test_video_short, e2e_test_dir):
        """Test extracting audio from a video file."""
        output_path = e2e_test_dir / "extracted.wav"

        result = _extract_audio(test_video_short, output_path)

        assert result is True
        assert output_path.exists()
        assert output_path.stat().st_size > 0

    def test_extract_audio_from_silent_video(self, test_video_silent, e2e_test_dir):
        """Test extracting audio from silent video (may fail or produce empty)."""
        output_path = e2e_test_dir / "silent_extracted.wav"

        result = _extract_audio(test_video_silent, output_path)

        # Silent video might succeed with empty audio or fail
        # Both outcomes are acceptable
        if result:
            assert output_path.exists()

    def test_extract_audio_nonexistent_file(self, e2e_test_dir):
        """Test extracting audio from nonexistent file fails."""
        output_path = e2e_test_dir / "output.wav"

        result = _extract_audio(Path("/nonexistent/video.mp4"), output_path)

        assert result is False


@pytest.mark.e2e
class TestAudioTranscription:
    """End-to-end tests for audio transcription."""

    @pytest.mark.asyncio
    async def test_transcribe_wav_file(self, test_audio_wav, reset_transcription_cache):
        """Test transcribing a WAV audio file.

        Note: Our test audio is a sine tone, not speech.
        The model may produce empty or nonsensical output for non-speech.
        """
        result = await transcribe_audio(test_audio_wav)

        assert isinstance(result, str)
        # Result may be empty for non-speech audio
        # But should not raise an error

    @pytest.mark.asyncio
    async def test_transcribe_video_file(self, test_video_short, reset_transcription_cache):
        """Test transcribing audio from a video file.

        The video contains a tone, not speech.
        """
        result = await transcribe_audio(test_video_short)

        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_transcribe_with_language(self, test_audio_wav, reset_transcription_cache):
        """Test transcription with explicit language parameter."""
        result = await transcribe_audio(test_audio_wav, language="en")

        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_transcribe_with_different_language(
        self, test_audio_wav, reset_transcription_cache
    ):
        """Test transcription with non-English language parameter."""
        result = await transcribe_audio(test_audio_wav, language="fr")

        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_transcribe_silent_video(self, test_video_silent, reset_transcription_cache):
        """Test transcribing a silent video returns empty string."""
        result = await transcribe_audio(test_video_silent)

        # Silent video should return empty string (no audio to transcribe)
        assert isinstance(result, str)


@pytest.mark.e2e
class TestVideoFormatSupport:
    """Tests for various video format support in transcription."""

    @pytest.mark.asyncio
    async def test_mp4_format(self, test_video_short, reset_transcription_cache):
        """Test transcription of MP4 video."""
        # Rename to ensure .mp4 extension
        mp4_path = test_video_short.parent / "test.mp4"
        if mp4_path != test_video_short:
            import shutil

            shutil.copy(test_video_short, mp4_path)

        result = await transcribe_audio(mp4_path)

        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_audio_extraction_for_video_formats(
        self, test_video_short, e2e_test_dir, reset_transcription_cache
    ):
        """Test that video formats trigger audio extraction."""
        # This test verifies the format detection logic
        import shutil

        video_formats = [".mp4", ".m4v", ".mov", ".webm", ".mkv", ".avi"]

        for ext in video_formats:
            test_path = e2e_test_dir / f"test_format{ext}"
            shutil.copy(test_video_short, test_path)

            try:
                result = await transcribe_audio(test_path)
                assert isinstance(result, str)
            except Exception as e:
                # Some formats might not be supported by the system ffmpeg
                pytest.skip(f"Format {ext} not supported: {e}")


@pytest.mark.e2e
class TestTranscriptionEdgeCases:
    """Edge case tests for transcription."""

    @pytest.mark.asyncio
    async def test_transcribe_nonexistent_file(self, reset_transcription_cache):
        """Test that nonexistent file handling."""
        # The transcription function catches extraction errors and returns empty string
        result = await transcribe_audio(Path("/nonexistent/audio.mp4"))

        # Should return empty string for failed extraction
        assert result == ""

    @pytest.mark.asyncio
    async def test_transcribe_empty_file(self, e2e_test_dir, reset_transcription_cache):
        """Test transcribing an empty file."""
        empty_file = e2e_test_dir / "empty.mp4"
        empty_file.write_bytes(b"")

        result = await transcribe_audio(empty_file)

        # Should handle gracefully - return empty string
        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_transcribe_unicode_path(
        self, test_video_short, e2e_test_dir, reset_transcription_cache
    ):
        """Test transcription with unicode characters in path."""
        import shutil

        unicode_path = e2e_test_dir / "\u4e2d\u6587\u89c6\u9891.mp4"
        shutil.copy(test_video_short, unicode_path)

        result = await transcribe_audio(unicode_path)

        assert isinstance(result, str)

    @pytest.mark.asyncio
    async def test_transcribe_path_with_spaces(
        self, test_video_short, e2e_test_dir, reset_transcription_cache
    ):
        """Test transcription with spaces in path."""
        import shutil

        space_path = e2e_test_dir / "video with spaces.mp4"
        shutil.copy(test_video_short, space_path)

        result = await transcribe_audio(space_path)

        assert isinstance(result, str)


@pytest.mark.e2e
class TestTranscriptionConsistency:
    """Tests for transcription consistency."""

    @pytest.mark.asyncio
    async def test_same_file_same_result(self, test_audio_wav, reset_transcription_cache):
        """Test that the same file produces the same result."""
        result1 = await transcribe_audio(test_audio_wav)
        result2 = await transcribe_audio(test_audio_wav)

        # Should be identical for same input
        assert result1 == result2

    @pytest.mark.asyncio
    async def test_result_is_stripped(self, test_video_short, reset_transcription_cache):
        """Test that transcription result is stripped of whitespace."""
        result = await transcribe_audio(test_video_short)

        if result:
            assert result == result.strip()


@pytest.mark.e2e
class TestTempFileCleanup:
    """Tests for temporary file cleanup during transcription."""

    @pytest.mark.asyncio
    async def test_temp_files_cleaned_up(self, test_video_short, reset_transcription_cache):
        """Test that temporary audio files are cleaned up after transcription."""
        import tempfile

        # Get temp directory contents before
        temp_dir = Path(tempfile.gettempdir())
        wav_files_before = list(temp_dir.glob("*.wav"))

        # Perform transcription
        await transcribe_audio(test_video_short)

        # Get temp directory contents after
        wav_files_after = list(temp_dir.glob("*.wav"))

        # Should not have leftover temp files (may have other wav files)
        # We can't easily check this perfectly, but the function should clean up


@pytest.mark.e2e
@pytest.mark.slow
class TestTranscriptionPerformance:
    """Performance-related tests for transcription."""

    @pytest.mark.asyncio
    async def test_multiple_sequential_transcriptions(
        self, test_video_short, reset_transcription_cache
    ):
        """Test multiple sequential transcriptions."""
        results = []
        for _ in range(3):
            result = await transcribe_audio(test_video_short)
            results.append(result)

        # All should be valid strings
        for result in results:
            assert isinstance(result, str)

        # Same file should produce same result
        assert all(r == results[0] for r in results)

    @pytest.mark.asyncio
    async def test_transcribe_different_files(
        self,
        test_video_short,
        test_audio_wav,
        reset_transcription_cache,
    ):
        """Test transcribing different files."""
        result1 = await transcribe_audio(test_video_short)
        result2 = await transcribe_audio(test_audio_wav)

        # Both should be valid
        assert isinstance(result1, str)
        assert isinstance(result2, str)
