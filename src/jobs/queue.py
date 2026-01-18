import asyncio
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from src.config import get_settings


class JobStatus(Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Job:
    id: str = field(default_factory=lambda: str(uuid4()))
    type: str = ""
    status: JobStatus = JobStatus.QUEUED
    progress: float = 0.0
    result: Any = None
    error: str | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: datetime | None = None
    completed_at: datetime | None = None


class JobQueue:
    def __init__(self, max_concurrent: int | None = None):
        settings = get_settings()
        self.jobs: dict[str, Job] = {}
        self.queue: asyncio.Queue[tuple[Job, Callable, dict]] = asyncio.Queue()
        self.max_concurrent = max_concurrent or settings.max_concurrent_jobs
        self._workers: list[asyncio.Task] = []

    async def start(self) -> None:
        for _ in range(self.max_concurrent):
            task = asyncio.create_task(self._worker())
            self._workers.append(task)

    async def stop(self) -> None:
        for task in self._workers:
            task.cancel()
        self._workers.clear()

    async def enqueue(
        self,
        job_type: str,
        fn: Callable[..., Coroutine],
        **kwargs: Any,
    ) -> Job:
        job = Job(type=job_type)
        self.jobs[job.id] = job
        await self.queue.put((job, fn, kwargs))
        return job

    def get(self, job_id: str) -> Job | None:
        return self.jobs.get(job_id)

    async def _worker(self) -> None:
        while True:
            job, fn, kwargs = await self.queue.get()
            job.status = JobStatus.RUNNING
            job.started_at = datetime.utcnow()
            try:
                job.result = await fn(job=job, **kwargs)
                job.status = JobStatus.COMPLETED
            except Exception as e:
                job.status = JobStatus.FAILED
                job.error = str(e)
            finally:
                job.completed_at = datetime.utcnow()
                self.queue.task_done()


job_queue: JobQueue | None = None
