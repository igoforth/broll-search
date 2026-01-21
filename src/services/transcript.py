import re


def segment_transcript(transcript: str) -> list[str]:
    """Split transcript into sentences for B-roll search."""
    sentences = re.split(r"(?<=[.!?])\s+", transcript.strip())
    return [s.strip() for s in sentences if s.strip()]
