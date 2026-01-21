"""Tests for video processing service."""

import json
import subprocess
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.services.video import (
    get_video_metadata,
    extract_keyframe,
    extract_scene_clip,
    _get_metadata_sync,
    _extract_keyframe_sync,
    _extract_scene_clip_sync,
)


class TestGetVideoMetadata:
    """Tests for get_video_metadata function."""

    @pytest.mark.asyncio
    async def test_metadata_async_wrapper(self, tmp_path):
        """Test async wrapper calls sync function."""
        video_path = tmp_path / "test.mp4"
        mock_result = {"duration": 120.0, "frame_rate": 30.0, "resolution": "1920x1080"}

        with patch(
            "src.services.video._get_metadata_sync", return_value=mock_result
        ):
            result = await get_video_metadata(video_path)
            assert result == mock_result

    def test_metadata_extraction(self, mock_ffprobe_output):
        """Test metadata extraction from ffprobe output."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout=json.dumps(mock_ffprobe_output),
                returncode=0,
            )

            result = _get_metadata_sync(Path("/test/video.mp4"))

            assert result["duration"] == 120.5
            assert result["resolution"] == "1920x1080"
            # 30000/1001 ~ 29.97
            assert 29.9 < result["frame_rate"] < 30.0

    def test_metadata_integer_frame_rate(self):
        """Test metadata with integer frame rate."""
        ffprobe_output = {
            "format": {"duration": "60.0"},
            "streams": [
                {
                    "codec_type": "video",
                    "r_frame_rate": "24",
                    "width": 1280,
                    "height": 720,
                }
            ],
        }

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout=json.dumps(ffprobe_output),
                returncode=0,
            )

            result = _get_metadata_sync(Path("/test/video.mp4"))

            assert result["frame_rate"] == 24.0

    def test_metadata_zero_denominator_frame_rate(self):
        """Test metadata with 0 denominator in frame rate."""
        ffprobe_output = {
            "format": {"duration": "60.0"},
            "streams": [
                {
                    "codec_type": "video",
                    "r_frame_rate": "30/0",  # Invalid denominator
                    "width": 1920,
                    "height": 1080,
                }
            ],
        }

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout=json.dumps(ffprobe_output),
                returncode=0,
            )

            result = _get_metadata_sync(Path("/test/video.mp4"))

            assert result["frame_rate"] is None

    def test_metadata_no_video_stream(self):
        """Test metadata with no video stream."""
        ffprobe_output = {
            "format": {"duration": "60.0"},
            "streams": [
                {"codec_type": "audio", "sample_rate": "48000"}
            ],
        }

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout=json.dumps(ffprobe_output),
                returncode=0,
            )

            result = _get_metadata_sync(Path("/test/audio.mp3"))

            assert result["duration"] == 60.0
            assert result["frame_rate"] is None
            assert result["resolution"] is None

    def test_metadata_missing_dimensions(self):
        """Test metadata when width/height missing."""
        ffprobe_output = {
            "format": {"duration": "60.0"},
            "streams": [
                {
                    "codec_type": "video",
                    "r_frame_rate": "30/1",
                    # No width or height
                }
            ],
        }

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout=json.dumps(ffprobe_output),
                returncode=0,
            )

            result = _get_metadata_sync(Path("/test/video.mp4"))

            assert result["resolution"] is None

    def test_metadata_empty_format(self):
        """Test metadata with empty format section."""
        ffprobe_output = {
            "format": {},
            "streams": [],
        }

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout=json.dumps(ffprobe_output),
                returncode=0,
            )

            result = _get_metadata_sync(Path("/test/video.mp4"))

            assert result["duration"] == 0
            assert result["frame_rate"] is None
            assert result["resolution"] is None

    def test_metadata_ffprobe_failure(self):
        """Test metadata when ffprobe fails."""
        with patch("subprocess.run") as mock_run:
            mock_run.side_effect = subprocess.CalledProcessError(
                1, "ffprobe", stderr="Error"
            )

            with pytest.raises(subprocess.CalledProcessError):
                _get_metadata_sync(Path("/test/video.mp4"))


class TestExtractKeyframe:
    """Tests for extract_keyframe function."""

    @pytest.mark.asyncio
    async def test_keyframe_async_wrapper(self, tmp_path, mock_settings):
        """Test async wrapper calls sync function."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()
        expected_path = Path("/tmp/keyframe.jpg")

        with (
            patch("src.services.video.settings", mock_settings),
            patch(
                "src.services.video._extract_keyframe_sync",
                return_value=expected_path,
            ),
        ):
            result = await extract_keyframe(video_path, 0.0, 10.0, video_id, 0)
            assert result == expected_path

    def test_keyframe_position_middle(self, tmp_path, mock_settings):
        """Test keyframe extraction at middle position."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.keyframe_position = "middle"
        mock_settings.thumbnail_path = tmp_path / "thumbnails"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)

            # Create expected output file
            mock_settings.thumbnail_path.mkdir(parents=True, exist_ok=True)
            output_path = mock_settings.thumbnail_path / f"{video_id}_0000.jpg"
            output_path.touch()

            result = _extract_keyframe_sync(video_path, 10.0, 20.0, video_id, 0)

            # Verify middle timestamp used (15.0)
            call_args = mock_run.call_args[0][0]
            ss_idx = call_args.index("-ss")
            assert call_args[ss_idx + 1] == "15.0"

    def test_keyframe_position_start(self, tmp_path, mock_settings):
        """Test keyframe extraction at start position."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.keyframe_position = "start"
        mock_settings.thumbnail_path = tmp_path / "thumbnails"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)

            mock_settings.thumbnail_path.mkdir(parents=True, exist_ok=True)
            output_path = mock_settings.thumbnail_path / f"{video_id}_0000.jpg"
            output_path.touch()

            _extract_keyframe_sync(video_path, 10.0, 20.0, video_id, 0)

            call_args = mock_run.call_args[0][0]
            ss_idx = call_args.index("-ss")
            assert call_args[ss_idx + 1] == "10.0"

    def test_keyframe_position_end(self, tmp_path, mock_settings):
        """Test keyframe extraction at end position."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.keyframe_position = "end"
        mock_settings.thumbnail_path = tmp_path / "thumbnails"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)

            mock_settings.thumbnail_path.mkdir(parents=True, exist_ok=True)
            output_path = mock_settings.thumbnail_path / f"{video_id}_0000.jpg"
            output_path.touch()

            _extract_keyframe_sync(video_path, 10.0, 20.0, video_id, 0)

            call_args = mock_run.call_args[0][0]
            ss_idx = call_args.index("-ss")
            assert call_args[ss_idx + 1] == "20.0"

    def test_keyframe_creates_output_directory(self, tmp_path, mock_settings):
        """Test that output directory is created if it doesn't exist."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.keyframe_position = "middle"
        mock_settings.thumbnail_path = tmp_path / "new_dir" / "thumbnails"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)

            _extract_keyframe_sync(video_path, 0.0, 10.0, video_id, 0)

            assert mock_settings.thumbnail_path.exists()

    def test_keyframe_ffmpeg_failure(self, tmp_path, mock_settings):
        """Test keyframe extraction when ffmpeg fails."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.keyframe_position = "middle"
        mock_settings.thumbnail_path = tmp_path / "thumbnails"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.side_effect = subprocess.CalledProcessError(
                1, "ffmpeg", stderr="Error"
            )

            with pytest.raises(subprocess.CalledProcessError):
                _extract_keyframe_sync(video_path, 0.0, 10.0, video_id, 0)

    def test_keyframe_output_file_not_created(self, tmp_path, mock_settings):
        """Test keyframe returns None when output file not created."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.keyframe_position = "middle"
        mock_settings.thumbnail_path = tmp_path / "thumbnails"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)
            # Don't create output file

            result = _extract_keyframe_sync(video_path, 0.0, 10.0, video_id, 0)

            assert result is None


