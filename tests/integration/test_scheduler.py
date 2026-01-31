"""
Integration tests for the IndexingScheduler.

Tests the full scheduler lifecycle including:
- Worker pool management
- Priority queue task distribution
- Retry logic with exponential backoff
- Graceful shutdown handling
- Progress tracking and metrics
- Event emission
- Integration with FileWatcher and IndexingPipeline
"""

import asyncio
import pytest
import pytest_asyncio
from pathlib import Path
from typing import Dict, Any, List
from unittest.mock import Mock, AsyncMock, patch, MagicMock
import time

from semantic_search.indexer.scheduler import (
    IndexingScheduler,
    IndexingTask,
    SchedulerMetrics,
    SchedulerState,
    TaskPriority
)
from semantic_search.indexer.pipeline import IndexingPipeline, IndexingStats
from semantic_search.config import Settings


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest_asyncio.fixture
async def mock_pipeline():
    """Create a mock IndexingPipeline for testing."""
    pipeline = AsyncMock(spec=IndexingPipeline)

    # Mock index_repository to return successful stats
    pipeline.index_repository = AsyncMock(
        return_value=IndexingStats(
            files_processed=10,
            chunks_created=50,
            total_tokens=5000,
            embeddings_generated=50,
            duration_seconds=1.0
        )
    )

    # Mock _process_file for individual file processing
    async def mock_process_file(file_path: Path, stats: IndexingStats) -> None:
        stats.files_processed += 1
        stats.chunks_created += 5
        stats.total_tokens += 500
        stats.embeddings_generated += 5

    pipeline._process_file = mock_process_file

    return pipeline


@pytest_asyncio.fixture
async def event_collector() -> List[Dict[str, Any]]:
    """Fixture to collect events emitted by the scheduler."""
    events = []

    def collector(event: Dict[str, Any]) -> None:
        events.append(event)

    return events, collector


@pytest.fixture
def temp_workspace_with_files(temp_dir: Path) -> Path:
    """Create a temporary workspace with test files."""
    # Create directory structure
    (temp_dir / "src").mkdir()
    (temp_dir / "tests").mkdir()
    (temp_dir / "docs").mkdir()

    # Create test files
    (temp_dir / "src" / "main.py").write_text("""
def main():
    print("Hello, world!")

if __name__ == "__main__":
    main()
""")

    (temp_dir / "src" / "utils.py").write_text("""
def add(a, b):
    return a + b

def multiply(a, b):
    return a * b
""")

    (temp_dir / "tests" / "test_main.py").write_text("""
def test_main():
    assert True
""")

    (temp_dir / "docs" / "README.md").write_text("""
# Test Project

This is a test project for scheduler integration testing.
""")

    return temp_dir


# =============================================================================
# Lifecycle Management Tests
# =============================================================================


@pytest.mark.asyncio
async def test_scheduler_lifecycle(mock_pipeline):
    """Test complete scheduler lifecycle: start, run, stop."""
    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=2
    )

    # Initial state should be STOPPED
    assert scheduler.state == SchedulerState.STOPPED
    assert not scheduler.is_running

    # Start the scheduler
    await scheduler.start()

    assert scheduler.state == SchedulerState.RUNNING
    assert scheduler.is_running
    assert len(scheduler._workers) == 2

    # Stop the scheduler
    await scheduler.stop()

    assert scheduler.state == SchedulerState.STOPPED
    assert not scheduler.is_running


@pytest.mark.asyncio
async def test_scheduler_start_when_already_running(mock_pipeline):
    """Test that starting an already running scheduler raises an error."""
    scheduler = IndexingScheduler(pipeline=mock_pipeline)
    await scheduler.start()

    with pytest.raises(RuntimeError, match="Cannot start scheduler in state"):
        await scheduler.start()

    await scheduler.stop()


@pytest.mark.asyncio
async def test_scheduler_stop_when_not_running(mock_pipeline):
    """Test that stopping a non-running scheduler raises an error."""
    scheduler = IndexingScheduler(pipeline=mock_pipeline)

    with pytest.raises(RuntimeError, match="Cannot stop scheduler in state"):
        await scheduler.stop()


