import asyncio
import dataclasses
import logging
from collections.abc import Callable, Coroutine
from datetime import datetime, UTC
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select, update

from src.config import get_settings
from src.db.models import Job
from src.db.session import async_session_factory

logger = logging.getLogger(__name__)


def _isoformat(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    s = dt.isoformat()
    return s if s.endswith("Z") else s + "Z"


@dataclasses.dataclass(slots=True)
class JobEvent:
    """Published when job state changes."""

    job_id: str
    type: str
    status: str
    progress: float
    result: dict | None = None
    error: str | None = None
    started_at: str | None = None
    completed_at: str | None = None


class JobEventBus:
    """In-process pub/sub for job state changes."""

    def __init__(self) -> None:
        self._subscribers: dict[str, tuple[asyncio.Queue[JobEvent], str | None]] = {}

    def subscribe(self, job_id: str | None = None) -> tuple[str, asyncio.Queue[JobEvent]]:
        """Subscribe to events. Returns (subscriber_id, queue).

        If job_id is provided, only events for that job are delivered.
        """
        sub_id = str(uuid4())
        q: asyncio.Queue[JobEvent] = asyncio.Queue(maxsize=256)
        self._subscribers[sub_id] = (q, job_id)
        return sub_id, q

    def unsubscribe(self, sub_id: str) -> None:
        self._subscribers.pop(sub_id, None)

    def publish(self, event: JobEvent) -> None:
        for _sub_id, (q, filter_id) in list(self._subscribers.items()):
            if filter_id is not None and filter_id != event.job_id:
                continue
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
                try:
                    q.put_nowait(event)
                except asyncio.QueueFull:
                    pass


class JobCancelledError(Exception):
    """Raised when a job is cancelled during execution."""


class JobHandle:
    """Handle for updating job progress during execution."""

    def __init__(
        self,
        job_id: UUID,
        cancel_event: asyncio.Event,
        job_type: str = "",
        event_bus: JobEventBus | None = None,
        started_at: datetime | None = None,
    ):
        self.id = str(job_id)
        self._progress = 0.0
        self._result: dict | None = None
        self._cancel_event = cancel_event
        self._job_type = job_type
        self._event_bus = event_bus
        self._started_at = started_at

    @property
    def cancelled(self) -> bool:
        return self._cancel_event.is_set()

    def check_cancelled(self) -> None:
        """Raise JobCancelledError if this job has been cancelled."""
        if self._cancel_event.is_set():
            raise JobCancelledError(f"Job {self.id} was cancelled")

    @property
    def progress(self) -> float:
        return self._progress

    @progress.setter
    def progress(self, value: float) -> None:
        self._progress = value
        asyncio.create_task(self._sync())
        self._publish("running")

    @property
    def result(self) -> dict | None:
        return self._result

    @result.setter
    def result(self, value: dict) -> None:
        self._result = value
        asyncio.create_task(self._sync())
        self._publish("running")

    def _publish(self, status: str) -> None:
        if self._event_bus:
            self._event_bus.publish(JobEvent(
                job_id=self.id,
                type=self._job_type,
                status=status,
                progress=self._progress,
                result=self._result,
                started_at=_isoformat(self._started_at),
            ))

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
    def __init__(
        self,
        max_concurrent: int | None = None,
        event_bus: JobEventBus | None = None,
    ):
        settings = get_settings()
        self.queue: asyncio.Queue[tuple[UUID, str, Callable, dict]] = asyncio.Queue()
        self.max_concurrent = max_concurrent or settings.max_concurrent_jobs
        self._workers: list[asyncio.Task] = []
        self._job_handlers: dict[str, Callable] = {}
        self._cancel_events: dict[UUID, asyncio.Event] = {}
        self._running_tasks: dict[UUID, asyncio.Task] = {}
        self._shutting_down = False
        self._event_bus = event_bus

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
                    await self.queue.put((job.id, job.type, self._job_handlers[job.type], {}))
                else:
                    logger.warning(f"No handler for job type: {job.type}, marking as failed")
                    await session.execute(
                        update(Job)
                        .where(Job.id == job.id)
                        .values(status="failed", error="No handler registered for job type")
                    )
            await session.commit()

    async def stop(self) -> None:
        self._shutting_down = True
        # Cancel running handler tasks so they don't block shutdown
        for task in self._running_tasks.values():
            task.cancel()
        for task in self._workers:
            task.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)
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

        await self.queue.put((job_id, job_type, fn, kwargs))

        if self._event_bus:
            self._event_bus.publish(JobEvent(
                job_id=str(job_id),
                type=job_type,
                status="queued",
                progress=0.0,
            ))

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

    async def cancel(self, job_id: str) -> tuple[Job | None, bool]:
        """Cancel a job. Returns (job, was_cancelled).

        was_cancelled is False if the job is in a terminal state.
        """
        uid = UUID(job_id)
        async with async_session_factory() as session:
            result = await session.execute(select(Job).where(Job.id == uid))
            job = result.scalar_one_or_none()
            if not job:
                return None, False

            if job.status in ("completed", "failed", "cancelled"):
                return job, False

            completed_at = datetime.now(UTC)

            # Mark as cancelled in DB
            await session.execute(
                update(Job)
                .where(Job.id == uid)
                .values(
                    status="cancelled",
                    error="Cancelled by user",
                    completed_at=completed_at,
                )
            )
            await session.commit()
            await session.refresh(job)

        if self._event_bus:
            self._event_bus.publish(JobEvent(
                job_id=str(uid),
                type=job.type,
                status="cancelled",
                progress=job.progress,
                error="Cancelled by user",
                started_at=_isoformat(job.started_at),
                completed_at=_isoformat(completed_at),
            ))

        # Signal the cancel event so the handler can stop cooperatively
        event = self._cancel_events.get(uid)
        if event:
            event.set()

        # Cancel the asyncio task if it's running
        task = self._running_tasks.get(uid)
        if task and not task.done():
            task.cancel()

        return job, True

    async def _worker(self) -> None:
        logger.info("Job worker started")
        while True:
            try:
                job_id, job_type, fn, kwargs = await self.queue.get()
                logger.info(f"Worker picked up job {job_id}")

                # Check if job was already cancelled while queued
                async with async_session_factory() as session:
                    check = await session.execute(select(Job.status).where(Job.id == job_id))
                    current_status = check.scalar_one_or_none()

                if current_status in ("cancelled", "completed", "failed"):
                    logger.info(f"Skipping job {job_id} (status: {current_status})")
                    self.queue.task_done()
                    continue

                started_at = datetime.now(UTC)
                async with async_session_factory() as session:
                    await session.execute(
                        update(Job)
                        .where(Job.id == job_id)
                        .values(status="running", started_at=started_at)
                    )
                    await session.commit()

                if self._event_bus:
                    self._event_bus.publish(JobEvent(
                        job_id=str(job_id),
                        type=job_type,
                        status="running",
                        progress=0.0,
                        started_at=_isoformat(started_at),
                    ))

                cancel_event = asyncio.Event()
                self._cancel_events[job_id] = cancel_event
                handle = JobHandle(
                    job_id, cancel_event,
                    job_type=job_type,
                    event_bus=self._event_bus,
                    started_at=started_at,
                )

                # Run handler in a separate task so cancel() can
                # interrupt it without killing the worker loop.
                handler_task = asyncio.create_task(fn(job=handle, **kwargs))
                self._running_tasks[job_id] = handler_task

                try:
                    result = await handler_task

                    # Handler finished -- mark completed unless cancelled
                    if cancel_event.is_set():
                        logger.info(f"Job {job_id} was cancelled during execution")
                    else:
                        completed_at = datetime.now(UTC)
                        async with async_session_factory() as session:
                            await session.execute(
                                update(Job)
                                .where(Job.id == job_id)
                                .values(
                                    status="completed",
                                    progress=1.0,
                                    result=result,
                                    completed_at=completed_at,
                                )
                            )
                            await session.commit()
                            logger.info(f"Job {job_id} completed")

                        if self._event_bus:
                            self._event_bus.publish(JobEvent(
                                job_id=str(job_id),
                                type=job_type,
                                status="completed",
                                progress=1.0,
                                result=result,
                                completed_at=_isoformat(completed_at),
                                started_at=_isoformat(started_at),
                            ))

                except (JobCancelledError, asyncio.CancelledError):
                    if self._shutting_down:
                        # Leave job in "running" state so _recover_jobs
                        # re-queues it on next startup.
                        logger.info(f"Job {job_id} interrupted by shutdown, will resume on restart")
                    else:
                        logger.info(f"Job {job_id} cancelled")
                        completed_at = datetime.now(UTC)
                        # DB already updated by cancel(), just ensure it's set
                        async with async_session_factory() as session:
                            await session.execute(
                                update(Job)
                                .where(Job.id == job_id)
                                .where(Job.status != "cancelled")
                                .values(
                                    status="cancelled",
                                    error="Cancelled by user",
                                    completed_at=completed_at,
                                )
                            )
                            await session.commit()

                        if self._event_bus:
                            self._event_bus.publish(JobEvent(
                                job_id=str(job_id),
                                type=job_type,
                                status="cancelled",
                                progress=handle.progress,
                                error="Cancelled by user",
                                completed_at=_isoformat(completed_at),
                                started_at=_isoformat(started_at),
                            ))

                except Exception as e:
                    logger.exception(f"Job {job_id} failed: {e}")
                    completed_at = datetime.now(UTC)
                    async with async_session_factory() as session:
                        await session.execute(
                            update(Job)
                            .where(Job.id == job_id)
                            .values(
                                status="failed",
                                error=str(e),
                                completed_at=completed_at,
                            )
                        )
                        await session.commit()

                    if self._event_bus:
                        self._event_bus.publish(JobEvent(
                            job_id=str(job_id),
                            type=job_type,
                            status="failed",
                            progress=handle.progress,
                            error=str(e),
                            completed_at=_isoformat(completed_at),
                            started_at=_isoformat(started_at),
                        ))

                finally:
                    self._cancel_events.pop(job_id, None)
                    self._running_tasks.pop(job_id, None)
                    self.queue.task_done()

            except asyncio.CancelledError:
                logger.info("Worker shutting down")
                raise
            except Exception as e:
                logger.exception(f"Worker error: {e}")


job_queue: JobQueue | None = None
job_event_bus: JobEventBus | None = None
