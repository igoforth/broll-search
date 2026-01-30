"""Fixtures for end-to-end AI component tests."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageDraw


# Mark all tests in this directory as e2e
def pytest_collection_modifyitems(items):
    for item in items:
        if "e2e" in str(item.fspath):
            item.add_marker(pytest.mark.e2e)


@pytest.fixture(scope="session")
def e2e_test_dir(tmp_path_factory) -> Path:
    """Create a session-scoped test directory for e2e tests."""
    return tmp_path_factory.mktemp("e2e_tests")


@pytest.fixture(scope="session")
def test_image_simple(e2e_test_dir) -> Path:
    """Create a simple solid color test image."""
    path = e2e_test_dir / "simple.jpg"
    img = Image.new("RGB", (384, 384), color=(255, 0, 0))
    img.save(path, quality=95)
    return path


@pytest.fixture(scope="session")
def test_image_complex(e2e_test_dir) -> Path:
    """Create a more complex test image with shapes and text."""
    path = e2e_test_dir / "complex.jpg"
    img = Image.new("RGB", (640, 480), color=(135, 206, 235))  # Sky blue background

    draw = ImageDraw.Draw(img)

    # Draw a green rectangle (grass)
    draw.rectangle([0, 320, 640, 480], fill=(34, 139, 34))

    # Draw a yellow circle (sun)
    draw.ellipse([500, 30, 600, 130], fill=(255, 255, 0))

    # Draw a brown rectangle (tree trunk)
    draw.rectangle([100, 250, 140, 350], fill=(139, 69, 19))

    # Draw a green triangle (tree top)
    draw.polygon([(120, 150), (50, 280), (190, 280)], fill=(0, 100, 0))

    # Draw a red rectangle (house)
    draw.rectangle([300, 280, 450, 380], fill=(178, 34, 34))

    # Draw a red triangle (roof)
    draw.polygon([(280, 280), (375, 180), (470, 280)], fill=(139, 0, 0))

    img.save(path, quality=95)
    return path


@pytest.fixture(scope="session")
def test_image_grayscale(e2e_test_dir) -> Path:
    """Create a grayscale test image."""
    path = e2e_test_dir / "grayscale.jpg"
    img = Image.new("L", (256, 256))  # Grayscale

    # Create a gradient
    for x in range(256):
        for y in range(256):
            img.putpixel((x, y), (x + y) // 2)

    img.save(path, quality=95)
    return path


@pytest.fixture(scope="session")
def test_image_tiny(e2e_test_dir) -> Path:
    """Create a tiny test image."""
    path = e2e_test_dir / "tiny.jpg"
    img = Image.new("RGB", (32, 32), color=(0, 255, 0))
    img.save(path, quality=95)
    return path


@pytest.fixture(scope="session")
def test_image_large(e2e_test_dir) -> Path:
    """Create a large test image."""
    path = e2e_test_dir / "large.jpg"
    img = Image.new("RGB", (2048, 2048), color=(0, 0, 255))

    draw = ImageDraw.Draw(img)
    # Draw a grid pattern
    for i in range(0, 2048, 128):
        draw.line([(i, 0), (i, 2048)], fill=(255, 255, 255), width=2)
        draw.line([(0, i), (2048, i)], fill=(255, 255, 255), width=2)

    img.save(path, quality=85)
    return path


@pytest.fixture(scope="session")
def test_video_short(e2e_test_dir) -> Path:
    """Create a short test video (3 seconds) with ffmpeg."""
    path = e2e_test_dir / "short.mp4"

    # Generate a 3-second video with color bars and tone
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "testsrc=duration=3:size=320x240:rate=24",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:duration=3",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "28",
        "-c:a",
        "aac",
        "-b:a",
        "64k",
        "-pix_fmt",
        "yuv420p",
        str(path),
    ]

    try:
        subprocess.run(cmd, capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        pytest.skip(f"ffmpeg not available or failed: {e}")

    return path


@pytest.fixture(scope="session")
def test_video_silent(e2e_test_dir) -> Path:
    """Create a silent test video (no audio track)."""
    path = e2e_test_dir / "silent.mp4"

    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "color=c=blue:duration=2:size=320x240:rate=24",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "28",
        "-pix_fmt",
        "yuv420p",
        "-an",  # No audio
        str(path),
    ]

    try:
        subprocess.run(cmd, capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        pytest.skip(f"ffmpeg not available or failed: {e}")

    return path


@pytest.fixture(scope="session")
def test_video_with_speech(e2e_test_dir) -> Path:
    """Create a test video with synthetic speech-like audio.

    Note: This uses a simple tone, not actual speech.
    For real speech testing, you'd need an actual speech sample.
    """
    path = e2e_test_dir / "speech.mp4"

    # Create video with varying tones (simulating speech patterns)
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "testsrc=duration=3:size=320x240:rate=24",
        "-f",
        "lavfi",
        "-i",
        "aevalsrc=sin(440*2*PI*t)+0.5*sin(880*2*PI*t):d=3",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "28",
        "-c:a",
        "aac",
        "-b:a",
        "96k",
        "-pix_fmt",
        "yuv420p",
        str(path),
    ]

    try:
        subprocess.run(cmd, capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        pytest.skip(f"ffmpeg not available or failed: {e}")

    return path


@pytest.fixture(scope="session")
def test_audio_wav(e2e_test_dir) -> Path:
    """Create a test WAV audio file."""
    path = e2e_test_dir / "test.wav"

    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:duration=2",
        "-c:a",
        "pcm_s16le",
        "-ar",
        "16000",
        "-ac",
        "1",
        str(path),
    ]

    try:
        subprocess.run(cmd, capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        pytest.skip(f"ffmpeg not available or failed: {e}")

    return path


@pytest.fixture(scope="session")
def openrouter_api_key() -> str:
    """Get OpenRouter API key from environment."""
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key:
        pytest.skip("OPENROUTER_API_KEY not set")
    return key


@pytest.fixture
def reset_embedding_cache():
    """Reset the embedding model cache before and after tests."""
    import src.services.embedding as emb

    # Store original values
    orig_model = emb._model
    orig_device = emb._device

    yield

    # Restore (or clear if you want fresh state)
    emb._model = orig_model
    emb._device = orig_device


@pytest.fixture
def reset_transcription_cache():
    """Reset the transcription model cache before and after tests."""
    import src.services.transcription as trans

    orig_model = trans._model
    orig_processor = trans._processor
    orig_device = trans._device

    yield

    trans._model = orig_model
    trans._processor = orig_processor
    trans._device = orig_device


@pytest.fixture
def reset_captioning_cache():
    """Reset the captioning client cache before and after tests."""
    import src.services.captioning as cap

    orig_client = cap._openai_client

    yield

    cap._openai_client = orig_client
