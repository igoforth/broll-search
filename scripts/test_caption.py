#!/usr/bin/env python3
"""Test captioning a single scene with memory tracking."""

import asyncio
import os
from pathlib import Path

os.environ["TORCH_COMPILE_DISABLE"] = "1"
os.environ["TORCHDYNAMO_DISABLE"] = "1"

import torch


def print_gpu_memory(label: str):
    if torch.cuda.is_available():
        allocated = torch.cuda.memory_allocated() / 1024**3
        reserved = torch.cuda.memory_reserved() / 1024**3
        print(f"[{label}] GPU: {allocated:.2f} GiB allocated, {reserved:.2f} GiB reserved")


async def main():
    print_gpu_memory("Start")

    clip_path = Path("data/output/0761e840-c779-4467-a57b-1a718d51d6ae_0366.mp4")
    transcript = "That's why I dumped her."

    print(f"Captioning: {clip_path}")
    print(f"Transcript: {transcript}")
    print()

    from src.services.captioning import generate_caption
    print_gpu_memory("After import")

    caption = await generate_caption(clip_path, transcript=transcript)
    print_gpu_memory("After caption")

    print(f"Caption: {caption}")


if __name__ == "__main__":
    asyncio.run(main())
