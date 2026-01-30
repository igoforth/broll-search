import asyncio
import logging
from collections.abc import Callable, Coroutine
from datetime import datetime, UTC
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import get_settings
from src.db.models import Job
from src.db.session import async_session_factory

logger = logging.getLogger(__name__)


class JobHandle:
    """Handle for updating job progress during execution."""

    def __init__(self, job_id: UUID):
        self.id = str(job_id)
        self._progress = 0.0
        self._result: dict | None = None

    @property
    def progress(self) -> float:
        return self._progress

    @progress.setter
    def progress(self, value: float) -> None:
        self._progress = value
        asyncio.create_task(self._sync())

    @property
    def result(self) -> dict | None:
        return self._result

    @result.setter
    def result(self, value: dict) -> None:
        self._result = value
        asyncio.create_task(self._sync())

    async def _sync(self) -> None:
        try:
            values: dict = {"progress": self._progress}
            if self._result is not None:
                values["result"] = self._result
            async with async_session_factory() as session:
                await session.execute(
                    update(Job).where(Job.id == UUID(self.id)).values(**values)
                )
                await session.commit()
        except Exception as e:
            logger.warning(f"Failed to sync job state: {e}")


class JobQueue:
    def __init__(self, max_concurrent: int | None = None):
        settings = get_settings()
        self.queue: asyncio.Queue[tuple[UUID, Callable, dict]] = asyncio.Queue()
        self.max_concurrent = max_concurrent or settings.max_concurrent_jobs
        self._workers: list[asyncio.Task] = []
        self._job_handlers: dict[str, Callable] = {}

    def register_handler(self, job_type: str, handler: Callable) -> None:
        """Register a handler function for a job type."""
        self._job_handlers[job_type] = handler

    async def start(self) -> None:
        logger.info(f"Starting {self.max_concurrent} job workers")
        for _ in range(self.max_concurrent):
            task = asyncio.create_task(self._worker())
            self._workers.append(task)

        # Recover queued jobs from database
        await self._recover_jobs()
        logger.info("Job queue started")

    async def _recover_jobs(self) -> None:
        """Re-queue any jobs that were left in queued/running state."""
        async with async_session_factory() as session:
            result = await session.execute(select(Job).where(Job.status.in_(["queued", "running"])))
            jobs = list(result.scalars().all())

            for job in jobs:
                if job.type in self._job_handlers:
                    logger.info(f"Recovering job {job.id} ({job.type})")
                    await self.queue.put((job.id, self._job_handlers[job.type], {}))
                else:
                    logger.warning(f"No handler for job type: {job.type}, marking as failed")
                    await session.execute(
                        update(Job)
                        .where(Job.id == job.id)
                        .values(status="failed", error="No handler registered for job type")
                    )
            await session.commit()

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
        async with async_session_factory() as session:
            job = Job(type=job_type, status="queued", progress=0.0)
            session.add(job)
            await session.commit()
            await session.refresh(job)
            job_id = job.id

        await self.queue.put((job_id, fn, kwargs))
        return job

    async def get(self, job_id: str) -> Job | None:
        async with async_session_factory() as session:
            result = await session.execute(select(Job).where(Job.id == UUID(job_id)))
            return result.scalar_one_or_none()

    async def list_jobs(
        self,
        status: str | None = None,
        limit: int = 100,
    ) -> list[Job]:
        async with async_session_factory() as session:
            stmt = select(Job).order_by(Job.created_at.desc()).limit(limit)
            if status:
                stmt = stmt.where(Job.status == status)
            result = await session.execute(stmt)
            return list(result.scalars().all())

    async def cancel(self, job_id: str) -> Job | None:
        """Cancel a job. Only queued/running jobs can be cancelled."""
        async with async_session_factory() as session:
            result = await session.execute(select(Job).where(Job.id == UUID(job_id)))
            job = result.scalar_one_or_none()
            if not job:
                return None

            if job.status in ("queued", "running"):
                await session.execute(
                    update(Job)
                    .where(Job.id == UUID(job_id))
                    .values(
                        status="cancelled",
                        completed_at=datetime.now(UTC).replace(tzinfo=None),
                    )
                )
                await session.commit()
                await session.refresh(job)

            return job

    async def _worker(self) -> None:
        logger.info("Job worker started")
        while True:
            try:
                job_id, fn, kwargs = await self.queue.get()
                logger.info(f"Worker picked up job {job_id}")

                async with async_session_factory() as session:
                    await session.execute(
                        update(Job)
                        .where(Job.id == job_id)
                        .values(status="running", started_at=datetime.now(UTC).replace(tzinfo=None))
                    )
                    await session.commit()

                handle = JobHandle(job_id)
                try:
                    result = await fn(job=handle, **kwargs)
                    # Check if job was cancelled during execution
                    async with async_session_factory() as session:
                        check = await session.execute(select(Job.status).where(Job.id == job_id))
                        current_status = check.scalar_one_or_none()
                        if current_status == "cancelled":
                            logger.info(f"Job {job_id} was cancelled during execution")
                        else:
                            await session.execute(
                                update(Job)
                                .where(Job.id == job_id)
                                .values(
                                    status="completed",
                                    progress=1.0,
                                    result=result,
                                    completed_at=datetime.now(UTC).replace(tzinfo=None),
                                )
                            )
                            await session.commit()
                            logger.info(f"Job {job_id} completed")
                except Exception as e:
                    logger.exception(f"Job {job_id} failed: {e}")
                    async with async_session_factory() as session:
                        await session.execute(
                            update(Job)
                            .where(Job.id == job_id)
                            .values(
                                status="failed",
                                error=str(e),
                                completed_at=datetime.now(UTC).replace(tzinfo=None),
                            )
                        )
                        await session.commit()
                finally:
                    self.queue.task_done()
            except asyncio.CancelledError:
                logger.info("Worker cancelled")
                raise
            except Exception as e:
                logger.exception(f"Worker error: {e}")


job_queue: JobQueue | None = None
