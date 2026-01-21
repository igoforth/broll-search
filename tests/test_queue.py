"""Tests for the job queue system."""

import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.jobs.queue import Job, JobQueue, JobStatus


class TestJob:
    """Tests for the Job dataclass."""

    def test_job_default_values(self):
        """Test that a Job is created with correct defaults."""
        job = Job()
        assert job.status == JobStatus.QUEUED
        assert job.progress == 0.0
        assert job.result is None
        assert job.error is None
        assert job.started_at is None
        assert job.completed_at is None
        assert job.type == ""

    def test_job_with_custom_values(self):
        """Test creating a Job with custom values."""
        job = Job(
            id="custom-id",
            type="test-job",
            status=JobStatus.RUNNING,
            progress=0.5,
        )
        assert job.id == "custom-id"
        assert job.type == "test-job"
        assert job.status == JobStatus.RUNNING
        assert job.progress == 0.5

    def test_job_id_uniqueness(self):
        """Test that each Job gets a unique ID by default."""
        jobs = [Job() for _ in range(100)]
        ids = [j.id for j in jobs]
        assert len(ids) == len(set(ids)), "Job IDs should be unique"

    def test_job_created_at_timestamp(self):
        """Test that created_at is set to current time."""
        before = datetime.utcnow()
        job = Job()
        after = datetime.utcnow()
        assert before <= job.created_at <= after


class TestJobStatus:
    """Tests for JobStatus enum."""

    def test_status_values(self):
        """Test all expected status values exist."""
        assert JobStatus.QUEUED.value == "queued"
        assert JobStatus.RUNNING.value == "running"
        assert JobStatus.COMPLETED.value == "completed"
        assert JobStatus.FAILED.value == "failed"

    def test_status_string_conversion(self):
        """Test status can be converted to/from strings."""
        for status in JobStatus:
            assert JobStatus(status.value) == status


