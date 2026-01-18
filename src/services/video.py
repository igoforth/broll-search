import asyncio
import json
import subprocess
from pathlib import Path
from uuid import UUID

from src.config import get_settings

settings = get_settings()


async def get_video_metadata(video_path: Path) -> dict:
    return await asyncio.to_thread(_get_metadata_sync, video_path)


def _get_metadata_sync(video_path: Path) -> dict:
    cmd = [
        "ffprobe",
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(video_path),
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)

    video_stream = next(
        (s for s in data.get("streams", []) if s.get("codec_type") == "video"),
        None,
    )

    duration = float(data.get("format", {}).get("duration", 0))

    frame_rate = None
    resolution = None
    if video_stream:
        fps_str = video_stream.get("r_frame_rate", "0/1")
        if "/" in fps_str:
            num, den = fps_str.split("/")
            frame_rate = float(num) / float(den) if float(den) > 0 else None
        else:
            frame_rate = float(fps_str)

        width = video_stream.get("width")
        height = video_stream.get("height")
        if width and height:
            resolution = f"{width}x{height}"

    return {
        "duration": duration,
        "frame_rate": frame_rate,
        "resolution": resolution,
    }


async def extract_keyframe(
    video_path: Path,
    start_time: float,
    end_time: float,
    video_id: UUID,
    scene_index: int,
) -> Path | None:
    return await asyncio.to_thread(
        _extract_keyframe_sync,
        video_path,
        start_time,
        end_time,
        video_id,
        scene_index,
    )


def _extract_keyframe_sync(
    video_path: Path,
    start_time: float,
    end_time: float,
    video_id: UUID,
    scene_index: int,
) -> Path | None:
    position = settings.keyframe_position
    if position == "start":
        timestamp = start_time
    elif position == "end":
        timestamp = end_time
    else:
        timestamp = (start_time + end_time) / 2

    output_dir = settings.thumbnail_path
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{video_id}_{scene_index:04d}.jpg"

    cmd = [
        "ffmpeg",
        "-y",
        "-ss", str(timestamp),
        "-i", str(video_path),
        "-vframes", "1",
        "-q:v", "2",
        str(output_path),
    ]

    subprocess.run(cmd, capture_output=True, check=True)
    return output_path if output_path.exists() else None


async def extract_scene_clip(
    video_path: Path,
    start_time: float,
    end_time: float,
    video_id: UUID,
    scene_index: int,
    intermediate: bool = False,
) -> Path | None:
    return await asyncio.to_thread(
        _extract_scene_clip_sync,
        video_path,
        start_time,
        end_time,
        video_id,
        scene_index,
        intermediate,
    )


def _extract_scene_clip_sync(
    video_path: Path,
    start_time: float,
    end_time: float,
    video_id: UUID,
    scene_index: int,
    intermediate: bool = False,
) -> Path | None:
    if intermediate:
        output_dir = settings.intermediate_path
    else:
        output_dir = settings.output_path
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{video_id}_{scene_index:04d}.mp4"

    duration = end_time - start_time

    cmd = [
        "ffmpeg",
        "-y",
        "-ss", str(start_time),
        "-i", str(video_path),
        "-t", str(duration),
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "128k",
        str(output_path),
    ]

    subprocess.run(cmd, capture_output=True, check=True)
    return output_path if output_path.exists() else None
