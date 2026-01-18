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
    scene_manager.add_detector(ContentDetector(threshold=settings.scene_threshold))

    scene_manager.detect_scenes(video)
    scene_list = scene_manager.get_scene_list()

    scenes = []
    for scene in scene_list:
        start_time = scene[0].get_seconds()
        end_time = scene[1].get_seconds()
        scenes.append((start_time, end_time))

    return scenes
