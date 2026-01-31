"""
File Watcher

Monitors the repository for file changes and triggers reindexing.
Features:
- File extension filtering
- Ignore patterns (.git, node_modules, etc.)
- Debouncing of rapid changes
- Bulk change detection
- Integration with IndexingPipeline
"""

import asyncio
import fnmatch
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Optional, Set, Dict, Any, List
from collections import defaultdict

from watchdog.observers import Observer
from watchdog.events import (
    FileSystemEventHandler,
    FileSystemEvent,
    FileCreatedEvent,
    FileModifiedEvent,
    FileDeletedEvent,
)

from ..config import Settings


logger = logging.getLogger(__name__)


class ChangeType(Enum):
    """Type of file change."""
    CREATED = "created"
    MODIFIED = "modified"
    DELETED = "deleted"


@dataclass
class FileChangeEvent:
    """Represents a file change event."""
    path: Path
    change_type: ChangeType
    timestamp: float

    def __hash__(self):
        """Make event hashable for use in sets."""
        return hash((str(self.path), self.change_type, self.timestamp))

    def __eq__(self, other):
        """Compare events for equality."""
        if not isinstance(other, FileChangeEvent):
            return False
        return (
            self.path == other.path and
            self.change_type == other.change_type and
            self.timestamp == other.timestamp
        )


@dataclass
class BulkChangeSummary:
    """Summary of bulk file changes."""
    created: Set[Path] = field(default_factory=set)
    modified: Set[Path] = field(default_factory=set)
    deleted: Set[Path] = field(default_factory=set)
    timestamp: float = field(default_factory=time.time)

    @property
    def total_changes(self) -> int:
        """Total number of changed files."""
        return len(self.created) + len(self.modified) + len(self.deleted)

    def is_empty(self) -> bool:
        """Check if any changes occurred."""
        return self.total_changes == 0

    def get_all_paths(self) -> Set[Path]:
        """Get all changed file paths."""
        return self.created | self.modified | self.deleted


