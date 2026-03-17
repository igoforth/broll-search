import logging
import shutil
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)
from src.config import get_settings
from src.jobs import queue as job_queue_module
from src.jobs.caption import caption_scenes
from src.jobs.embed import embed_keyframes
from src.jobs.ingest import ingest_videos
from src.jobs.queue import JobEventBus, JobQueue
from src.jobs.transcribe import transcribe_scenes

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.input_path.mkdir(parents=True, exist_ok=True)
    settings.output_path.mkdir(parents=True, exist_ok=True)
    settings.thumbnail_path.mkdir(parents=True, exist_ok=True)

    chunks_dir = settings.output_path / "_chunks"
    if chunks_dir.exists():
        for child in chunks_dir.iterdir():
            if child.is_dir():
                shutil.rmtree(child, ignore_errors=True)
        logger.info("Cleaned up orphaned chunk uploads")

    job_queue_module.job_event_bus = JobEventBus()
    job_queue_module.job_queue = JobQueue(event_bus=job_queue_module.job_event_bus)
    job_queue_module.job_queue.register_handler("ingest", ingest_videos)
    job_queue_module.job_queue.register_handler("transcribe", transcribe_scenes)
    job_queue_module.job_queue.register_handler("caption", caption_scenes)
    job_queue_module.job_queue.register_handler("embed", embed_keyframes)
    await job_queue_module.job_queue.start()

    yield

    await job_queue_module.job_queue.stop()


app = FastAPI(
    title="B-Roll Search API",
    description="AI-powered B-roll footage search using scene detection, visual embeddings, and natural language captioning",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