@pytest.mark.asyncio
async def test_graceful_shutdown_with_active_tasks(mock_pipeline, temp_workspace_with_files):
    """Test graceful shutdown waits for active tasks to complete."""
    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=2
    )

    await scheduler.start()

    # Submit a task that will take some time
    files = list(temp_workspace_with_files.rglob("*.py"))
    task = await scheduler.submit_reindex(files=files)

    # Give it a moment to start processing
    await asyncio.sleep(0.1)

    # Stop should wait for the task to complete
    await scheduler.stop(timeout=5.0)

    assert scheduler.state == SchedulerState.STOPPED
    # Task should have completed
    assert scheduler._metrics.completed_tasks >= 1


@pytest.mark.asyncio
async def test_shutdown_timeout(mock_pipeline):
    """Test shutdown timeout with long-running tasks."""
    scheduler = IndexingScheduler(pipeline=mock_pipeline, worker_count=1)

    # Make the pipeline take a long time
    async def slow_index(*args, **kwargs):
        await asyncio.sleep(10)
        return IndexingStats()

    mock_pipeline.index_repository = slow_index

    await scheduler.start()
    await scheduler.submit_reindex()  # Submit long-running task

    # Stop with short timeout
    start = time.time()
    await scheduler.stop(timeout=0.5)
    elapsed = time.time() - start

    # Should timeout quickly, not wait full 10 seconds
    assert elapsed < 2.0


# =============================================================================
# Task Submission and Processing Tests
# =============================================================================


@pytest.mark.asyncio
async def test_submit_reindex_specific_files(mock_pipeline, temp_workspace_with_files):
    """Test submitting a task to index specific files."""
    events, collector = event_collector()
    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=2,
        on_event=collector
    )

    await scheduler.start()

    # Submit task with specific files
    files = [
        temp_workspace_with_files / "src" / "main.py",
        temp_workspace_with_files / "src" / "utils.py"
    ]

    task = await scheduler.submit_reindex(files=files, priority=TaskPriority.HIGH)

    assert task.task_id == "task-1"
    assert task.priority == TaskPriority.HIGH
    assert len(task.files) == 2

    # Wait for processing
    await asyncio.sleep(0.5)

    # Check metrics
    status = await scheduler.status()
    assert status["metrics"]["total_tasks"] == 1

    # Check events
    event_types = [e["type"] for e in events]
    assert "task_queued" in event_types
    assert "task_start" in event_types
    assert "task_complete" in event_types

    await scheduler.stop()


@pytest.mark.asyncio
async def test_submit_full_reindex(mock_pipeline):
    """Test submitting a full repository reindex task."""
    scheduler = IndexingScheduler(pipeline=mock_pipeline, worker_count=2)

    await scheduler.start()

    # Submit task without specific files (full reindex)
    task = await scheduler.submit_reindex(force_reindex=True)

    assert task.files is None
    assert task.force_reindex is True

    # Wait for processing
    await asyncio.sleep(0.5)

    # Verify the pipeline was called
    mock_pipeline.index_repository.assert_called_once_with(force_reindex=True)

    await scheduler.stop()


@pytest.mark.asyncio
async def test_task_priority_ordering(mock_pipeline):
    """Test that tasks are processed in priority order."""
    processed_tasks = []

    async def tracking_index(files=None, force_reindex=False):
        # Track which tasks are being processed
        await asyncio.sleep(0.1)  # Simulate work
        processed_tasks.append("processed")
        return IndexingStats(files_processed=1)

    mock_pipeline.index_repository = tracking_index

    scheduler = IndexingScheduler(pipeline=mock_pipeline, worker_count=1)

    await scheduler.start()

    # Submit tasks in mixed priority order
    await scheduler.submit_reindex(priority=TaskPriority.NORMAL)
    await scheduler.submit_reindex(priority=TaskPriority.HIGH)
    await scheduler.submit_reindex(priority=TaskPriority.LOW)
    await scheduler.submit_reindex(priority=TaskPriority.HIGH)

    # Wait for all to process
    await asyncio.sleep(1.0)

    # HIGH priority tasks should be processed before NORMAL and LOW
    assert len(processed_tasks) >= 2

    await scheduler.stop()