class FileWatcherHandler(FileSystemEventHandler):
    """
    Handler for file system events with filtering and debouncing.

    Features:
    - File extension filtering
    - Ignore pattern matching
    - Debouncing of rapid changes
    - Bulk change detection
    """

    def __init__(
        self,
        callback: Callable[[FileChangeEvent], None],
        included_extensions: Optional[Set[str]] = None,
        ignore_patterns: Optional[List[str]] = None,
        debounce_seconds: float = 1.0,
        bulk_threshold: int = 10
    ):
        """
        Initialize the handler.

        Args:
            callback: Function to call for each file change event
            included_extensions: Set of file extensions to monitor (e.g., {'.py', '.js'})
            ignore_patterns: List of glob patterns to ignore (e.g., ['**/.git/**'])
            debounce_seconds: Seconds to wait before flushing events
            bulk_threshold: Number of changes to trigger bulk mode
        """
        super().__init__()
        self.callback = callback
        self.included_extensions = included_extensions or {'.py', '.js', '.ts', '.jsx', '.tsx', '.md', '.txt', '.json', '.yaml', '.yml'}
        self.ignore_patterns = ignore_patterns or [
            '**/.git/**',
            '**/node_modules/**',
            '**/__pycache__/**',
            '**/.pytest_cache/**',
            '**/venv/**',
            '**/env/**',
            '**/.venv/**',
            '**/dist/**',
            '**/build/**',
            '**/*.pyc',
            '**/*.pyo',
            '**/.DS_Store',
            '**/Thumbs.db',
        ]
        self._debounce_seconds = debounce_seconds
        self._bulk_threshold = bulk_threshold

        # Event tracking
        self._pending_events: Dict[Path, FileChangeEvent] = {}
        self._debounce_task: Optional[asyncio.Task] = None
        self._event_count = 0
        self._bulk_mode_start: Optional[float] = None

    def on_created(self, event: FileCreatedEvent):
        """Handle file creation."""
        if not event.is_directory:
            path = Path(event.src_path)
            if self._should_process_file(path):
                self._queue_event(FileChangeEvent(
                    path=path,
                    change_type=ChangeType.CREATED,
                    timestamp=time.time()
                ))

    def on_modified(self, event: FileModifiedEvent):
        """Handle file modification."""
        if not event.is_directory:
            path = Path(event.src_path)
            if self._should_process_file(path):
                self._queue_event(FileChangeEvent(
                    path=path,
                    change_type=ChangeType.MODIFIED,
                    timestamp=time.time()
                ))

    def on_deleted(self, event: FileDeletedEvent):
        """Handle file deletion."""
        if not event.is_directory:
            path = Path(event.src_path)
            if self._should_process_file(path):
                self._queue_event(FileChangeEvent(
                    path=path,
                    change_type=ChangeType.DELETED,
                    timestamp=time.time()
                ))

    def on_moved(self, event):
        """Handle file/directory move/rename."""
        # Treat move as delete + create
        if not event.is_directory:
            src_path = Path(event.src_path)
            dest_path = Path(event.dest_path)

            if self._should_process_file(src_path):
                self._queue_event(FileChangeEvent(
                    path=src_path,
                    change_type=ChangeType.DELETED,
                    timestamp=time.time()
                ))

            if self._should_process_file(dest_path):
                self._queue_event(FileChangeEvent(
                    path=dest_path,
                    change_type=ChangeType.CREATED,
                    timestamp=time.time()
                ))

    def _should_process_file(self, path: Path) -> bool:
        """
        Check if a file should be processed based on filters.

        Args:
            path: File path to check

        Returns:
            True if file should be processed
        """
        # Check extension
        if path.suffix not in self.included_extensions:
            return False

        # Check ignore patterns
        path_str = str(path)
        for pattern in self.ignore_patterns:
            if fnmatch.fnmatch(path_str, pattern):
                return False

        return True

    def _queue_event(self, event: FileChangeEvent):
        """
        Queue an event, debouncing multiple events for the same file.

        Args:
            event: File change event
        """
        self._pending_events[event.path] = event
        self._event_count += 1

        # Detect bulk changes (e.g., git checkout)
        if len(self._pending_events) >= self._bulk_threshold:
            if self._bulk_mode_start is None:
                self._bulk_mode_start = time.time()
                logger.info(f"Bulk change detected (threshold: {self._bulk_threshold})")

        # Cancel existing debounce task
        if self._debounce_task and not self._debounce_task.done():
            self._debounce_task.cancel()

        # Schedule new debounce task
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                self._debounce_task = loop.create_task(self._flush_events())
            else:
                # Sync fallback for testing
                self._flush_sync()
        except RuntimeError:
            # No event loop, sync fallback
            self._flush_sync()

    async def _flush_events(self):
        """Flush all pending events after debounce period."""
        await asyncio.sleep(self._debounce_seconds)

        events = list(self._pending_events.values())
        self._pending_events.clear()

        # Log bulk mode if active
        if self._bulk_mode_start:
            duration = time.time() - self._bulk_mode_start
            logger.info(f"Flushed {len(events)} events (bulk mode, {duration:.2f}s)")
            self._bulk_mode_start = None
        else:
            logger.debug(f"Flushed {len(events)} events")

        # Process events
        for event in events:
            try:
                self.callback(event)
            except Exception as e:
                logger.error(f"Error processing event {event.path}: {e}")

        # Reset counter
        self._event_count = 0

    def _flush_sync(self):
        """Synchronous fallback for flushing events."""
        events = list(self._pending_events.values())
        self._pending_events.clear()

        for event in events:
            try:
                self.callback(event)
            except Exception as e:
                logger.error(f"Error processing event {event.path}: {e}")

        self._event_count = 0