class TestExtractSceneClip:
    """Tests for extract_scene_clip function."""

    @pytest.mark.asyncio
    async def test_scene_clip_async_wrapper(self, tmp_path, mock_settings):
        """Test async wrapper calls sync function."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()
        expected_path = Path("/tmp/clip.mp4")

        with (
            patch("src.services.video.settings", mock_settings),
            patch(
                "src.services.video._extract_scene_clip_sync",
                return_value=expected_path,
            ),
        ):
            result = await extract_scene_clip(
                video_path, 0.0, 10.0, video_id, 0, intermediate=True
            )
            assert result == expected_path

    def test_scene_clip_intermediate_path(self, tmp_path, mock_settings):
        """Test scene clip uses intermediate path when flag is True."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.intermediate_path = tmp_path / "intermediate"
        mock_settings.output_path = tmp_path / "output"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)

            mock_settings.intermediate_path.mkdir(parents=True, exist_ok=True)
            output_path = mock_settings.intermediate_path / f"{video_id}_0000.mp4"
            output_path.touch()

            result = _extract_scene_clip_sync(
                video_path, 0.0, 10.0, video_id, 0, intermediate=True
            )

            assert str(mock_settings.intermediate_path) in str(result)

    def test_scene_clip_output_path(self, tmp_path, mock_settings):
        """Test scene clip uses output path when intermediate is False."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.intermediate_path = tmp_path / "intermediate"
        mock_settings.output_path = tmp_path / "output"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)

            mock_settings.output_path.mkdir(parents=True, exist_ok=True)
            output_path = mock_settings.output_path / f"{video_id}_0000.mp4"
            output_path.touch()

            result = _extract_scene_clip_sync(
                video_path, 0.0, 10.0, video_id, 0, intermediate=False
            )

            assert str(mock_settings.output_path) in str(result)

    def test_scene_clip_correct_duration(self, tmp_path, mock_settings):
        """Test scene clip uses correct duration."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.output_path = tmp_path / "output"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)

            mock_settings.output_path.mkdir(parents=True, exist_ok=True)
            output_path = mock_settings.output_path / f"{video_id}_0000.mp4"
            output_path.touch()

            _extract_scene_clip_sync(
                video_path, 10.5, 25.75, video_id, 0, intermediate=False
            )

            call_args = mock_run.call_args[0][0]
            t_idx = call_args.index("-t")
            # Duration should be 25.75 - 10.5 = 15.25
            assert call_args[t_idx + 1] == "15.25"

    def test_scene_clip_scene_index_formatting(self, tmp_path, mock_settings):
        """Test scene clip filename has zero-padded scene index."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.output_path = tmp_path / "output"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)

            mock_settings.output_path.mkdir(parents=True, exist_ok=True)
            output_path = mock_settings.output_path / f"{video_id}_0042.mp4"
            output_path.touch()

            result = _extract_scene_clip_sync(
                video_path, 0.0, 10.0, video_id, 42, intermediate=False
            )

            assert "_0042.mp4" in str(result)


class TestVideoEdgeCases:
    """Edge cases and unconventional scenarios."""

    def test_metadata_with_very_long_video(self):
        """Test metadata with extremely long video duration."""
        ffprobe_output = {
            "format": {"duration": "36000000"},  # 10000 hours
            "streams": [
                {
                    "codec_type": "video",
                    "r_frame_rate": "30/1",
                    "width": 1920,
                    "height": 1080,
                }
            ],
        }

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout=json.dumps(ffprobe_output),
                returncode=0,
            )

            result = _get_metadata_sync(Path("/test/video.mp4"))

            assert result["duration"] == 36000000

    def test_metadata_with_non_standard_resolution(self):
        """Test metadata with non-standard resolution."""
        ffprobe_output = {
            "format": {"duration": "60.0"},
            "streams": [
                {
                    "codec_type": "video",
                    "r_frame_rate": "30/1",
                    "width": 12345,
                    "height": 6789,
                }
            ],
        }

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout=json.dumps(ffprobe_output),
                returncode=0,
            )

            result = _get_metadata_sync(Path("/test/video.mp4"))

            assert result["resolution"] == "12345x6789"

    def test_metadata_with_fractional_duration(self):
        """Test metadata with fractional duration."""
        ffprobe_output = {
            "format": {"duration": "123.456789012345"},
            "streams": [],
        }

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout=json.dumps(ffprobe_output),
                returncode=0,
            )

            result = _get_metadata_sync(Path("/test/video.mp4"))

            assert abs(result["duration"] - 123.456789012345) < 0.000001

    def test_keyframe_with_zero_duration_scene(self, tmp_path, mock_settings):
        """Test keyframe extraction when start_time equals end_time."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.keyframe_position = "middle"
        mock_settings.thumbnail_path = tmp_path / "thumbnails"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)

            mock_settings.thumbnail_path.mkdir(parents=True, exist_ok=True)
            output_path = mock_settings.thumbnail_path / f"{video_id}_0000.jpg"
            output_path.touch()

            # start_time == end_time
            _extract_keyframe_sync(video_path, 5.0, 5.0, video_id, 0)

            call_args = mock_run.call_args[0][0]
            ss_idx = call_args.index("-ss")
            assert call_args[ss_idx + 1] == "5.0"

    def test_scene_clip_with_very_short_duration(self, tmp_path, mock_settings):
        """Test scene clip with very short duration (milliseconds)."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.output_path = tmp_path / "output"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)

            mock_settings.output_path.mkdir(parents=True, exist_ok=True)
            output_path = mock_settings.output_path / f"{video_id}_0000.mp4"
            output_path.touch()

            # 10 milliseconds
            _extract_scene_clip_sync(
                video_path, 0.0, 0.010, video_id, 0, intermediate=False
            )

            call_args = mock_run.call_args[0][0]
            t_idx = call_args.index("-t")
            assert call_args[t_idx + 1] == "0.01"

    def test_keyframe_with_negative_times(self, tmp_path, mock_settings):
        """Test keyframe extraction with negative time values."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.keyframe_position = "middle"
        mock_settings.thumbnail_path = tmp_path / "thumbnails"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)

            mock_settings.thumbnail_path.mkdir(parents=True, exist_ok=True)
            output_path = mock_settings.thumbnail_path / f"{video_id}_0000.jpg"
            output_path.touch()

            # Negative times (edge case, ffmpeg will handle)
            _extract_keyframe_sync(video_path, -5.0, 5.0, video_id, 0)

            call_args = mock_run.call_args[0][0]
            ss_idx = call_args.index("-ss")
            assert call_args[ss_idx + 1] == "0.0"  # Middle of -5 and 5

    def test_scene_clip_max_scene_index(self, tmp_path, mock_settings):
        """Test scene clip with maximum scene index."""
        video_path = tmp_path / "test.mp4"
        video_id = uuid.uuid4()

        mock_settings.output_path = tmp_path / "output"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)

            mock_settings.output_path.mkdir(parents=True, exist_ok=True)
            output_path = mock_settings.output_path / f"{video_id}_9999.mp4"
            output_path.touch()

            result = _extract_scene_clip_sync(
                video_path, 0.0, 10.0, video_id, 9999, intermediate=False
            )

            assert "_9999.mp4" in str(result)

    def test_metadata_multiple_video_streams(self):
        """Test metadata with multiple video streams (uses first)."""
        ffprobe_output = {
            "format": {"duration": "60.0"},
            "streams": [
                {
                    "codec_type": "video",
                    "r_frame_rate": "30/1",
                    "width": 1920,
                    "height": 1080,
                },
                {
                    "codec_type": "video",
                    "r_frame_rate": "60/1",
                    "width": 3840,
                    "height": 2160,
                },
            ],
        }

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout=json.dumps(ffprobe_output),
                returncode=0,
            )

            result = _get_metadata_sync(Path("/test/video.mp4"))

            # Should use first video stream
            assert result["resolution"] == "1920x1080"
            assert result["frame_rate"] == 30.0

    def test_keyframe_unicode_path(self, tmp_path, mock_settings):
        """Test keyframe extraction with unicode characters in path."""
        video_path = tmp_path / "\u4e2d\u6587\u89c6\u9891.mp4"
        video_path.touch()
        video_id = uuid.uuid4()

        mock_settings.keyframe_position = "middle"
        mock_settings.thumbnail_path = tmp_path / "thumbnails"

        with (
            patch("src.services.video.settings", mock_settings),
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = MagicMock(returncode=0)

            mock_settings.thumbnail_path.mkdir(parents=True, exist_ok=True)
            output_path = mock_settings.thumbnail_path / f"{video_id}_0000.jpg"
            output_path.touch()

            result = _extract_keyframe_sync(video_path, 0.0, 10.0, video_id, 0)

            # Should handle unicode path
            assert result is not None
