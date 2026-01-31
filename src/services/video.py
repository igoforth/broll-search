import asyncio
import json
import re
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
    output_path = output_dir / f"{video_id}_{scene_index:04d}.webp"

    w = settings.thumbnail_width
    h = settings.thumbnail_height
    scale_filter = (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black"
    )

    proc = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-y",
        "-ss",
        str(timestamp),
        "-i",
        str(video_path),
        "-vframes",
        "1",
        "-vf",
        scale_filter,
        "-quality",
        "80",
        str(output_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await proc.communicate()

    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg keyframe extraction failed: {stderr.decode()}")

    return output_path if output_path.exists() else None


async def encode_video(
    video_path: Path,
    output_path: Path,
    threads: int | None = None,
) -> Path:
    """Encode full video to AV1/WebM.

    Keyframes are placed at regular intervals (keyint=2s) for efficient
    seeking. Frame-accurate clip extraction is handled by extract_clip
    via two-level seeking + re-encode.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    svtav1_params = "keyint=2s"
    if threads:
        svtav1_params += f":lp={threads}"

    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-c:v", "libsvtav1",
        "-crf", "30",
        "-preset", "6",
        "-svtav1-params", svtav1_params,
        "-c:a", "libopus",
        "-b:a", "96k",
        str(output_path),
    ]

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await proc.communicate()

    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg video encode failed: {stderr.decode()}")

    return output_path


async def extract_clip(
    video_path: Path,
    start_time: float,
    end_time: float,
    output: Path | None = None,
) -> Path | bytes:
    """Extract a frame-accurate clip via two-level seek + re-encode.

    If output is a Path, writes to that file and returns the path.
    If output is None, pipes to memory and returns bytes.
    """
    duration = end_time - start_time
    input_seek = max(0.0, start_time - 5.0)

    cmd = [
        "ffmpeg", "-y",
        "-ss", str(input_seek),
        "-i", str(video_path),
        "-ss", str(start_time - input_seek),
        "-t", str(duration),
        "-c:v", "libsvtav1",
        "-crf", "30",
        "-preset", "10",
        "-c:a", "libopus",
        "-b:a", "96k",
    ]

    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        cmd.append(str(output))
    else:
        cmd.extend(["-f", "webm", "pipe:1"])

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()

    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg clip extraction failed: {stderr.decode()}")

    if output:
        return output
    return stdout


async def extract_audio_bytes(
    video_path: Path,
    start_time: float,
    end_time: float,
) -> bytes:
    """Extract audio from a video segment to WAV bytes in memory."""
    duration = end_time - start_time

    proc = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-ss", str(start_time),
        "-t", str(duration),
        "-i", str(video_path),
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", "16000",
        "-ac", "1",
        "-f", "wav",
        "pipe:1",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()

    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg audio extraction failed: {stderr.decode()}")

    return stdout


# Text-based subtitle codecs that can be extracted as plain text
_TEXT_SUBTITLE_CODECS = {
    "srt", "subrip", "ass", "ssa", "mov_text", "webvtt", "text",
}

# Regex to strip SRT formatting: sequence numbers, timestamps, and tags
_SRT_STRIP = re.compile(
    r"^\d+$|^\d{2}:\d{2}:\d{2}[.,]\d{3}\s*-->.*$|<[^>]+>",
    re.MULTILINE,
)


async def find_subtitle_stream(video_path: Path) -> int | None:
    """Return the index of the first text-based subtitle stream, or None."""
    proc = await asyncio.create_subprocess_exec(
        "ffprobe",
        "-v", "quiet",
        "-print_format", "json",
        "-show_streams",
        "-select_streams", "s",
        str(video_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, _ = await proc.communicate()
    if proc.returncode != 0:
        return None

    data = json.loads(stdout.decode())
    for stream in data.get("streams", []):
        codec = stream.get("codec_name", "").lower()
        if codec in _TEXT_SUBTITLE_CODECS:
            return int(stream["index"])
    return None


async def extract_subtitles(
    video_path: Path,
    start_time: float,
    end_time: float,
    stream_index: int,
) -> str | None:
    """Extract subtitle text for a time range, returning cleaned plain text.

    Returns None if no subtitle text exists in the given range.
    """
    duration = end_time - start_time

    proc = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-ss", str(start_time),
        "-t", str(duration),
        "-i", str(video_path),
        "-map", f"0:{stream_index}",
        "-f", "srt",
        "pipe:1",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, _ = await proc.communicate()
    if proc.returncode != 0:
        return None

    raw = stdout.decode("utf-8", errors="replace")
    cleaned = _SRT_STRIP.sub("", raw)
    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    text = " ".join(lines)
    return text if text else None