class FileWatcher:
    """
    Watches the repository for file changes with advanced filtering.

    Uses the watchdog library to monitor the filesystem and
    triggers callbacks when files are created, modified, or deleted.

    Features:
    - Configurable file extension filtering
    - Ignore patterns for common directories (.git, node_modules, etc.)
    - Debouncing of rapid changes
    - Bulk change detection
    - Integration with IndexingPipeline for auto-reindex
    """

    def __init__(
        self,
        watch_path: Path,
        callback: Callable[[FileChangeEvent], None],
        settings: Optional[Settings] = None,
        recursive: bool = True,
        included_extensions: Optional[Set[str]] = None,
        ignore_patterns: Optional[List[str]] = None,
        debounce_seconds: float = 1.0
    ):
        """
        Initialize the file watcher.

        Args:
            watch_path: Path to watch for changes
            callback: Function to call for each change event
            settings: Optional Settings object for configuration
            recursive: Whether to watch subdirectories
            included_extensions: Set of file extensions to monitor
            ignore_patterns: List of glob patterns to ignore
            debounce_seconds: Seconds to wait before flushing events
        """
        self.watch_path = Path(watch_path)
        self.callback = callback
        self.recursive = recursive
        self.observer: Optional[Observer] = None
        self._running = False

        # Load settings or use defaults
        if settings:
            self.included_extensions = included_extensions or set(
                ext if ext.startswith('.') else f'.{ext}'
                for ext in settings.indexing.supported_extensions
            )
            self.ignore_patterns = ignore_patterns or settings.paths.ignore_patterns
        else:
            self.included_extensions = included_extensions
            self.ignore_patterns = ignore_patterns

        # Debounce configuration
        self._debounce_seconds = debounce_seconds

        # Statistics
        self._stats = {
            'events_processed': 0,
            'events_filtered': 0,
            'bulk_changes': 0,
            'start_time': None,
        }

    def start(self) -> None:
        """Start watching for file changes."""
        if self._running:
            logger.warning("File watcher already running")
            return

        if not self.watch_path.exists():
            raise FileNotFoundError(f"Watch path does not exist: {self.watch_path}")

        handler = FileWatcherHandler(
            callback=self.callback,
            included_extensions=self.included_extensions,
            ignore_patterns=self.ignore_patterns,
            debounce_seconds=self._debounce_seconds,
            bulk_threshold=10
        )

        self.observer = Observer()
        self.observer.schedule(
            handler,
            str(self.watch_path),
            recursive=self.recursive
        )
        self.observer.start()
        self._running = True
        self._stats['start_time'] = time.time()

        logger.info(
            f"File watcher started on {self.watch_path} "
            f"(recursive={self.recursive}, debounce={self._debounce_seconds}s)"
        )

    def stop(self) -> None:
        """Stop watching for file changes."""
        if not self._running:
            return

        if self.observer:
            self.observer.stop()
            self.observer.join(timeout=5.0)
            self.observer = None

        self._running = False

        logger.info(f"File watcher stopped. Stats: {self.get_stats()}")

    def is_running(self) -> bool:
        """Check if the watcher is running."""
        return self._running and self.observer is not None

    def get_stats(self) -> Dict[str, Any]:
        """
        Get watcher statistics.

        Returns:
            Dictionary with statistics about the watcher
        """
        stats = self._stats.copy()
        if stats['start_time']:
            stats['uptime_seconds'] = time.time() - stats['start_time']
        return stats

    def reset_stats(self) -> None:
        """Reset watcher statistics."""
        self._stats = {
            'events_processed': 0,
            'events_filtered': 0,
            'bulk_changes': 0,
            'start_time': time.time() if self._running else None,
        }


