# IndexingScheduler Quick Start Guide

## Installation

The scheduler is part of the semantic search package. No additional installation needed.

## Basic Setup

```python
from semantic_search.indexer.scheduler import IndexingScheduler, TaskPriority
from semantic_search.indexer.pipeline import IndexingPipeline
from semantic_search.config import get_settings

# Get configuration
settings = get_settings()

# Create pipeline (setup chunker, embeddings, storage first)
pipeline = IndexingPipeline(
    settings=settings,
    chunker=chunker,
    embeddings=embeddings,
    storage=storage
)

# Create scheduler
scheduler = IndexingScheduler(
    pipeline=pipeline,
    worker_count=4  # Adjust based on your CPU cores
)
```

## Quick Start Examples

### Example 1: Basic Usage

```python
import asyncio

async def main():
    # Start scheduler
    await scheduler.start()

    # Submit a full repository reindex
    task = await scheduler.submit_reindex()

    # Wait a bit, then check status
    await asyncio.sleep(2)
    status = await scheduler.status()
    print(f"Completed: {status['metrics']['completed_tasks']}")

    # Stop scheduler
    await scheduler.stop()

asyncio.run(main())
```

### Example 2: Index Specific Files

```python
from pathlib import Path

async def index_changed_files():
    await scheduler.start()

    # Index specific files that changed
    changed_files = [
        Path("src/main.py"),
        Path("src/utils.py"),
        Path("tests/test_main.py")
    ]

    for file_path in changed_files:
        await scheduler.submit_reindex(files=[file_path])

    # Wait for completion
    await asyncio.sleep(5)
    await scheduler.stop()
```

### Example 3: With Event Monitoring

```python
def handle_events(event):
    if event["type"] == "task_complete":
        print(f"✓ Task completed: {event['stats']['files_processed']} files")
    elif event["type"] == "task_failed":
        print(f"✗ Task failed: {event['error']}")

scheduler = IndexingScheduler(
    pipeline=pipeline,
    worker_count=4,
    on_event=handle_events
)
```

### Example 4: Integration with FileWatcher

```python
from semantic_search.indexer.watcher import FileWatcher, ChangeType

def on_file_change(event):
    if event.change_type in (ChangeType.CREATED, ChangeType.MODIFIED):
        # Submit high-priority task for changed files
        await scheduler.submit_reindex(
            files=[event.path],
            priority=TaskPriority.HIGH
        )

# Start both
await scheduler.start()
watcher = FileWatcher(Path("./src"), on_file_change)
watcher.start()

# Let them run...
```

## Common Patterns

### Pattern 1: Manual Reindex Trigger

```python
async def manual_reindex():
    """Trigger a manual full reindex with high priority."""
    task = await scheduler.submit_reindex(
        priority=TaskPriority.HIGH,
        force_reindex=True
    )
    print(f"Submitted task: {task.task_id}")
```

### Pattern 2: Batch File Processing

```python
async def process_batch(file_paths):
    """Process a batch of files concurrently."""
    for file_path in file_paths:
        await scheduler.submit_reindex(
            files=[file_path],
            priority=TaskPriority.NORMAL
        )

    # Wait for all to complete
    while True:
        status = await scheduler.status()
        if status["metrics"]["active_tasks"] == 0:
            break
        await asyncio.sleep(0.5)
```

### Pattern 3: Status Polling

```python
async def monitor_progress():
    """Monitor indexing progress."""
    while True:
        status = await scheduler.status()
        metrics = status["metrics"]

        print(f"""
        State: {status['state']}
        Completed: {metrics['completed_tasks']}
        Failed: {metrics['failed_tasks']}
        Active: {metrics['active_tasks']}
        Queued: {metrics['queued_tasks']}
        Files: {metrics['total_files_processed']}
        Chunks: {metrics['total_chunks_created']}
        """)

        if metrics['active_tasks'] == 0 and metrics['queued_tasks'] == 0:
            break

        await asyncio.sleep(1)
```

### Pattern 4: Graceful Shutdown

```python
async def shutdown_gracefully():
    """Shutdown with timeout."""
    try:
        # Wait up to 60 seconds for active tasks
        await asyncio.wait_for(scheduler.stop(timeout=60.0), timeout=65.0)
    except asyncio.TimeoutError:
        print("Shutdown timeout, forcing stop")
        await scheduler.stop(timeout=1.0)
```