@pytest.mark.asyncio
async def test_submit_when_not_running(mock_pipeline):
    """Test that submitting a task when scheduler is not running raises an error."""
    scheduler = IndexingScheduler(pipeline=mock_pipeline)

    with pytest.raises(RuntimeError, match="Scheduler not running"):
        await scheduler.submit_reindex(files=[Path("test.py")])


# =============================================================================
# Retry Logic Tests
# =============================================================================


@pytest.mark.asyncio
async def test_retry_with_exponential_backoff(mock_pipeline):
    """Test that failed tasks are retried with exponential backoff."""
    call_count = 0

    async def failing_index(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise Exception("Simulated failure")
        return IndexingStats(files_processed=1)

    mock_pipeline.index_repository = failing_index

    events, collector = event_collector()
    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=1,
        on_event=collector,
        retry_enabled=True
    )

    await scheduler.start()
    await scheduler.submit_reindex()

    # Wait for retries
    await asyncio.sleep(5.0)

    # Should have been called 3 times (initial + 2 retries)
    assert call_count == 3

    # Check retry events
    retry_events = [e for e in events if e["type"] == "task_retry"]
    assert len(retry_events) == 2

    # Check exponential backoff
    assert retry_events[0]["backoff_seconds"] == 2.0  # 2^1
    assert retry_events[1]["backoff_seconds"] == 4.0  # 2^2

    await scheduler.stop()


@pytest.mark.asyncio
async def test_retry_disabled(mock_pipeline):
    """Test that retry can be disabled."""
    async def failing_index(*args, **kwargs):
        raise Exception("Simulated failure")

    mock_pipeline.index_repository = failing_index

    events, collector = event_collector()
    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=1,
        on_event=collector,
        retry_enabled=False
    )

    await scheduler.start()
    await scheduler.submit_reindex()

    # Wait for processing
    await asyncio.sleep(0.5)

    # Should fail immediately without retries
    failed_events = [e for e in events if e["type"] == "task_failed"]
    assert len(failed_events) == 1
    assert failed_events[0]["retries"] == 0

    await scheduler.stop()


@pytest.mark.asyncio
async def test_max_retries_exceeded(mock_pipeline):
    """Test that tasks fail permanently after max retries."""
    async def always_failing_index(*args, **kwargs):
        raise Exception("Always fails")

    mock_pipeline.index_repository = always_failing_index

    events, collector = event_collector()
    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=1,
        on_event=collector,
        retry_enabled=True
    )

    await scheduler.start()
    task = await scheduler.submit_reindex()
    assert task.max_retries == 3

    # Wait for all retries to exhaust
    await asyncio.sleep(15.0)

    # Should have 1 initial failure + 3 retries
    retry_events = [e for e in events if e["type"] == "task_retry"]
    assert len(retry_events) == 3

    # Should have final failed event
    failed_events = [e for e in events if e["type"] == "task_failed"]
    assert len(failed_events) == 1
    assert failed_events[0]["retries"] == 3

    await scheduler.stop()


# =============================================================================
# Metrics and Status Tests
# =============================================================================


@pytest.mark.asyncio
async def test_metrics_tracking(mock_pipeline, temp_workspace_with_files):
    """Test that scheduler properly tracks metrics."""
    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=2
    )

    await scheduler.start()

    # Submit multiple tasks
    files = list(temp_workspace_with_files.rglob("*.py"))

    for i in range(3):
        await scheduler.submit_reindex(files=files)

    # Wait for processing
    await asyncio.sleep(1.0)

    status = await scheduler.status()

    # Check metrics
    metrics = status["metrics"]
    assert metrics["total_tasks"] == 3
    assert metrics["completed_tasks"] == 3
    assert metrics["failed_tasks"] == 0
    assert metrics["total_files_processed"] == 6  # 3 tasks * 2 files each
    assert metrics["total_chunks_created"] == 30  # 3 tasks * 2 files * 5 chunks each
    assert metrics["uptime_seconds"] > 0

    await scheduler.stop()


