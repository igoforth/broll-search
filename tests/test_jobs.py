"""Tests for job modules (ingest, caption, embed)."""

import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.db.models import Job, Scene, Video
from src.jobs.queue import JobHandle
from src.jobs.ingest import ingest_videos, process_video
from src.jobs.caption import caption_scenes, process_scene_caption
from src.jobs.embed import embed_keyframes


class TestProcessVideo:
    """Tests for process_video function."""

    @pytest.mark.asyncio
    async def test_process_video_skips_completed(self, mock_session, mock_settings):
        """Test that completed videos are skipped."""
        video = Video(
            id=uuid.uuid4(),
            path="/test/video.mp4",
            filename="video.mp4",
            status="completed",
        )

        with patch("src.jobs.ingest.settings", mock_settings):
            result = await process_video(mock_session, video, force_reprocess=False)

            assert result is None

    @pytest.mark.asyncio
    async def test_process_video_force_reprocess(self, mock_session, mock_settings):
        """Test that force_reprocess cleans up and reprocesses."""
        video = Video(
            id=uuid.uuid4(),
            path="/test/video.mp4",
            filename="video.mp4",
            status="completed",
        )
        video.scenes = []

        with (
            patch("src.jobs.ingest.settings", mock_settings),
            patch(
                "src.jobs.ingest.get_video_metadata",
                new_callable=AsyncMock,
                return_value={
                    "duration": 60.0,
                    "frame_rate": 30.0,
                    "resolution": "1920x1080",
                    "title": None,
                    "year": None,
                    "genre": None,
                    "description": None,
                    "show_name": None,
                    "season_number": None,
                    "episode_number": None,
                },
            ),
            patch(
                "src.jobs.ingest.detect_scenes",
                new_callable=AsyncMock,
                return_value=[(0.0, 5.0)],
            ),
            patch(
                "src.jobs.ingest.extract_keyframe",
                new_callable=AsyncMock,
                return_value=Path("/tmp/keyframe.jpg"),
            ),
        ):
            result = await process_video(mock_session, video, force_reprocess=True)

            assert result == 1
            assert video.status == "completed"

    @pytest.mark.asyncio
    async def test_process_video_creates_scenes(self, mock_session, mock_settings):
        """Test that scenes are created for detected boundaries."""
        video = Video(
            id=uuid.uuid4(),
            path="/test/video.mp4",
            filename="video.mp4",
            status="pending",
        )

        scenes = [(0.0, 5.0), (5.0, 10.0), (10.0, 15.0)]

        with (
            patch("src.jobs.ingest.settings", mock_settings),
            patch(
                "src.jobs.ingest.get_video_metadata",
                new_callable=AsyncMock,
                return_value={
                    "duration": 15.0,
                    "frame_rate": 30.0,
                    "resolution": "1920x1080",
                    "title": None,
                    "year": None,
                    "genre": None,
                    "description": None,
                    "show_name": None,
                    "season_number": None,
                    "episode_number": None,
                },
            ),
            patch(
                "src.jobs.ingest.detect_scenes",
                new_callable=AsyncMock,
                return_value=scenes,
            ),
            patch(
                "src.jobs.ingest.extract_keyframe",
                new_callable=AsyncMock,
                return_value=Path("/tmp/keyframe.jpg"),
            ),
        ):
            result = await process_video(mock_session, video, force_reprocess=False)

            assert result == 3
            assert mock_session.add.call_count == 3

    @pytest.mark.asyncio
    async def test_process_video_sets_failed_on_error(self, mock_session, mock_settings):
        """Test that video status is set to failed on error."""
        video = Video(
            id=uuid.uuid4(),
            path="/test/video.mp4",
            filename="video.mp4",
            status="pending",
        )

        with (
            patch("src.jobs.ingest.settings", mock_settings),
            patch(
                "src.jobs.ingest.get_video_metadata",
                new_callable=AsyncMock,
                side_effect=Exception("Metadata error"),
            ),
        ):
            with pytest.raises(Exception, match="Metadata error"):
                await process_video(mock_session, video, force_reprocess=False)

            assert video.status == "failed"
            assert "Metadata error" in video.error_message


