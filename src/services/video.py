import asyncio
import json
from pathlib import Path
from uuid import UUID

from src.config import get_settings

settings = get_settings()


async def get_video_metadata(video_path: Path) -> dict:
    proc = await asyncio.create_subprocess_exec(
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(video_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()

    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {stderr.decode()}")

    data = json.loads(stdout.decode())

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

    proc = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-y",
        "-ss",
        str(timestamp),
        "-i",
        str(video_path),
        "-vframes",
        "1",
        "-q:v",
        "2",
        str(output_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await proc.communicate()

    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg keyframe extraction failed: {stderr.decode()}")

    return output_path if output_path.exists() else None


async def extract_scene_clip(
    video_path: Path,
    start_time: float,
    end_time: float,
    video_id: UUID,
    scene_index: int,
    frame_rate: float | None = None,
) -> Path | None:
    output_dir = settings.output_path
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{video_id}_{scene_index:04d}.webm"

    # Offset non-first scenes by one frame to avoid including the shared
    # boundary frame that belongs to the previous scene
    adjusted_start = start_time
    if scene_index > 0 and frame_rate:
        adjusted_start = start_time + 1.0 / frame_rate
    duration = end_time - adjusted_start

    # Use input-level seek for speed + output-level seek for frame accuracy.
    # -copyts preserves original timestamps so the output -ss can target the
    # exact frame rather than relying on rebased timestamps.
    input_seek = max(0.0, adjusted_start - 10.0)

    proc = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-y",
        "-ss",
        str(input_seek),
        "-copyts",
        "-i",
        str(video_path),
        "-ss",
        str(adjusted_start),
        "-t",
        str(duration),
        "-c:v",
        "libvpx-vp9",
        "-crf",
        "30",
        "-b:v",
        "0",
        "-c:a",
        "libopus",
        "-b:a",
        "96k",
        str(output_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await proc.communicate()

    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg scene clip extraction failed: {stderr.decode()}")

    return output_path if output_path.exists() else None