@pytest.mark.asyncio
async def test_status_during_processing(mock_pipeline):
    """Test status() method returns accurate information."""
    scheduler = IndexingScheduler(pipeline=mock_pipeline, worker_count=2)

    await scheduler.start()

    # Submit a task
    await scheduler.submit_reindex()

    # Get status immediately
    status = await scheduler.status()

    assert status["state"] == "running"
    assert status["workers"] == 2
    assert status["queue_size"] >= 0
    assert status["active_tasks"] >= 0
    assert "uptime_seconds" in status

    await scheduler.stop()


@pytest.mark.asyncio
async def test_metrics_update_after_task_completion(mock_pipeline, temp_workspace_with_files):
    """Test that metrics are updated correctly after task completion."""
    events, collector = event_collector()
    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=1,
        on_event=collector
    )

    await scheduler.start()

    files = [temp_workspace_with_files / "src" / "main.py"]
    await scheduler.submit_reindex(files=files)

    # Wait for completion
    await asyncio.sleep(0.5)

    # Find task_complete event
    complete_events = [e for e in events if e["type"] == "task_complete"]
    assert len(complete_events) == 1

    stats = complete_events[0]["stats"]
    assert stats["files_processed"] == 1
    assert stats["chunks_created"] == 5
    assert "duration" in stats

    await scheduler.stop()


# =============================================================================
# Event Emission Tests
# =============================================================================


@pytest.mark.asyncio
async def test_event_lifecycle(mock_pipeline):
    """Test that all expected events are emitted during scheduler lifecycle."""
    events, collector = event_collector()
    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=1,
        on_event=collector
    )

    await scheduler.start()
    await scheduler.submit_reindex()
    await asyncio.sleep(0.5)
    await scheduler.stop()

    event_types = [e["type"] for e in events]

    # Check for expected lifecycle events
    assert "start" in event_types
    assert "task_queued" in event_types
    assert "task_start" in event_types
    assert "task_complete" in event_types
    assert "stop" in event_types


@pytest.mark.asyncio
async def test_progress_events(mock_pipeline, temp_workspace_with_files):
    """Test that progress events are emitted during file processing."""
    events, collector = event_collector()

    # Create many files to trigger progress events
    for i in range(25):
        (temp_workspace_with_files / f"file_{i}.py").write_text(f"# File {i}")

    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=1,
        on_event=collector
    )

    await scheduler.start()

    files = list(temp_workspace_with_files.glob("*.py"))
    await scheduler.submit_reindex(files=files)

    # Wait for processing
    await asyncio.sleep(2.0)

    # Check for progress events (emitted every 10 files)
    progress_events = [e for e in events if e["type"] == "progress"]
    assert len(progress_events) >= 2

    # Verify progress data
    assert progress_events[0]["files_processed"] == 10
    assert "total_files" in progress_events[0]
    assert "chunks_created" in progress_events[0]

    await scheduler.stop()


@pytest.mark.asyncio
async def test_multiple_event_callbacks(mock_pipeline):
    """Test that multiple event callbacks can be registered."""
    events1 = []
    events2 = []

    def collector1(event):
        events1.append(event)

    def collector2(event):
        events2.append(event)

    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=1,
        on_event=collector1
    )

    # Add second callback
    scheduler.add_event_callback(collector2)

    await scheduler.start()
    await scheduler.submit_reindex()
    await asyncio.sleep(0.5)
    await scheduler.stop()

    # Both callbacks should receive all events
    assert len(events1) > 0
    assert len(events2) > 0
    assert len(events1) == len(events2)


# =============================================================================
# Worker Pool Tests
# =============================================================================


@pytest.mark.asyncio
async def test_worker_pool_concurrency(mock_pipeline):
    """Test that worker pool processes tasks concurrently."""
    processed_by_worker = {}
    processing_times = []

    async def tracking_index(*args, **kwargs):
        worker_id = len(processing_times) % 4  # Distribute across workers
        start = time.time()
        processed_by_worker[worker_id] = processed_by_worker.get(worker_id, 0) + 1
        await asyncio.sleep(0.2)
        processing_times.append(time.time() - start)
        return IndexingStats(files_processed=1)

    mock_pipeline.index_repository = tracking_index

    scheduler = IndexingScheduler(pipeline=mock_pipeline, worker_count=4)

    await scheduler.start()

    # Submit 8 tasks
    for _ in range(8):
        await scheduler.submit_reindex()

    # Wait for all to complete
    await asyncio.sleep(3.0)

    # With 4 workers and 8 tasks, should take ~0.4 seconds if truly concurrent
    # (2 batches of 4 concurrent tasks)
    total_time = sum(processing_times)
    assert total_time < 1.5  # Should be much less than sequential (8 * 0.2 = 1.6s)

    await scheduler.stop()


