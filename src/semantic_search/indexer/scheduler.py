"""
Background Indexing Scheduler

Asyncio-based task scheduler for concurrent indexing operations with worker pools,
priority queues, retry logic, and graceful shutdown handling.
"""

import asyncio
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Optional, Dict, Any, List, Set
import logging

from .pipeline import IndexingPipeline, IndexingStats


logger = logging.getLogger(__name__)


class SchedulerState(Enum):
    """Scheduler lifecycle states."""
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"


class TaskPriority(Enum):
    """Task priority levels."""
    HIGH = 0  # Manual triggers, urgent reindexing
    NORMAL = 1  # File watcher events
    LOW = 2  # Background maintenance


@dataclass
class IndexingTask:
    """
    Represents an indexing task in the queue.

    Attributes:
        task_id: Unique task identifier
        files: List of file paths to index (None for full reindex)
        priority: Task priority level
        force_reindex: Whether to force full reindex
        created_at: Task creation timestamp
        retries: Number of retry attempts
        max_retries: Maximum retry attempts allowed
        backoff_seconds: Current backoff delay
    """
    task_id: str
    files: Optional[List[Path]] = None
    priority: TaskPriority = TaskPriority.NORMAL
    force_reindex: bool = False
    created_at: float = field(default_factory=time.time)
    retries: int = 0
    max_retries: int = 3
    backoff_seconds: float = 1.0

    def should_retry(self) -> bool:
        """Check if task should be retried."""
        return self.retries < self.max_retries

    def increment_retry(self) -> None:
        """Increment retry count and update backoff."""
        self.retries += 1
        # Exponential backoff: 2^retries seconds, max 60
        self.backoff_seconds = min(2 ** self.retries, 60)

    def __lt__(self, other: 'IndexingTask') -> bool:
        """Compare tasks for priority queue (lower priority value = higher priority)."""
        if self.priority.value != other.priority.value:
            return self.priority.value < other.priority.value
        # If same priority, older tasks first
        return self.created_at < other.created_at


@dataclass
class SchedulerMetrics:
    """
    Metrics tracking for scheduler operations.

    Attributes:
        total_tasks: Total number of tasks created
        completed_tasks: Total number of successfully completed tasks
        failed_tasks: Total number of failed tasks
        active_tasks: Number of currently active tasks
        queued_tasks: Number of tasks in queue
        total_files_processed: Total files processed across all tasks
        total_chunks_created: Total chunks created across all tasks
        total_errors: Total errors encountered
        uptime_seconds: Scheduler uptime in seconds
        last_activity: Timestamp of last activity
    """
    total_tasks: int = 0
    completed_tasks: int = 0
    failed_tasks: int = 0
    active_tasks: int = 0
    queued_tasks: int = 0
    total_files_processed: int = 0
    total_chunks_created: int = 0
    total_errors: int = 0
    uptime_seconds: float = 0.0
    last_activity: Optional[float] = None


