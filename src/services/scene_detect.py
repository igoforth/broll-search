import asyncio
from pathlib import Path

from scenedetect import ContentDetector, SceneManager, open_video

from src.config import get_settings

settings = get_settings()


async def detect_scenes(video_path: Path) -> list[tuple[float, float]]:
    return await asyncio.to_thread(_detect_scenes_sync, video_path)


def _detect_scenes_sync(video_path: Path) -> list[tuple[float, float]]:
    video = open_video(str(video_path))
    scene_manager = SceneManager()
    video_framerate = video.frame_rate
    min_scene_frames = int(settings.min_scene_duration * video_framerate)

    scene_manager.add_detector(
        ContentDetector(
            threshold=settings.scene_threshold,
            min_scene_len=min_scene_frames,
        )
    )

    scene_manager.detect_scenes(video)
    scene_list = scene_manager.get_scene_list()

    if not scene_list:
        return []

    # Use frame numbers for precise boundary calculation.
    # get_seconds() returns frame_num/framerate which loses precision.
    framerate = scene_list[0][0].framerate

    scenes = []
    for i, scene in enumerate(scene_list):
        start_frame = scene[0].get_frames()
        end_frame = scene[1].get_frames()

        # Bump non-first scenes forward so the shared boundary frame
        # belongs exclusively to this scene, not the previous one.
        if i > 0:
            start_frame += 2

        scenes.append((start_frame / framerate, end_frame / framerate))

    return scenes
