import asyncio
import json
import re
from pathlib import Path
from uuid import UUID

from src.config import get_settings

settings = get_settings()


def _first_tag(tags: dict, *keys: str) -> str | None:
    """Return the first non-empty value found for the given tag keys."""
    for key in keys:
        val = tags.get(key)
        if val and str(val).strip():
            return str(val).strip()
    return None


def _parse_int_tag(tags: dict, *keys: str) -> int | None:
    """Return the first parseable integer value for the given tag keys."""
    for key in keys:
        val = tags.get(key)
        if val is not None:
            try:
                return int(val)
            except (ValueError, TypeError):
                continue
    return None


def _parse_year(tags: dict) -> int | None:
    """Extract a 4-digit year from date/year/creation_time tags."""
    for key in ("date", "year", "DATE", "creation_time"):
        val = tags.get(key)
        if not val:
            continue
        val = str(val).strip()
        # Direct 4-digit year
        if re.fullmatch(r"\d{4}", val):
            return int(val)
        # Extract year from YYYY-MM-DD or ISO 8601
        m = re.match(r"(\d{4})-\d{2}", val)
        if m:
            return int(m.group(1))
    return None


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

    # Extract embedded metadata tags (title, genre, etc.)
    tags = data.get("format", {}).get("tags", {})

    return {
        "duration": duration,
        "frame_rate": frame_rate,
        "resolution": resolution,
        "title": _first_tag(tags, "title", "TITLE"),
        "year": _parse_year(tags),
        "genre": _first_tag(tags, "genre", "GENRE"),
        "description": _first_tag(tags, "description", "comment", "synopsis", "DESCRIPTION", "COMMENT"),
        "show_name": _first_tag(tags, "show", "SHOW", "album", "ALBUM"),
        "season_number": _parse_int_tag(tags, "season_number", "season", "SEASON_NUMBER"),
        "episode_number": _parse_int_tag(tags, "episode_sort", "episode_number", "episode_id", "EPISODE_NUMBER"),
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
        "-c:v", "libx264",
        "-crf", "23",
        "-preset", "fast",
        "-c:a", "copy",
    ]

    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        cmd.append(str(output))
    else:
        cmd.extend(["-f", "mp4", "-movflags", "frag_keyframe+empty_moov", "pipe:1"])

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