class IndexingScheduler:
    """
    Background scheduler for concurrent indexing operations.

    Features:
    - Worker pool for concurrent task processing
    - Priority queue for task distribution
    - Retry logic with exponential backoff
    - Graceful shutdown handling
    - Progress tracking and metrics
    - Event emission for monitoring

    The scheduler manages a pool of worker coroutines that pull tasks from
    a priority queue and execute them through the IndexingPipeline.

    Example:
        ```python
        scheduler = IndexingScheduler(
            pipeline=pipeline,
            worker_count=4,
            on_event=lambda event: print(f"Event: {event['type']}")
        )
        await scheduler.start()

        # Add a task
        task = await scheduler.submit_reindex(files=[Path("src/main.py")])

        # Check status
        status = await scheduler.status()

        # Shutdown
        await scheduler.stop()
        ```
    """

    def __init__(
        self,
        pipeline: IndexingPipeline,
        worker_count: int = 4,
        on_event: Optional[Callable[[Dict[str, Any]], None]] = None,
        retry_enabled: bool = True,
        max_queue_size: int = 1000
    ):
        """
        Initialize the scheduler.

        Args:
            pipeline: IndexingPipeline instance for task execution
            worker_count: Number of concurrent worker processes
            on_event: Callback for scheduler events (start, progress, complete, error)
            retry_enabled: Whether to enable retry logic for failed tasks
            max_queue_size: Maximum number of tasks in queue before blocking
        """
        self.pipeline = pipeline
        self.worker_count = worker_count
        self.on_event = on_event
        self.retry_enabled = retry_enabled
        self.max_queue_size = max_queue_size

        # State management
        self._state = SchedulerState.STOPPED
        self._state_lock = asyncio.Lock()

        # Task queue and workers
        self._task_queue: asyncio.PriorityQueue = asyncio.PriorityQueue(maxsize=max_queue_size)
        self._workers: List[asyncio.Task] = []
        self._active_tasks: Set[str] = set()

        # Metrics tracking
        self._metrics = SchedulerMetrics()
        self._start_time: Optional[float] = None
        self._task_counter = 0

        # Event callbacks
        self._event_callbacks: List[Callable[[Dict[str, Any]], None]] = []
        if on_event:
            self._event_callbacks.append(on_event)

    async def start(self) -> None:
        """
        Start the scheduler and begin processing tasks.

        Creates worker coroutines and begins processing tasks from the queue.
        Emits a 'start' event when ready.

        Raises:
            RuntimeError: If scheduler is already running
        """
        async with self._state_lock:
            if self._state != SchedulerState.STOPPED:
                raise RuntimeError(f"Cannot start scheduler in state: {self._state.value}")

            self._state = SchedulerState.STARTING
            logger.info(f"Starting scheduler with {self.worker_count} workers")

        try:
            # Create worker tasks
            self._workers = [
                asyncio.create_task(self._worker(worker_id))
                for worker_id in range(self.worker_count)
            ]

            self._start_time = time.time()
            self._state = SchedulerState.RUNNING

            self._emit_event({
                "type": "start",
                "timestamp": time.time(),
                "worker_count": self.worker_count,
                "state": self._state.value
            })

            logger.info("Scheduler started successfully")

        except Exception as e:
            async with self._state_lock:
                self._state = SchedulerState.ERROR
            logger.error(f"Failed to start scheduler: {e}")
            raise

    async def stop(self, timeout: float = 30.0) -> None:
        """
        Stop the scheduler gracefully.

        Waits for active tasks to complete, then cancels remaining workers.
        Emits a 'stop' event when shutdown complete.

        Args:
            timeout: Maximum seconds to wait for graceful shutdown

        Raises:
            RuntimeError: If scheduler is not running
        """
        async with self._state_lock:
            if self._state not in (SchedulerState.RUNNING, SchedulerState.ERROR):
                raise RuntimeError(f"Cannot stop scheduler in state: {self._state.value}")

            self._state = SchedulerState.STOPPING
            logger.info("Stopping scheduler gracefully")

        try:
            # Wait for active tasks to complete (with timeout)
            start_wait = time.time()
            while self._active_tasks and (time.time() - start_wait) < timeout:
                logger.info(f"Waiting for {len(self._active_tasks)} active tasks...")
                await asyncio.sleep(0.5)

            # Cancel all workers
            for worker in self._workers:
                if not worker.done():
                    worker.cancel()

            # Wait for workers to finish cancellation
            if self._workers:
                await asyncio.wait(self._workers, timeout=5.0, return_when=asyncio.ALL_COMPLETED)

            # Clear remaining queue
            while not self._task_queue.empty():
                try:
                    self._task_queue.get_nowait()
                except asyncio.QueueEmpty:
                    break

            self._state = SchedulerState.STOPPED
            self._update_uptime()

            self._emit_event({
                "type": "stop",
                "timestamp": time.time(),
                "final_metrics": self._metrics_to_dict()
            })

            logger.info("Scheduler stopped successfully")

        except Exception as e:
            logger.error(f"Error during scheduler shutdown: {e}")
            async with self._state_lock:
                self._state = SchedulerState.ERROR
            raise

    async def submit_reindex(
        self,
        files: Optional[List[Path]] = None,
        priority: TaskPriority = TaskPriority.NORMAL,
        force_reindex: bool = False
    ) -> IndexingTask:
        """
        Submit a reindexing task to the queue.

        Args:
            files: List of specific files to index (None for full reindex)
            priority: Task priority level
            force_reindex: Whether to force reindex of unchanged files

        Returns:
            The created IndexingTask object

        Raises:
            RuntimeError: If scheduler is not running
            asyncio.QueueFull: If queue is at maximum capacity
        """
        if self._state != SchedulerState.RUNNING:
            raise RuntimeError(f"Scheduler not running (state: {self._state.value})")

        # Create task
        self._task_counter += 1
        task = IndexingTask(
            task_id=f"task-{self._task_counter}",
            files=files,
            priority=priority,
            force_reindex=force_reindex
        )

        # Add to queue
        await self._task_queue.put(task)

        # Update metrics
        self._metrics.total_tasks += 1
        self._metrics.queued_tasks = self._task_queue.qsize()
        self._metrics.last_activity = time.time()

        self._emit_event({
            "type": "task_queued",
            "timestamp": time.time(),
            "task_id": task.task_id,
            "priority": priority.value,
            "queue_size": self._metrics.queued_tasks
        })

        logger.info(f"Task {task.task_id} queued with priority {priority.value}")

        return task

    async def status(self) -> Dict[str, Any]:
        """
        Get current scheduler status and metrics.

        Returns:
            Dictionary with status information including:
            - state: Current scheduler state
            - metrics: Current metrics
            - workers: Number of workers
            - queue_size: Current queue size
            - active_tasks: Number of active tasks
        """
        self._update_uptime()

        return {
            "state": self._state.value,
            "metrics": self._metrics_to_dict(),
            "workers": self.worker_count,
            "queue_size": self._task_queue.qsize(),
            "active_tasks": len(self._active_tasks),
            "uptime_seconds": self._metrics.uptime_seconds
        }

    def add_event_callback(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        """
        Add an event callback for monitoring.

        Args:
            callback: Function to call with event data
        """
        self._event_callbacks.append(callback)

    async def _worker(self, worker_id: int) -> None:
        """
        Worker coroutine that processes tasks from the queue.

        Args:
            worker_id: Unique worker identifier
        """
        logger.info(f"Worker {worker_id} started")

        try:
            while True:
                # Check if we should stop
                if self._state != SchedulerState.RUNNING:
                    break

                try:
                    # Get next task (with timeout to allow checking state)
                    task = await asyncio.wait_for(
                        self._task_queue.get(),
                        timeout=1.0
                    )
                except asyncio.TimeoutError:
                    continue

                # Process the task
                await self._process_task(task, worker_id)

        except asyncio.CancelledError:
            logger.info(f"Worker {worker_id} cancelled")
        except Exception as e:
            logger.error(f"Worker {worker_id} error: {e}")
            self._emit_event({
                "type": "worker_error",
                "timestamp": time.time(),
                "worker_id": worker_id,
                "error": str(e)
            })

    async def _process_task(self, task: IndexingTask, worker_id: int) -> None:
        """
        Process a single indexing task.

        Args:
            task: The task to process
            worker_id: Worker processing the task
        """
        self._active_tasks.add(task.task_id)
        self._metrics.active_tasks = len(self._active_tasks)
        self._metrics.queued_tasks = self._task_queue.qsize()

        self._emit_event({
            "type": "task_start",
            "timestamp": time.time(),
            "task_id": task.task_id,
            "worker_id": worker_id,
            "file_count": len(task.files) if task.files else 0
        })

        logger.info(f"Worker {worker_id} processing task {task.task_id}")

        try:
            # Execute the indexing task
            if task.files:
                # Index specific files
                stats = await self._index_files(task.files, task.force_reindex)
            else:
                # Full repository reindex
                stats = await self.pipeline.index_repository(force_reindex=task.force_reindex)

            # Update metrics
            self._metrics.completed_tasks += 1
            self._metrics.total_files_processed += stats.files_processed
            self._metrics.total_chunks_created += stats.chunks_created
            self._metrics.total_errors += len(stats.errors)
            self._metrics.last_activity = time.time()

            self._emit_event({
                "type": "task_complete",
                "timestamp": time.time(),
                "task_id": task.task_id,
                "worker_id": worker_id,
                "stats": {
                    "files_processed": stats.files_processed,
                    "chunks_created": stats.chunks_created,
                    "errors": stats.errors,
                    "duration": stats.duration_seconds
                }
            })

            logger.info(
                f"Worker {worker_id} completed task {task.task_id}: "
                f"{stats.files_processed} files, {stats.chunks_created} chunks"
            )

        except Exception as e:
            logger.error(f"Worker {worker_id} error processing task {task.task_id}: {e}")

            # Handle retry logic
            if self.retry_enabled and task.should_retry():
                task.increment_retry()

                self._emit_event({
                    "type": "task_retry",
                    "timestamp": time.time(),
                    "task_id": task.task_id,
                    "retry_attempt": task.retries,
                    "backoff_seconds": task.backoff_seconds,
                    "error": str(e)
                })

                logger.info(
                    f"Retrying task {task.task_id} in {task.backoff_seconds}s "
                    f"(attempt {task.retries}/{task.max_retries})"
                )

                # Wait before retrying
                await asyncio.sleep(task.backoff_seconds)

                # Requeue the task
                await self._task_queue.put(task)
            else:
                # Task failed permanently
                self._metrics.failed_tasks += 1
                self._metrics.total_errors += 1

                self._emit_event({
                    "type": "task_failed",
                    "timestamp": time.time(),
                    "task_id": task.task_id,
                    "worker_id": worker_id,
                    "error": str(e),
                    "retries": task.retries
                })

                logger.error(f"Task {task.task_id} failed permanently after {task.retries} retries")

        finally:
            self._active_tasks.discard(task.task_id)
            self._metrics.active_tasks = len(self._active_tasks)
            self._metrics.queued_tasks = self._task_queue.qsize()

    async def _index_files(self, files: List[Path], force_reindex: bool) -> IndexingStats:
        """
        Index a specific list of files.

        Args:
            files: List of file paths to index
            force_reindex: Whether to force reindex

        Returns:
            IndexingStats with processing results
        """
        stats = IndexingStats()
        start_time = time.time()

        for file_path in files:
            try:
                await self.pipeline._process_file(file_path, stats)
                stats.files_processed += 1

                # Emit progress event
                if stats.files_processed % 10 == 0:
                    self._emit_event({
                        "type": "progress",
                        "timestamp": time.time(),
                        "files_processed": stats.files_processed,
                        "total_files": len(files),
                        "chunks_created": stats.chunks_created
                    })

            except Exception as e:
                error_msg = f"{file_path}: {str(e)}"
                stats.errors.append(error_msg)
                logger.error(f"Error indexing {file_path}: {e}")

        stats.duration_seconds = time.time() - start_time
        return stats

    def _emit_event(self, event: Dict[str, Any]) -> None:
        """
        Emit an event to all registered callbacks.

        Args:
            event: Event data dictionary
        """
        for callback in self._event_callbacks:
            try:
                callback(event)
            except Exception as e:
                logger.error(f"Error in event callback: {e}")

    def _update_uptime(self) -> None:
        """Update uptime metrics."""
        if self._start_time:
            self._metrics.uptime_seconds = time.time() - self._start_time

    def _metrics_to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary for serialization."""
        return {
            "total_tasks": self._metrics.total_tasks,
            "completed_tasks": self._metrics.completed_tasks,
            "failed_tasks": self._metrics.failed_tasks,
            "active_tasks": self._metrics.active_tasks,
            "queued_tasks": self._metrics.queued_tasks,
            "total_files_processed": self._metrics.total_files_processed,
            "total_chunks_created": self._metrics.total_chunks_created,
            "total_errors": self._metrics.total_errors,
            "uptime_seconds": self._metrics.uptime_seconds,
            "last_activity": self._metrics.last_activity
        }

    @property
    def is_running(self) -> bool:
        """Check if scheduler is currently running."""
        return self._state == SchedulerState.RUNNING

    @property
    def state(self) -> SchedulerState:
        """Get current scheduler state."""
        return self._state