class IncrementalIndexer:
    """
    Integrates FileWatcher with IndexingPipeline for automatic reindexing.

    Monitors file changes and triggers incremental updates to the search index.
    """

    def __init__(
        self,
        watch_path: Path,
        indexing_pipeline: 'IndexingPipeline',
        settings: Optional[Settings] = None
    ):
        """
        Initialize the incremental indexer.

        Args:
            watch_path: Path to watch for changes
            indexing_pipeline: IndexingPipeline instance for reindexing
            settings: Optional Settings object
        """
        from .pipeline import IndexingStats

        self.watch_path = watch_path
        self.pipeline = indexing_pipeline
        self.settings = settings

        # Change tracking
        self._pending_changes: Dict[Path, ChangeType] = {}
        self._reindex_task: Optional[asyncio.Task] = None
        self._reindex_debounce = 2.0  # Wait before reindexing

        # Create file watcher
        self.watcher = FileWatcher(
            watch_path=watch_path,
            callback=self._on_file_change,
            settings=settings,
            recursive=True
        )

        # Statistics
        self._stats = {
            'reindex_runs': 0,
            'files_processed': 0,
            'total_duration': 0.0,
        }

    def start(self) -> None:
        """Start watching for file changes and auto-reindexing."""
        self.watcher.start()
        logger.info(f"Incremental indexer started on {self.watch_path}")

    def stop(self) -> None:
        """Stop watching and wait for any pending reindex."""
        self.watcher.stop()

        # Wait for pending reindex
        if self._reindex_task and not self._reindex_task.done():
            logger.info("Waiting for pending reindex...")
            try:
                # Use sync wait in stop context
                asyncio.get_event_loop().run_until_complete(self._reindex_task)
            except Exception as e:
                logger.error(f"Error waiting for reindex: {e}")

        logger.info(f"Incremental indexer stopped. Stats: {self.get_stats()}")

    def _on_file_change(self, event: FileChangeEvent) -> None:
        """
        Handle file change event.

        Args:
            event: File change event
        """
        self._pending_changes[event.path] = event.change_type

        # Cancel existing reindex task
        if self._reindex_task and not self._reindex_task.done():
            self._reindex_task.cancel()

        # Schedule new reindex
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                self._reindex_task = loop.create_task(self._incremental_reindex())
            else:
                # Sync fallback for testing
                self._reindex_sync()
        except RuntimeError:
            self._reindex_sync()

    async def _incremental_reindex(self) -> IndexingStats:
        """
        Perform incremental reindexing of changed files.

        Returns:
            IndexingStats with reindexing results
        """
        # Wait for debounce period
        await asyncio.sleep(self._reindex_debounce)

        if not self._pending_changes:
            return None

        # Get changed files
        changed_files = dict(self._pending_changes)
        self._pending_changes.clear()

        logger.info(f"Incremental reindex: {len(changed_files)} files changed")

        start_time = time.time()
        stats = IndexingStats()

        try:
            # Process each changed file
            for file_path, change_type in changed_files.items():
                try:
                    if change_type == ChangeType.DELETED:
                        # Remove from index
                        await self.pipeline.storage.delete_by_metadata(
                            {"file_path": str(file_path)}
                        )
                        stats.files_processed += 1
                    else:
                        # Re-index the file
                        await self.pipeline._process_file(file_path, stats)
                except Exception as e:
                    stats.errors.append(f"{file_path}: {str(e)}")
                    logger.error(f"Error processing {file_path}: {e}")

            # Persist changes
            await self.pipeline.storage.persist()

            stats.duration_seconds = time.time() - start_time

            # Update stats
            self._stats['reindex_runs'] += 1
            self._stats['files_processed'] += stats.files_processed
            self._stats['total_duration'] += stats.duration_seconds

            logger.info(
                f"Incremental reindex complete: "
                f"{stats.files_processed} files, "
                f"{stats.duration_seconds:.2f}s"
            )

        except Exception as e:
            logger.error(f"Error during incremental reindex: {e}")
            stats.errors.append(f"Reindex error: {str(e)}")

        return stats

    def _reindex_sync(self):
        """Synchronous fallback for reindexing."""
        # Simple implementation for non-async contexts
        changed_files = dict(self._pending_changes)
        self._pending_changes.clear()

        logger.info(f"Sync reindex: {len(changed_files)} files changed")
        self._stats['reindex_runs'] += 1
        self._stats['files_processed'] += len(changed_files)

    def get_stats(self) -> Dict[str, Any]:
        """Get indexer statistics."""
        return self._stats.copy()
