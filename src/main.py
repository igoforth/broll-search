from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router
from src.config import get_settings
from src.jobs import queue as job_queue_module
from src.jobs.queue import JobQueue

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.input_path.mkdir(parents=True, exist_ok=True)
    settings.intermediate_path.mkdir(parents=True, exist_ok=True)
    settings.output_path.mkdir(parents=True, exist_ok=True)
    settings.thumbnail_path.mkdir(parents=True, exist_ok=True)

    job_queue_module.job_queue = JobQueue()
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
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