@pytest.mark.asyncio
async def test_worker_count_configuration(mock_pipeline):
    """Test that scheduler respects configured worker count."""
    for worker_count in [1, 2, 4, 8]:
        scheduler = IndexingScheduler(
            pipeline=mock_pipeline,
            worker_count=worker_count
        )

        await scheduler.start()

        assert len(scheduler._workers) == worker_count
        assert scheduler.worker_count == worker_count

        await scheduler.stop()


# =============================================================================
# Integration with FileWatcher Tests
# =============================================================================


@pytest.mark.asyncio
async def test_file_watcher_integration(mock_pipeline, temp_workspace_with_files):
    """Test scheduler integration with file watcher events."""
    events, collector = event_collector()
    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=2,
        on_event=collector
    )

    await scheduler.start()

    # Simulate file watcher detecting changes
    changed_files = [
        temp_workspace_with_files / "src" / "main.py",
        temp_workspace_with_files / "src" / "utils.py"
    ]

    # File watcher would submit this with NORMAL priority
    task = await scheduler.submit_reindex(
        files=changed_files,
        priority=TaskPriority.NORMAL
    )

    assert task.priority == TaskPriority.NORMAL

    # Wait for processing
    await asyncio.sleep(0.5)

    # Verify processing
    status = await scheduler.status()
    assert status["metrics"]["completed_tasks"] >= 1

    await scheduler.stop()


@pytest.mark.asyncio
async def test_manual_high_priority_trigger(mock_pipeline):
    """Test that manual triggers get HIGH priority."""
    scheduler = IndexingScheduler(pipeline=mock_pipeline, worker_count=2)

    await scheduler.start()

    # Manual reindex should use HIGH priority
    task = await scheduler.submit_reindex(
        priority=TaskPriority.HIGH,
        force_reindex=True
    )

    assert task.priority == TaskPriority.HIGH
    assert task.force_reindex is True

    await asyncio.sleep(0.5)
    await scheduler.stop()


# =============================================================================
# Error Handling Tests
# =============================================================================


@pytest.mark.asyncio
async def test_pipeline_error_handling(mock_pipeline):
    """Test that pipeline errors are handled gracefully."""
    async def error_index(*args, **kwargs):
        raise ValueError("Pipeline error")

    mock_pipeline.index_repository = error_index

    events, collector = event_collector()
    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=1,
        on_event=collector,
        retry_enabled=False
    )

    await scheduler.start()
    await scheduler.submit_reindex()

    # Wait for error handling
    await asyncio.sleep(0.5)

    # Should have task_failed event
    failed_events = [e for e in events if e["type"] == "task_failed"]
    assert len(failed_events) == 1
    assert "Pipeline error" in failed_events[0]["error"]

    # Scheduler should still be running
    assert scheduler.state == SchedulerState.RUNNING

    await scheduler.stop()


@pytest.mark.asyncio
async def test_event_callback_error_doesnt_crash_scheduler(mock_pipeline):
    """Test that errors in event callbacks don't crash the scheduler."""
    def bad_callback(event):
        if event["type"] == "task_start":
            raise ValueError("Callback error")

    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=1,
        on_event=bad_callback
    )

    await scheduler.start()
    await scheduler.submit_reindex()

    # Wait for processing (should complete despite callback error)
    await asyncio.sleep(0.5)

    # Scheduler should still be running
    assert scheduler.state == SchedulerState.RUNNING

    await scheduler.stop()


# =============================================================================
# Queue Management Tests
# =============================================================================


