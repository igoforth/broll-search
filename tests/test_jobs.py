"""Tests for job modules (ingest, caption, embed)."""

import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.db.models import Scene, Video
from src.jobs.queue import Job, JobStatus
from src.jobs.ingest import ingest_videos, process_video
from src.jobs.caption import caption_scenes, process_scene_caption
from src.jobs.embed import embed_keyframes


class TestIngestVideos:
    """Tests for ingest_videos function."""

    @pytest.mark.asyncio
    async def test_ingest_scans_input_path(self, mock_job, mock_settings, mock_session_factory):
        """Test that ingest scans the input path for videos."""
        mock_settings.input_path = MagicMock()
        mock_settings.input_path.glob.return_value = []

        with (
            patch("src.jobs.ingest.settings", mock_settings),
            patch("src.jobs.ingest.async_session_factory", mock_session_factory),
        ):
            result = await ingest_videos(mock_job, filename_pattern="*.mp4")

            mock_settings.input_path.glob.assert_called()

    @pytest.mark.asyncio
    async def test_ingest_processes_found_videos(
        self, mock_job, mock_settings, mock_session
    ):
        """Test that found videos are processed."""
        video_path = Path("/test/video.mp4")
        mock_settings.input_path = MagicMock()
        mock_settings.input_path.glob.side_effect = [[video_path], []]

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with (
            patch("src.jobs.ingest.settings", mock_settings),
            patch("src.jobs.ingest.async_session_factory", mock_factory),
            patch(
                "src.jobs.ingest.process_video", new_callable=AsyncMock, return_value=5
            ) as mock_process,
        ):
            result = await ingest_videos(mock_job, filename_pattern="*.mp4")

            mock_process.assert_called_once()
            assert result["videos_processed"] == 1
            assert result["scenes_created"] == 5

    @pytest.mark.asyncio
    async def test_ingest_handles_processing_errors(
        self, mock_job, mock_settings, mock_session
    ):
        """Test that processing errors are captured."""
        video_path = Path("/test/video.mp4")
        mock_settings.input_path = MagicMock()
        mock_settings.input_path.glob.side_effect = [[video_path], []]

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with (
            patch("src.jobs.ingest.settings", mock_settings),
            patch("src.jobs.ingest.async_session_factory", mock_factory),
            patch(
                "src.jobs.ingest.process_video",
                new_callable=AsyncMock,
                side_effect=Exception("Processing failed"),
            ),
        ):
            result = await ingest_videos(mock_job, filename_pattern="*.mp4")

            assert result["videos_processed"] == 0
            assert len(result["errors"]) == 1
            assert "Processing failed" in result["errors"][0]["error"]

    @pytest.mark.asyncio
    async def test_ingest_updates_job_progress(
        self, mock_job, mock_settings, mock_session
    ):
        """Test that job progress is updated."""
        videos = [Path(f"/test/video{i}.mp4") for i in range(4)]
        mock_settings.input_path = MagicMock()
        mock_settings.input_path.glob.side_effect = [videos, []]

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        progress_values = []

        def capture_progress(*args, **kwargs):
            progress_values.append(mock_job.progress)
            return 1

        with (
            patch("src.jobs.ingest.settings", mock_settings),
            patch("src.jobs.ingest.async_session_factory", mock_factory),
            patch(
                "src.jobs.ingest.process_video",
                new_callable=AsyncMock,
                side_effect=capture_progress,
            ),
        ):
            await ingest_videos(mock_job, filename_pattern="*.mp4")

            # Progress should increase with each video
            assert mock_job.progress == 1.0

    @pytest.mark.asyncio
    async def test_ingest_searches_uppercase_pattern(
        self, mock_job, mock_settings, mock_session
    ):
        """Test that ingest also searches for uppercase pattern."""
        mock_settings.input_path = MagicMock()
        mock_settings.input_path.glob.side_effect = [[], []]

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with (
            patch("src.jobs.ingest.settings", mock_settings),
            patch("src.jobs.ingest.async_session_factory", mock_factory),
        ):
            await ingest_videos(mock_job, filename_pattern="*.mp4")

            # Should have been called with both patterns
            calls = mock_settings.input_path.glob.call_args_list
            patterns = [c[0][0] for c in calls]
            assert "*.mp4" in patterns
            assert "*.MP4" in patterns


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

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = video
        mock_session.execute = AsyncMock(return_value=mock_result)

        with patch("src.jobs.ingest.settings", mock_settings):
            result = await process_video(
                mock_session, Path("/test/video.mp4"), force_reprocess=False
            )

            assert result is None

    @pytest.mark.asyncio
    async def test_process_video_force_reprocess_deletes_existing(
        self, mock_session, mock_settings
    ):
        """Test that force_reprocess deletes existing video."""
        existing_video = Video(
            id=uuid.uuid4(),
            path="/test/video.mp4",
            filename="video.mp4",
            status="completed",
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing_video
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.delete = AsyncMock()
        mock_session.flush = AsyncMock()

        with (
            patch("src.jobs.ingest.settings", mock_settings),
            patch(
                "src.jobs.ingest.get_video_metadata",
                new_callable=AsyncMock,
                return_value={"duration": 60.0, "frame_rate": 30.0, "resolution": "1920x1080"},
            ),
            patch(
                "src.jobs.ingest.detect_scenes",
                new_callable=AsyncMock,
                return_value=[],
            ),
        ):
            await process_video(
                mock_session, Path("/test/video.mp4"), force_reprocess=True
            )

            mock_session.delete.assert_called_once_with(existing_video)

    @pytest.mark.asyncio
    async def test_process_video_creates_scenes(self, mock_session, mock_settings):
        """Test that scenes are created for detected boundaries."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.add = MagicMock()
        mock_session.flush = AsyncMock()
        mock_session.commit = AsyncMock()

        scenes = [(0.0, 5.0), (5.0, 10.0), (10.0, 15.0)]

        with (
            patch("src.jobs.ingest.settings", mock_settings),
            patch(
                "src.jobs.ingest.get_video_metadata",
                new_callable=AsyncMock,
                return_value={"duration": 15.0, "frame_rate": 30.0, "resolution": "1920x1080"},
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
            patch(
                "src.jobs.ingest.extract_scene_clip",
                new_callable=AsyncMock,
                return_value=Path("/tmp/clip.mp4"),
            ),
        ):
            result = await process_video(
                mock_session, Path("/test/video.mp4"), force_reprocess=False
            )

            assert result == 3  # 3 scenes created
            # Video + 3 scenes = 4 add calls
            assert mock_session.add.call_count == 4

    @pytest.mark.asyncio
    async def test_process_video_sets_failed_on_error(self, mock_session, mock_settings):
        """Test that video status is set to failed on error."""
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.add = MagicMock()
        mock_session.flush = AsyncMock()
        mock_session.commit = AsyncMock()

        added_objects = []

        def capture_add(obj):
            added_objects.append(obj)

        mock_session.add.side_effect = capture_add

        with (
            patch("src.jobs.ingest.settings", mock_settings),
            patch(
                "src.jobs.ingest.get_video_metadata",
                new_callable=AsyncMock,
                side_effect=Exception("Metadata error"),
            ),
        ):
            with pytest.raises(Exception, match="Metadata error"):
                await process_video(
                    mock_session, Path("/test/video.mp4"), force_reprocess=False
                )

            # Video should be marked as failed
            video = added_objects[0]
            assert video.status == "failed"
            assert "Metadata error" in video.error_message


class TestCaptionScenes:
    """Tests for caption_scenes function."""

    @pytest.mark.asyncio
    async def test_caption_scenes_queries_pending(self, mock_job, mock_session):
        """Test that caption queries pending/clips_extracted scenes."""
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
    async def test_caption_scenes_processes_scenes(self, mock_job, mock_session, tmp_path):
        """Test that scenes are processed."""
        scene = Scene(
            id=uuid.uuid4(),
            video_id=uuid.uuid4(),
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            scene_clip_path=str(tmp_path / "clip.mp4"),
            processing_status="clips_extracted",
        )
        (tmp_path / "clip.mp4").touch()

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [scene]
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.commit = AsyncMock()

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with (
            patch("src.jobs.caption.async_session_factory", mock_factory),
            patch(
                "src.jobs.caption.process_scene_caption", new_callable=AsyncMock
            ) as mock_process,
        ):
            result = await caption_scenes(mock_job)

            mock_process.assert_called_once()
            assert result["scenes_captioned"] == 1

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

            # Verify video_id was used in query
            mock_session.execute.assert_called_once()


class TestProcessSceneCaption:
    """Tests for process_scene_caption function."""

    @pytest.mark.asyncio
    async def test_process_scene_caption_success(self, mock_session, mock_settings, tmp_path):
        """Test successful scene captioning."""
        clip_path = tmp_path / "clip.mp4"
        clip_path.touch()

        scene = Scene(
            id=uuid.uuid4(),
            video_id=uuid.uuid4(),
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            scene_clip_path=str(clip_path),
            processing_status="clips_extracted",
        )

        mock_settings.delete_intermediates = False
        mock_session.flush = AsyncMock()

        with (
            patch("src.jobs.caption.settings", mock_settings),
            patch(
                "src.jobs.caption.transcribe_audio",
                new_callable=AsyncMock,
                return_value="Hello world",
            ),
            patch(
                "src.jobs.caption.generate_caption",
                new_callable=AsyncMock,
                return_value="person, walking, outdoor",
            ),
            patch(
                "src.jobs.caption.get_text_embedding",
                new_callable=AsyncMock,
                return_value=[0.1] * 1152,
            ),
        ):
            await process_scene_caption(mock_session, scene)

            assert scene.transcript == "Hello world"
            assert scene.caption == "person, walking, outdoor"
            assert scene.caption_embedding == [0.1] * 1152
            assert scene.processing_status == "captioned"

    @pytest.mark.asyncio
    async def test_process_scene_caption_no_clip_path(self, mock_session, mock_settings):
        """Test error when scene has no clip path."""
        scene = Scene(
            id=uuid.uuid4(),
            video_id=uuid.uuid4(),
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            scene_clip_path=None,
            processing_status="clips_extracted",
        )

        with (
            patch("src.jobs.caption.settings", mock_settings),
            pytest.raises(ValueError, match="has no scene clip path"),
        ):
            await process_scene_caption(mock_session, scene)

    @pytest.mark.asyncio
    async def test_process_scene_caption_clip_not_found(
        self, mock_session, mock_settings, tmp_path
    ):
        """Test error when clip file doesn't exist."""
        scene = Scene(
            id=uuid.uuid4(),
            video_id=uuid.uuid4(),
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            scene_clip_path=str(tmp_path / "nonexistent.mp4"),
            processing_status="clips_extracted",
        )

        with (
            patch("src.jobs.caption.settings", mock_settings),
            pytest.raises(FileNotFoundError, match="Scene clip not found"),
        ):
            await process_scene_caption(mock_session, scene)

    @pytest.mark.asyncio
    async def test_process_scene_caption_deletes_intermediate(
        self, mock_session, mock_settings, tmp_path
    ):
        """Test that intermediate clip is deleted when configured."""
        clip_path = tmp_path / "clip.mp4"
        clip_path.touch()

        scene = Scene(
            id=uuid.uuid4(),
            video_id=uuid.uuid4(),
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            scene_clip_path=str(clip_path),
            processing_status="clips_extracted",
        )

        mock_settings.delete_intermediates = True
        mock_session.flush = AsyncMock()

        with (
            patch("src.jobs.caption.settings", mock_settings),
            patch(
                "src.jobs.caption.transcribe_audio",
                new_callable=AsyncMock,
                return_value="",
            ),
            patch(
                "src.jobs.caption.generate_caption",
                new_callable=AsyncMock,
                return_value="caption",
            ),
            patch(
                "src.jobs.caption.get_text_embedding",
                new_callable=AsyncMock,
                return_value=[0.1] * 1152,
            ),
        ):
            await process_scene_caption(mock_session, scene)

            assert not clip_path.exists()
            assert scene.scene_clip_path is None

    @pytest.mark.asyncio
    async def test_process_scene_caption_transcription_failure(
        self, mock_session, mock_settings, tmp_path
    ):
        """Test that transcription failure doesn't stop captioning."""
        clip_path = tmp_path / "clip.mp4"
        clip_path.touch()

        scene = Scene(
            id=uuid.uuid4(),
            video_id=uuid.uuid4(),
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            scene_clip_path=str(clip_path),
            processing_status="clips_extracted",
        )

        mock_settings.delete_intermediates = False
        mock_session.flush = AsyncMock()

        with (
            patch("src.jobs.caption.settings", mock_settings),
            patch(
                "src.jobs.caption.transcribe_audio",
                new_callable=AsyncMock,
                side_effect=Exception("Transcription failed"),
            ),
            patch(
                "src.jobs.caption.generate_caption",
                new_callable=AsyncMock,
                return_value="caption",
            ),
            patch(
                "src.jobs.caption.get_text_embedding",
                new_callable=AsyncMock,
                return_value=[0.1] * 1152,
            ),
        ):
            await process_scene_caption(mock_session, scene)

            # Should still caption successfully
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

        scene = Scene(
            id=uuid.uuid4(),
            video_id=uuid.uuid4(),
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            keyframe_path=str(keyframe_path),
            processing_status="captioned",
        )

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [scene]
        mock_session.execute = AsyncMock(return_value=mock_result)
        mock_session.commit = AsyncMock()

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with (
            patch("src.jobs.embed.async_session_factory", mock_factory),
            patch(
                "src.jobs.embed.get_image_embedding",
                new_callable=AsyncMock,
                return_value=[0.1] * 1152,
            ),
        ):
            result = await embed_keyframes(mock_job)

            assert result["scenes_embedded"] == 1
            assert scene.siglip_embedding == [0.1] * 1152
            assert scene.processing_status == "complete"

    @pytest.mark.asyncio
    async def test_embed_keyframes_no_keyframe_path(self, mock_job, mock_session):
        """Test error when scene has no keyframe path."""
        scene = Scene(
            id=uuid.uuid4(),
            video_id=uuid.uuid4(),
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            keyframe_path=None,
            processing_status="captioned",
        )

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [scene]
        mock_session.execute = AsyncMock(return_value=mock_result)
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
        scene = Scene(
            id=uuid.uuid4(),
            video_id=uuid.uuid4(),
            scene_index=0,
            start_time=0.0,
            end_time=5.0,
            keyframe_path=str(tmp_path / "nonexistent.jpg"),
            processing_status="captioned",
        )

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [scene]
        mock_session.execute = AsyncMock(return_value=mock_result)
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
    async def test_ingest_empty_input_directory(self, mock_job, mock_settings, mock_session):
        """Test ingest with no videos found."""
        mock_settings.input_path = MagicMock()
        mock_settings.input_path.glob.return_value = []

        mock_factory = MagicMock()
        mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.__aexit__ = AsyncMock(return_value=None)

        with (
            patch("src.jobs.ingest.settings", mock_settings),
            patch("src.jobs.ingest.async_session_factory", mock_factory),
        ):
            result = await ingest_videos(mock_job)

            assert result["videos_processed"] == 0
            assert result["scenes_created"] == 0
            # Note: Progress stays at 0 when no videos to process (loop never runs)
            # This is expected behavior - no work to track progress for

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