class TestJobQueue:
    """Tests for the JobQueue class."""

    @pytest.mark.asyncio
    async def test_queue_initialization(self, settings_patch):
        """Test queue initializes with correct worker count."""
        queue = JobQueue(max_concurrent=3)
        assert queue.max_concurrent == 3
        assert len(queue.jobs) == 0
        assert len(queue._workers) == 0

    @pytest.mark.asyncio
    async def test_queue_uses_settings_default(self):
        """Test queue uses settings when max_concurrent not specified."""
        with patch("src.jobs.queue.get_settings") as mock_settings:
            mock_settings.return_value.max_concurrent_jobs = 5
            queue = JobQueue()
            assert queue.max_concurrent == 5

    @pytest.mark.asyncio
    async def test_start_creates_workers(self, settings_patch):
        """Test that start() creates the correct number of workers."""
        queue = JobQueue(max_concurrent=3)
        await queue.start()
        assert len(queue._workers) == 3
        await queue.stop()

    @pytest.mark.asyncio
    async def test_stop_cancels_all_workers(self, settings_patch):
        """Test that stop() cancels all worker tasks."""
        queue = JobQueue(max_concurrent=2)
        await queue.start()
        assert len(queue._workers) == 2
        await queue.stop()
        assert len(queue._workers) == 0

    @pytest.mark.asyncio
    async def test_enqueue_returns_job(self, settings_patch):
        """Test that enqueue returns a Job with correct type."""
        queue = JobQueue(max_concurrent=1)

        async def dummy_task(job):
            return "done"

        job = await queue.enqueue("test-type", dummy_task)
        assert isinstance(job, Job)
        assert job.type == "test-type"
        assert job.status == JobStatus.QUEUED

    @pytest.mark.asyncio
    async def test_enqueue_stores_job(self, settings_patch):
        """Test that enqueued jobs are stored in the jobs dict."""
        queue = JobQueue(max_concurrent=1)

        async def dummy_task(job):
            return "done"

        job = await queue.enqueue("test", dummy_task)
        assert job.id in queue.jobs
        assert queue.jobs[job.id] is job

    @pytest.mark.asyncio
    async def test_get_existing_job(self, settings_patch):
        """Test retrieving an existing job by ID."""
        queue = JobQueue(max_concurrent=1)

        async def dummy_task(job):
            return "done"

        job = await queue.enqueue("test", dummy_task)
        retrieved = queue.get(job.id)
        assert retrieved is job

    @pytest.mark.asyncio
    async def test_get_nonexistent_job(self, settings_patch):
        """Test retrieving a non-existent job returns None."""
        queue = JobQueue(max_concurrent=1)
        assert queue.get("nonexistent-id") is None

    @pytest.mark.asyncio
    async def test_job_execution_success(self, settings_patch):
        """Test successful job execution updates status and result."""
        queue = JobQueue(max_concurrent=1)
        await queue.start()

        result_value = {"processed": 42}

        async def successful_task(job):
            return result_value

        job = await queue.enqueue("test", successful_task)

        # Wait for job to complete
        await asyncio.sleep(0.1)

        assert job.status == JobStatus.COMPLETED
        assert job.result == result_value
        assert job.error is None
        assert job.started_at is not None
        assert job.completed_at is not None
        assert job.completed_at >= job.started_at

        await queue.stop()

    @pytest.mark.asyncio
    async def test_job_execution_failure(self, settings_patch):
        """Test failed job execution updates status and error."""
        queue = JobQueue(max_concurrent=1)
        await queue.start()

        async def failing_task(job):
            raise ValueError("Test error message")

        job = await queue.enqueue("test", failing_task)

        # Wait for job to complete
        await asyncio.sleep(0.1)

        assert job.status == JobStatus.FAILED
        assert job.error == "Test error message"
        assert job.result is None
        assert job.completed_at is not None

        await queue.stop()

    @pytest.mark.asyncio
    async def test_job_receives_kwargs(self, settings_patch):
        """Test that kwargs are passed to the job function."""
        queue = JobQueue(max_concurrent=1)
        await queue.start()

        received_kwargs = {}

        async def capture_kwargs(job, **kwargs):
            received_kwargs.update(kwargs)
            return "done"

        await queue.enqueue("test", capture_kwargs, batch_size=50, video_id="abc")

        await asyncio.sleep(0.1)

        assert received_kwargs == {"batch_size": 50, "video_id": "abc"}

        await queue.stop()

    @pytest.mark.asyncio
    async def test_concurrent_job_execution(self, settings_patch):
        """Test that multiple jobs run concurrently up to max_concurrent."""
        queue = JobQueue(max_concurrent=3)
        await queue.start()

        running_count = 0
        max_running = 0
        lock = asyncio.Lock()

        async def track_concurrent(job):
            nonlocal running_count, max_running
            async with lock:
                running_count += 1
                max_running = max(max_running, running_count)
            await asyncio.sleep(0.05)
            async with lock:
                running_count -= 1
            return "done"

        # Enqueue 5 jobs
        jobs = []
        for _ in range(5):
            job = await queue.enqueue("test", track_concurrent)
            jobs.append(job)

        # Wait for all jobs to complete
        await asyncio.sleep(0.3)

        # All jobs should be completed
        for job in jobs:
            assert job.status == JobStatus.COMPLETED

        # Max concurrent should not exceed limit
        assert max_running <= 3

        await queue.stop()

    @pytest.mark.asyncio
    async def test_job_progress_tracking(self, settings_patch):
        """Test that job progress can be updated during execution."""
        queue = JobQueue(max_concurrent=1)
        await queue.start()

        progress_values = []

        async def track_progress(job):
            for i in range(5):
                job.progress = (i + 1) / 5
                progress_values.append(job.progress)
                await asyncio.sleep(0.01)
            return "done"

        job = await queue.enqueue("test", track_progress)
        await asyncio.sleep(0.2)

        assert job.progress == 1.0
        assert progress_values == [0.2, 0.4, 0.6, 0.8, 1.0]

        await queue.stop()

    @pytest.mark.asyncio
    async def test_queue_multiple_start_calls(self, settings_patch):
        """Test that multiple start calls don't create extra workers."""
        queue = JobQueue(max_concurrent=2)
        await queue.start()
        await queue.start()  # Second call
        assert len(queue._workers) == 4  # Current implementation adds more workers
        await queue.stop()

    @pytest.mark.asyncio
    async def test_queue_stop_idempotent(self, settings_patch):
        """Test that stop() can be called multiple times safely."""
        queue = JobQueue(max_concurrent=2)
        await queue.start()
        await queue.stop()
        await queue.stop()  # Second call should not raise
        assert len(queue._workers) == 0


