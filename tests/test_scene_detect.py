"""Tests for scene detection service."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.services.scene_detect import detect_scenes, _detect_scenes_sync


class MockFrameTimecode:
    """Mock for SceneDetect FrameTimecode."""

    def __init__(self, seconds: float):
        self._seconds = seconds

    def get_seconds(self) -> float:
        return self._seconds


class TestDetectScenes:
    """Tests for detect_scenes function."""

    @pytest.mark.asyncio
    async def test_detect_scenes_async_wrapper(self, tmp_path):
        """Test async wrapper calls sync function."""
        video_path = tmp_path / "test.mp4"
        mock_scenes = [(0.0, 5.0), (5.0, 10.0)]

        with patch(
            "src.services.scene_detect._detect_scenes_sync",
            return_value=mock_scenes,
        ):
            result = await detect_scenes(video_path)
            assert result == mock_scenes

    def test_detect_scenes_basic(self, tmp_path, mock_settings):
        """Test basic scene detection."""
        video_path = tmp_path / "test.mp4"

        # Mock scene list returned by PySceneDetect
        mock_scene_list = [
            (MockFrameTimecode(0.0), MockFrameTimecode(5.0)),
            (MockFrameTimecode(5.0), MockFrameTimecode(10.0)),
            (MockFrameTimecode(10.0), MockFrameTimecode(15.0)),
        ]

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.get_scene_list.return_value = mock_scene_list

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video),
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector") as mock_detector,
        ):
            result = _detect_scenes_sync(video_path)

            assert len(result) == 3
            assert result[0] == (0.0, 5.0)
            assert result[1] == (5.0, 10.0)
            assert result[2] == (10.0, 15.0)

            # Verify detector was created with threshold
            mock_detector.assert_called_once_with(threshold=mock_settings.scene_threshold)

    def test_detect_scenes_uses_settings_threshold(self, tmp_path, mock_settings):
        """Test that scene detection uses threshold from settings."""
        video_path = tmp_path / "test.mp4"
        mock_settings.scene_threshold = 42.0

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.get_scene_list.return_value = []

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video),
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector") as mock_detector,
        ):
            _detect_scenes_sync(video_path)

            mock_detector.assert_called_once_with(threshold=42.0)

    def test_detect_scenes_empty_video(self, tmp_path, mock_settings):
        """Test scene detection with no scenes detected."""
        video_path = tmp_path / "test.mp4"

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.get_scene_list.return_value = []

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video),
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector"),
        ):
            result = _detect_scenes_sync(video_path)

            assert result == []

    def test_detect_scenes_single_scene(self, tmp_path, mock_settings):
        """Test scene detection with single scene (no cuts)."""
        video_path = tmp_path / "test.mp4"

        mock_scene_list = [
            (MockFrameTimecode(0.0), MockFrameTimecode(120.0)),
        ]

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.get_scene_list.return_value = mock_scene_list

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video),
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector"),
        ):
            result = _detect_scenes_sync(video_path)

            assert len(result) == 1
            assert result[0] == (0.0, 120.0)

    def test_detect_scenes_converts_path_to_string(self, tmp_path, mock_settings):
        """Test that video path is converted to string for open_video."""
        video_path = tmp_path / "test.mp4"

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.get_scene_list.return_value = []

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video) as mock_open,
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector"),
        ):
            _detect_scenes_sync(video_path)

            mock_open.assert_called_once_with(str(video_path))


class TestDetectScenesEdgeCases:
    """Edge cases and unconventional scenarios."""

    def test_detect_scenes_many_scenes(self, tmp_path, mock_settings):
        """Test scene detection with many scenes."""
        video_path = tmp_path / "test.mp4"

        # Generate 1000 scenes
        mock_scene_list = [
            (MockFrameTimecode(i * 0.5), MockFrameTimecode((i + 1) * 0.5))
            for i in range(1000)
        ]

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.get_scene_list.return_value = mock_scene_list

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video),
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector"),
        ):
            result = _detect_scenes_sync(video_path)

            assert len(result) == 1000
            assert result[0] == (0.0, 0.5)
            assert result[999] == (499.5, 500.0)

    def test_detect_scenes_fractional_timestamps(self, tmp_path, mock_settings):
        """Test scene detection with fractional timestamps."""
        video_path = tmp_path / "test.mp4"

        mock_scene_list = [
            (MockFrameTimecode(0.033), MockFrameTimecode(2.567)),
            (MockFrameTimecode(2.567), MockFrameTimecode(5.123456789)),
        ]

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.get_scene_list.return_value = mock_scene_list

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video),
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector"),
        ):
            result = _detect_scenes_sync(video_path)

            assert len(result) == 2
            assert result[0][0] == 0.033
            assert result[0][1] == 2.567
            assert result[1][1] == 5.123456789

    def test_detect_scenes_very_long_video(self, tmp_path, mock_settings):
        """Test scene detection with very long video (10 hours)."""
        video_path = tmp_path / "test.mp4"

        # 10 hours = 36000 seconds
        mock_scene_list = [
            (MockFrameTimecode(0.0), MockFrameTimecode(36000.0)),
        ]

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.get_scene_list.return_value = mock_scene_list

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video),
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector"),
        ):
            result = _detect_scenes_sync(video_path)

            assert len(result) == 1
            assert result[0] == (0.0, 36000.0)

    def test_detect_scenes_video_open_failure(self, tmp_path, mock_settings):
        """Test scene detection when video cannot be opened."""
        video_path = tmp_path / "nonexistent.mp4"

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch(
                "src.services.scene_detect.open_video",
                side_effect=Exception("Cannot open video"),
            ),
        ):
            with pytest.raises(Exception, match="Cannot open video"):
                _detect_scenes_sync(video_path)

    def test_detect_scenes_detection_failure(self, tmp_path, mock_settings):
        """Test scene detection when detection process fails."""
        video_path = tmp_path / "test.mp4"

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.detect_scenes.side_effect = Exception("Detection failed")

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video),
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector"),
        ):
            with pytest.raises(Exception, match="Detection failed"):
                _detect_scenes_sync(video_path)

    def test_detect_scenes_very_short_scenes(self, tmp_path, mock_settings):
        """Test scene detection with very short scenes (< 1 frame)."""
        video_path = tmp_path / "test.mp4"

        # Scenes of 1 millisecond
        mock_scene_list = [
            (MockFrameTimecode(0.0), MockFrameTimecode(0.001)),
            (MockFrameTimecode(0.001), MockFrameTimecode(0.002)),
            (MockFrameTimecode(0.002), MockFrameTimecode(0.003)),
        ]

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.get_scene_list.return_value = mock_scene_list

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video),
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector"),
        ):
            result = _detect_scenes_sync(video_path)

            assert len(result) == 3
            assert result[0] == (0.0, 0.001)

    def test_detect_scenes_zero_threshold(self, tmp_path, mock_settings):
        """Test scene detection with zero threshold."""
        video_path = tmp_path / "test.mp4"
        mock_settings.scene_threshold = 0.0

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.get_scene_list.return_value = []

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video),
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector") as mock_detector,
        ):
            _detect_scenes_sync(video_path)

            mock_detector.assert_called_once_with(threshold=0.0)

    def test_detect_scenes_high_threshold(self, tmp_path, mock_settings):
        """Test scene detection with very high threshold."""
        video_path = tmp_path / "test.mp4"
        mock_settings.scene_threshold = 255.0  # Max possible threshold

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.get_scene_list.return_value = []

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video),
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector") as mock_detector,
        ):
            _detect_scenes_sync(video_path)

            mock_detector.assert_called_once_with(threshold=255.0)

    def test_detect_scenes_unicode_path(self, tmp_path, mock_settings):
        """Test scene detection with unicode characters in path."""
        video_path = tmp_path / "\u4e2d\u6587\u89c6\u9891.mp4"

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.get_scene_list.return_value = []

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video) as mock_open,
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector"),
        ):
            _detect_scenes_sync(video_path)

            mock_open.assert_called_once_with(str(video_path))

    def test_detect_scenes_path_with_spaces(self, tmp_path, mock_settings):
        """Test scene detection with spaces in path."""
        video_path = tmp_path / "my video file.mp4"

        mock_video = MagicMock()
        mock_scene_manager = MagicMock()
        mock_scene_manager.get_scene_list.return_value = []

        with (
            patch("src.services.scene_detect.settings", mock_settings),
            patch("src.services.scene_detect.open_video", return_value=mock_video) as mock_open,
            patch(
                "src.services.scene_detect.SceneManager",
                return_value=mock_scene_manager,
            ),
            patch("src.services.scene_detect.ContentDetector"),
        ):
            _detect_scenes_sync(video_path)

            mock_open.assert_called_once_with(str(video_path))