## Configuration Options

### Worker Count

```python
# CPU-bound workloads (parsing, chunking)
scheduler = IndexingScheduler(pipeline, worker_count=cpu_count())

# I/O-bound workloads (reading files, network)
scheduler = IndexingScheduler(pipeline, worker_count=cpu_count() * 2)

# Conservative (testing, development)
scheduler = IndexingScheduler(pipeline, worker_count=2)
```

### Retry Logic

```python
# Enable retries (production)
scheduler = IndexingScheduler(
    pipeline,
    retry_enabled=True  # Default: 3 retries with exponential backoff
)

# Disable retries (testing)
scheduler = IndexingScheduler(
    pipeline,
    retry_enabled=False
)
```

### Queue Size

```python
# Large repository, many concurrent changes
scheduler = IndexingScheduler(
    pipeline,
    max_queue_size=5000
)

# Limited memory, few tasks
scheduler = IndexingScheduler(
    pipeline,
    max_queue_size=100
)
```

## Task Priorities

```python
# HIGH: Manual triggers, urgent reindexing
await scheduler.submit_reindex(
    priority=TaskPriority.HIGH,
    force_reindex=True
)

# NORMAL: File watcher events (default)
await scheduler.submit_reindex(
    priority=TaskPriority.NORMAL
)

# LOW: Background maintenance, cleanup
await scheduler.submit_reindex(
    priority=TaskPriority.LOW
)
```

## Event Handling

```python
def my_event_handler(event):
    event_type = event["type"]

    if event_type == "start":
        # Scheduler started
        pass

    elif event_type == "task_queued":
        # Task added to queue
        task_id = event["task_id"]
        priority = event["priority"]
        queue_size = event["queue_size"]

    elif event_type == "task_start":
        # Worker started processing
        task_id = event["task_id"]
        worker_id = event["worker_id"]

    elif event_type == "task_complete":
        # Task completed successfully
        stats = event["stats"]
        files_processed = stats["files_processed"]
        chunks_created = stats["chunks_created"]
        duration = stats["duration"]

    elif event_type == "task_failed":
        # Task failed permanently
        error = event["error"]
        retries = event["retries"]

    elif event_type == "task_retry":
        # Task being retried
        retry_attempt = event["retry_attempt"]
        backoff = event["backoff_seconds"]

    elif event_type == "progress":
        # Progress update (every 10 files)
        files = event["files_processed"]
        total = event["total_files"]

    elif event_type == "stop":
        # Scheduler stopped
        final_metrics = event["final_metrics"]

scheduler = IndexingScheduler(
    pipeline,
    on_event=my_event_handler
)
```

## Troubleshooting

### Issue: Tasks not processing

```python
# Check if scheduler is running
if not scheduler.is_running:
    await scheduler.start()

# Check worker status
status = await scheduler.status()
print(f"Workers: {status['workers']}")
print(f"Active tasks: {status['active_tasks']}")
```

### Issue: Too many retries

```python
# Reduce max retries
task = await scheduler.submit_reindex()
task.max_retries = 1

# Or disable retries entirely
scheduler = IndexingScheduler(pipeline, retry_enabled=False)
```

### Issue: Queue full

```python
# Increase queue size
scheduler = IndexingScheduler(pipeline, max_queue_size=5000)

# Or wait for queue to have space
while True:
    status = await scheduler.status()
    if status['queue_size'] < 100:
        break
    await asyncio.sleep(0.1)
```

## Best Practices

1. **Always await scheduler stop** in cleanup/final handlers
2. **Use event callbacks** for production monitoring
3. **Set appropriate worker count** based on workload type
4. **Handle errors in event callbacks** to avoid crashes
5. **Monitor queue size** to prevent memory issues
6. **Use appropriate priorities** for different task types
7. **Test retry logic** with simulated failures
8. **Set reasonable timeouts** for graceful shutdown

## Next Steps

- Read [SCHEDULER_IMPLEMENTATION.md](./SCHEDULER_IMPLEMENTATION.md) for detailed architecture
- Check [tests/integration/test_scheduler.py](../../tests/integration/test_scheduler.py) for examples
- Review [ARCHITECTURE.md](../../ARCHITECTURE.md) for system design