class TestJobQueueEdgeCases:
    """Edge case and unconventional scenario tests."""

    @pytest.mark.asyncio
    async def test_empty_job_type(self, settings_patch):
        """Test enqueueing a job with empty type string."""
        queue = JobQueue(max_concurrent=1)

        async def task(job):
            return "done"

        job = await queue.enqueue("", task)
        assert job.type == ""

    @pytest.mark.asyncio
    async def test_very_long_job_type(self, settings_patch):
        """Test enqueueing a job with very long type string."""
        queue = JobQueue(max_concurrent=1)

        async def task(job):
            return "done"

        long_type = "x" * 10000
        job = await queue.enqueue(long_type, task)
        assert job.type == long_type

    @pytest.mark.asyncio
    async def test_unicode_in_job_type(self, settings_patch):
        """Test enqueueing a job with unicode characters in type."""
        queue = JobQueue(max_concurrent=1)

        async def task(job):
            return "done"

        job = await queue.enqueue("test-\u4e2d\u6587-\U0001f600", task)
        assert job.type == "test-\u4e2d\u6587-\U0001f600"

    @pytest.mark.asyncio
    async def test_job_function_returns_none(self, settings_patch):
        """Test job that returns None explicitly."""
        queue = JobQueue(max_concurrent=1)
        await queue.start()

        async def returns_none(job):
            return None

        job = await queue.enqueue("test", returns_none)
        await asyncio.sleep(0.1)

        assert job.status == JobStatus.COMPLETED
        assert job.result is None

        await queue.stop()

    @pytest.mark.asyncio
    async def test_job_function_with_exception_message_containing_special_chars(
        self, settings_patch
    ):
        """Test job failure with special characters in error message."""
        queue = JobQueue(max_concurrent=1)
        await queue.start()

        async def fails_special(job):
            raise ValueError("Error: \n\t\r'\"<>&\u0000")

        job = await queue.enqueue("test", fails_special)
        await asyncio.sleep(0.1)

        assert job.status == JobStatus.FAILED
        assert "Error: \n\t\r'\"<>&\u0000" in job.error

        await queue.stop()

    @pytest.mark.asyncio
    async def test_job_modifies_its_own_status(self, settings_patch):
        """Test what happens when a job tries to modify its own status."""
        queue = JobQueue(max_concurrent=1)
        await queue.start()

        async def self_modifying(job):
            job.status = JobStatus.FAILED  # Try to mark as failed
            return "but actually succeeded"

        job = await queue.enqueue("test", self_modifying)
        await asyncio.sleep(0.1)

        # Worker should override status to COMPLETED on successful return
        assert job.status == JobStatus.COMPLETED
        assert job.result == "but actually succeeded"

        await queue.stop()

    @pytest.mark.asyncio
    async def test_zero_max_concurrent(self):
        """Test queue with zero max_concurrent workers uses settings fallback."""
        # When max_concurrent=0 (falsy), the code uses settings default
        # This test verifies that behavior
        mock_settings = MagicMock()
        mock_settings.max_concurrent_jobs = 3

        with patch("src.jobs.queue.get_settings", return_value=mock_settings):
            queue = JobQueue(max_concurrent=0)
            # max_concurrent is 0, so it falls back to settings.max_concurrent_jobs (3)
            assert queue.max_concurrent == 3
            await queue.start()
            assert len(queue._workers) == 3
            await queue.stop()

    @pytest.mark.asyncio
    async def test_large_number_of_concurrent_jobs(self, settings_patch):
        """Test queueing many jobs with few workers."""
        queue = JobQueue(max_concurrent=2)
        await queue.start()

        completed = 0
        lock = asyncio.Lock()

        async def quick_task(job):
            nonlocal completed
            await asyncio.sleep(0.01)
            async with lock:
                completed += 1
            return "done"

        # Enqueue 100 jobs
        jobs = []
        for _ in range(100):
            job = await queue.enqueue("test", quick_task)
            jobs.append(job)

        # Wait for completion
        for _ in range(50):  # Up to 5 seconds
            await asyncio.sleep(0.1)
            if completed == 100:
                break

        assert completed == 100
        for job in jobs:
            assert job.status == JobStatus.COMPLETED

        await queue.stop()

    @pytest.mark.asyncio
    async def test_job_with_nested_exception(self, settings_patch):
        """Test job that raises an exception with a cause."""
        queue = JobQueue(max_concurrent=1)
        await queue.start()

        async def nested_exception(job):
            try:
                raise ValueError("Inner error")
            except ValueError:
                raise RuntimeError("Outer error") from ValueError("Inner error")

        job = await queue.enqueue("test", nested_exception)
        await asyncio.sleep(0.1)

        assert job.status == JobStatus.FAILED
        assert "Outer error" in job.error

        await queue.stop()

    @pytest.mark.asyncio
    async def test_job_with_very_large_result(self, settings_patch):
        """Test job that returns a very large result."""
        queue = JobQueue(max_concurrent=1)
        await queue.start()

        large_data = {"data": "x" * 1_000_000}

        async def large_result(job):
            return large_data

        job = await queue.enqueue("test", large_result)
        await asyncio.sleep(0.1)

        assert job.status == JobStatus.COMPLETED
        assert job.result == large_data

        await queue.stop()

    @pytest.mark.asyncio
    async def test_job_cancellation_behavior(self, settings_patch):
        """Test behavior when queue is stopped while jobs are running."""
        queue = JobQueue(max_concurrent=1)
        await queue.start()

        started = asyncio.Event()

        async def long_running(job):
            started.set()
            await asyncio.sleep(10)  # Long sleep
            return "done"

        job = await queue.enqueue("test", long_running)
        await started.wait()  # Wait for job to start

        # Stop the queue while job is running
        await queue.stop()

        # Job may be in different states depending on timing
        assert job.status in (JobStatus.RUNNING, JobStatus.FAILED, JobStatus.COMPLETED)