class TestCaptionScenes:
    """Tests for caption_scenes function."""

    @pytest.mark.asyncio
    async def test_caption_scenes_queries_pending(self, mock_job, mock_session):
        """Test that caption queries transcribed scenes."""
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.commit = AsyncMock()

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with patch("src.jobs.caption.async_session_factory", mock_factory):
            result = await caption_scenes(mock_job)

            assert result["scenes_captioned"] == 0
            assert result["errors"] == []

    @pytest.mark.asyncio
    async def test_caption_scenes_filters_by_video_id(self, mock_job, mock_session):
        """Test that video_id filter is applied."""
        video_id = str(uuid.uuid4())

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.commit = AsyncMock()

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with patch("src.jobs.caption.async_session_factory", mock_factory):
            await caption_scenes(mock_job, video_id=video_id)

            mock_session.execute.assert_called_once()


class TestProcessSceneCaption:
    """Tests for process_scene_caption function."""

    @pytest.mark.asyncio
    async def test_process_scene_caption_success(self, mock_session, tmp_path):
        """Test successful scene captioning."""
        video_path = tmp_path / "video.mp4"
        video_path.touch()

        video = Video(
            id=uuid.uuid4(),
            path=str(video_path),
            filename="video.mp4",
            status="completed",
        )

        scene = Scene(
            id=uuid.uuid4(),
            video_id=video.id,
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            transcript="Hello world",
            processing_tags=["transcript"],
        )
        scene.video = video

        with (
            patch(
                "src.jobs.caption.extract_clip",
                new_callable=AsyncMock,
                return_value=b"fake clip bytes",
            ),
            patch(
                "src.jobs.caption.generate_caption",
                new_callable=AsyncMock,
                return_value="person, walking, outdoor",
            ),
            patch(
                "src.jobs.caption.get_text_embedding",
                new_callable=AsyncMock,
                return_value=[0.1] * 1024,
            ),
        ):
            await process_scene_caption(mock_session, scene)

            assert scene.caption == "person, walking, outdoor"
            assert scene.caption_embedding == [0.1] * 1024
            assert "caption" in scene.processing_tags

    @pytest.mark.asyncio
    async def test_process_scene_caption_no_video_path(self, mock_session):
        """Test error when video has no path."""
        video = Video(
            id=uuid.uuid4(),
            path="",
            filename="video.mp4",
            status="completed",
        )

        scene = Scene(
            id=uuid.uuid4(),
            video_id=video.id,
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            processing_tags=["transcript"],
        )
        scene.video = video

        with pytest.raises(ValueError, match="has no video file path"):
            await process_scene_caption(mock_session, scene)

    @pytest.mark.asyncio
    async def test_process_scene_caption_video_not_found(self, mock_session, tmp_path):
        """Test error when video file doesn't exist."""
        video = Video(
            id=uuid.uuid4(),
            path=str(tmp_path / "nonexistent.mp4"),
            filename="nonexistent.mp4",
            status="completed",
        )

        scene = Scene(
            id=uuid.uuid4(),
            video_id=video.id,
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            processing_tags=["transcript"],
        )
        scene.video = video

        with pytest.raises(FileNotFoundError, match="Video file not found"):
            await process_scene_caption(mock_session, scene)

    @pytest.mark.asyncio
    async def test_process_scene_caption_with_none_transcript(self, mock_session, tmp_path):
        """Test that captioning works with None transcript."""
        video_path = tmp_path / "video.mp4"
        video_path.touch()

        video = Video(
            id=uuid.uuid4(),
            path=str(video_path),
            filename="video.mp4",
            status="completed",
        )

        scene = Scene(
            id=uuid.uuid4(),
            video_id=video.id,
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            transcript=None,
            processing_tags=["transcript"],
        )
        scene.video = video

        with (
            patch(
                "src.jobs.caption.extract_clip",
                new_callable=AsyncMock,
                return_value=b"fake clip bytes",
            ),
            patch(
                "src.jobs.caption.generate_caption",
                new_callable=AsyncMock,
                return_value="caption",
            ),
            patch(
                "src.jobs.caption.get_text_embedding",
                new_callable=AsyncMock,
                return_value=[0.1] * 1024,
            ),
        ):
            await process_scene_caption(mock_session, scene)

            assert scene.transcript is None
            assert scene.caption == "caption"