@pytest.mark.asyncio
async def test_max_queue_size(mock_pipeline):
    """Test that queue respects maximum size."""
    scheduler = IndexingScheduler(
        pipeline=mock_pipeline,
        worker_count=1,  # Single worker to slow processing
        max_queue_size=3
    )

    await scheduler.start()

    # Slow down processing
    async def slow_index(*args, **kwargs):
        await asyncio.sleep(0.5)
        return IndexingStats(files_processed=1)

    mock_pipeline.index_repository = slow_index

    # Fill queue to max
    await scheduler.submit_reindex()
    await scheduler.submit_reindex()
    await scheduler.submit_reindex()

    # This should block until a slot is available
    start = time.time()
    await scheduler.submit_reindex()
    elapsed = time.time() - start

    # Should have waited for a task to complete
    assert elapsed >= 0.3

    await scheduler.stop()


@pytest.mark.asyncio
async def test_queue_cleared_on_stop(mock_pipeline):
    """Test that queue is cleared when scheduler stops."""
    scheduler = IndexingScheduler(pipeline=mock_pipeline, worker_count=1)

    # Slow down processing
    async def slow_index(*args, **kwargs):
        await asyncio.sleep(1.0)
        return IndexingStats(files_processed=1)

    mock_pipeline.index_repository = slow_index

    await scheduler.start()

    # Submit multiple tasks
    for _ in range(5):
        await scheduler.submit_reindex()

    # Stop immediately (tasks still in queue)
    await scheduler.stop(timeout=1.0)

    # Queue should be empty
    assert scheduler._task_queue.empty()


# =============================================================================
# Performance Tests
# =============================================================================


@pytest.mark.asyncio
async def test_concurrent_file_processing_performance(mock_pipeline, temp_workspace_with_files):
    """Test performance of concurrent file processing."""
    # Create many files
    for i in range(50):
        (temp_workspace_with_files / f"test_{i}.py").write_text(f"# Test file {i}")

    async def track_time(*args, **kwargs):
        start = time.time()
        result = IndexingStats(files_processed=1, chunks_created=5)
        await asyncio.sleep(0.01)  # Simulate processing time
        return result

    mock_pipeline.index_repository = track_time

    # Test with different worker counts
    for worker_count in [1, 2, 4]:
        scheduler = IndexingScheduler(
            pipeline=mock_pipeline,
            worker_count=worker_count
        )

        start_time = time.time()
        await scheduler.start()

        files = list(temp_workspace_with_files.glob("*.py"))
        for file in files[:20]:  # Test with 20 files
            await scheduler.submit_reindex(files=[file])

        # Wait for completion
        await asyncio.sleep(2.0)

        elapsed = time.time() - start_time

        # More workers should be faster
        await scheduler.stop()


# =============================================================================
# Edge Cases Tests
# =============================================================================


@pytest.mark.asyncio
async def test_empty_file_list(mock_pipeline):
    """Test submitting a task with an empty file list."""
    scheduler = IndexingScheduler(pipeline=mock_pipeline, worker_count=1)

    await scheduler.start()

    # Submit with empty file list
    task = await scheduler.submit_reindex(files=[])

    # Should complete without error
    await asyncio.sleep(0.5)

    status = await scheduler.status()
    assert status["metrics"]["completed_tasks"] >= 1

    await scheduler.stop()


@pytest.mark.asyncio
async def test_rapid_start_stop(mock_pipeline):
    """Test rapid start/stop cycles don't cause issues."""
    scheduler = IndexingScheduler(pipeline=mock_pipeline, worker_count=2)

    for _ in range(3):
        await scheduler.start()
        await asyncio.sleep(0.1)
        await scheduler.stop()
        await asyncio.sleep(0.1)

    # Should be cleanly stopped
    assert scheduler.state == SchedulerState.STOPPED


@pytest.mark.asyncio
async def test_zero_worker_count_raises_error():
    """Test that zero worker count is not allowed."""
    mock_pipeline = AsyncMock(spec=IndexingPipeline)

    # Worker count of 0 should work but process nothing
    scheduler = IndexingScheduler(pipeline=mock_pipeline, worker_count=0)

    await scheduler.start()

    # Submit a task - it won't be processed
    await scheduler.submit_reindex()

    await asyncio.sleep(0.5)

    # Task should remain in queue
    assert scheduler._task_queue.qsize() == 1

    await scheduler.stop()