class TestEmbedKeyframes:
    """Tests for embed_keyframes function."""

    @pytest.mark.asyncio
    async def test_embed_keyframes_queries_captioned(self, mock_job, mock_session):
        """Test that embed queries captioned scenes."""
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.commit = AsyncMock()

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with patch("src.jobs.embed.async_session_factory", mock_factory):
            result = await embed_keyframes(mock_job)

            assert result["scenes_embedded"] == 0

    @pytest.mark.asyncio
    async def test_embed_keyframes_processes_scenes(self, mock_job, mock_session, tmp_path):
        """Test that scenes are embedded."""
        keyframe_path = tmp_path / "keyframe.jpg"
        keyframe_path.touch()

        scene_id = uuid.uuid4()
        scene = Scene(
            id=scene_id,
            video_id=uuid.uuid4(),
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            keyframe_path=str(keyframe_path),
            processing_tags=["transcript", "caption"],
        )

        # First call returns scene IDs, second call returns full scenes
        id_result = MagicMock()
        id_result.scalars.return_value.all.return_value = [scene_id]
        scene_result = MagicMock()
        scene_result.scalars.return_value.all.return_value = [scene]
        mock_session.execute = AsyncMock(side_effect=[id_result, scene_result])
        mock_session.commit = AsyncMock()

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with (
            patch("src.jobs.embed.async_session_factory", mock_factory),
            patch(
                "src.jobs.embed.batch_get_image_embeddings",
                new_callable=AsyncMock,
                return_value=[[0.1] * 1024],
            ),
        ):
            result = await embed_keyframes(mock_job)

            assert result["scenes_embedded"] == 1
            assert scene.image_embedding == [0.1] * 1024
            assert "image" in scene.processing_tags

    @pytest.mark.asyncio
    async def test_embed_keyframes_no_keyframe_path(self, mock_job, mock_session):
        """Test error when scene has no keyframe path."""
        scene_id = uuid.uuid4()
        scene = Scene(
            id=scene_id,
            video_id=uuid.uuid4(),
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            keyframe_path=None,
            processing_tags=["transcript", "caption"],
        )

        id_result = MagicMock()
        id_result.scalars.return_value.all.return_value = [scene_id]
        scene_result = MagicMock()
        scene_result.scalars.return_value.all.return_value = [scene]
        mock_session.execute = AsyncMock(side_effect=[id_result, scene_result])
        mock_session.commit = AsyncMock()

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with patch("src.jobs.embed.async_session_factory", mock_factory):
            result = await embed_keyframes(mock_job)

            assert result["scenes_embedded"] == 0
            assert len(result["errors"]) == 1
            assert "no keyframe path" in result["errors"][0]["error"]

    @pytest.mark.asyncio
    async def test_embed_keyframes_keyframe_not_found(self, mock_job, mock_session, tmp_path):
        """Test error when keyframe file doesn't exist."""
        scene_id = uuid.uuid4()
        scene = Scene(
            id=scene_id,
            video_id=uuid.uuid4(),
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            keyframe_path=str(tmp_path / "nonexistent.jpg"),
            processing_tags=["transcript", "caption"],
        )

        id_result = MagicMock()
        id_result.scalars.return_value.all.return_value = [scene_id]
        scene_result = MagicMock()
        scene_result.scalars.return_value.all.return_value = [scene]
        mock_session.execute = AsyncMock(side_effect=[id_result, scene_result])
        mock_session.commit = AsyncMock()

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with patch("src.jobs.embed.async_session_factory", mock_factory):
            result = await embed_keyframes(mock_job)

            assert result["scenes_embedded"] == 0
            assert len(result["errors"]) == 1
            assert "not found" in result["errors"][0]["error"]


class TestJobEdgeCases:
    """Edge cases for job modules."""

    @pytest.mark.asyncio
    async def test_caption_empty_batch(self, mock_job, mock_session):
        """Test caption with no scenes to process."""
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.commit = AsyncMock()

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with patch("src.jobs.caption.async_session_factory", mock_factory):
            result = await caption_scenes(mock_job)

            assert result["scenes_captioned"] == 0
            assert result["errors"] == []

    @pytest.mark.asyncio
    async def test_embed_empty_batch(self, mock_job, mock_session):
        """Test embed with no scenes to process."""
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.commit = AsyncMock()

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with patch("src.jobs.embed.async_session_factory", mock_factory):
            result = await embed_keyframes(mock_job)

            assert result["scenes_embedded"] == 0
            assert result["errors"] == []
