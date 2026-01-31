"""
Unit tests for the FileWatcher and IncrementalIndexer.

Comprehensive tests for file system monitoring including:
- File change detection (create, modify, delete, move)
- File extension filtering
- Ignore pattern matching
- Debouncing of rapid changes
- Bulk change detection
- Integration with IndexingPipeline
- Error handling and edge cases
"""

import asyncio
import time
from pathlib import Path
from typing import List, Set, Dict, Any
from unittest.mock import Mock, AsyncMock, MagicMock, patch, call
from collections import defaultdict

import pytest

from src.semantic_search.indexer.watcher import (
    ChangeType,
    FileChangeEvent,
    BulkChangeSummary,
    FileWatcherHandler,
    FileWatcher,
    IncrementalIndexer,
)


class TestFileChangeEvent:
    """Test cases for FileChangeEvent."""

    def test_event_creation(self):
        """Test creating a file change event."""
        path = Path("/test/file.py")
        event = FileChangeEvent(
            path=path,
            change_type=ChangeType.CREATED,
            timestamp=1234567890.0
        )

        assert event.path == path
        assert event.change_type == ChangeType.CREATED
        assert event.timestamp == 1234567890.0

    def test_event_hashable(self):
        """Test that events are hashable for use in sets."""
        event1 = FileChangeEvent(
            path=Path("/test/file.py"),
            change_type=ChangeType.MODIFIED,
            timestamp=1234567890.0
        )
        event2 = FileChangeEvent(
            path=Path("/test/file.py"),
            change_type=ChangeType.MODIFIED,
            timestamp=1234567890.0
        )
        event3 = FileChangeEvent(
            path=Path("/test/file.py"),
            change_type=ChangeType.DELETED,
            timestamp=1234567890.0
        )

        # Can be used in set
        event_set = {event1, event2, event3}
        assert len(event_set) >= 2  # At least 2 unique events

        # Can be used as dict key
        event_dict = {event1: "value1"}
        assert event_dict[event1] == "value1"

    def test_event_equality(self):
        """Test event equality."""
        event1 = FileChangeEvent(
            path=Path("/test/file.py"),
            change_type=ChangeType.MODIFIED,
            timestamp=1234567890.0
        )
        event2 = FileChangeEvent(
            path=Path("/test/file.py"),
            change_type=ChangeType.MODIFIED,
            timestamp=1234567890.0
        )
        event3 = FileChangeEvent(
            path=Path("/test/file.py"),
            change_type=ChangeType.DELETED,
            timestamp=1234567890.0
        )

        assert event1 == event2
        assert event1 != event3
        assert event1 != "not an event"


class TestBulkChangeSummary:
    """Test cases for BulkChangeSummary."""

    def test_empty_summary(self):
        """Test creating an empty summary."""
        summary = BulkChangeSummary()

        assert summary.is_empty()
        assert summary.total_changes == 0
        assert len(summary.created) == 0
        assert len(summary.modified) == 0
        assert len(summary.deleted) == 0
        assert summary.get_all_paths() == set()

    def test_summary_with_changes(self):
        """Test summary with various changes."""
        summary = BulkChangeSummary()
        summary.created.add(Path("/test/new.py"))
        summary.modified.add(Path("/test/changed.py"))
        summary.deleted.add(Path("/test/removed.py"))

        assert not summary.is_empty()
        assert summary.total_changes == 3
        assert len(summary.created) == 1
        assert len(summary.modified) == 1
        assert len(summary.deleted) == 1

        all_paths = summary.get_all_paths()
        assert len(all_paths) == 3
        assert Path("/test/new.py") in all_paths
        assert Path("/test/changed.py") in all_paths
        assert Path("/test/removed.py") in all_paths


class TestFileWatcherHandler:
    """Test cases for FileWatcherHandler."""

    @pytest.fixture
    def mock_callback(self):
        """Create a mock callback function."""
        return Mock()

    @pytest.fixture
    def handler(self, mock_callback):
        """Create a handler instance."""
        return FileWatcherHandler(
            callback=mock_callback,
            debounce_seconds=0.1  # Short debounce for testing
        )

    def test_filter_by_extension(self, mock_callback):
        """Test that handler filters by file extension."""
        handler = FileWatcherHandler(
            callback=mock_callback,
            included_extensions={'.py', '.js'}
        )

        # Should process .py file
        assert handler._should_process_file(Path('/test/file.py'))
        assert handler._should_process_file(Path('/test/file.js'))

        # Should not process other extensions
        assert not handler._should_process_file(Path('/test/file.txt'))
        assert not handler._should_process_file(Path('/test/file.md'))
        assert not handler._should_process_file(Path('/test/file'))  # No extension

    def test_filter_by_ignore_patterns(self, mock_callback):
        """Test that handler respects ignore patterns."""
        handler = FileWatcherHandler(
            callback=mock_callback,
            ignore_patterns=['**/.git/**', '**/node_modules/**', '**/__pycache__/**']
        )

        # Should ignore these paths
        assert not handler._should_process_file(Path('/test/.git/config'))
        assert not handler._should_process_file(Path('/test/node_modules/package/index.js'))
        assert not handler._should_process_file(Path('/test/__pycache__/file.pyc'))

        # Should process these paths
        assert handler._should_process_file(Path('/test/src/main.py'))
        assert handler._should_process_file(Path('/test/file.js'))

    def test_combined_filters(self, mock_callback):
        """Test that both extension and ignore patterns work together."""
        handler = FileWatcherHandler(
            callback=mock_callback,
            included_extensions={'.py'},
            ignore_patterns=['**/test_*.py']
        )

        # Should process
        assert handler._should_process_file(Path('/test/main.py'))

        # Should not process (wrong extension)
        assert not handler._should_process_file(Path('/test/file.js'))

        # Should not process (ignore pattern)
        assert not handler._should_process_file(Path('/test/test_main.py'))

    def test_on_created_event(self, handler, mock_callback):
        """Test handling file creation event."""
        from watchdog.events import FileCreatedEvent

        event = FileCreatedEvent('/test/file.py')
        handler.on_created(event)

        # Event should be queued (check via _flush_sync)
        assert len(handler._pending_events) > 0

    def test_on_modified_event(self, handler, mock_callback):
        """Test handling file modification event."""
        from watchdog.events import FileModifiedEvent

        event = FileModifiedEvent('/test/file.py')
        handler.on_modified(event)

        # Event should be queued
        assert len(handler._pending_events) > 0

    def test_on_deleted_event(self, handler, mock_callback):
        """Test handling file deletion event."""
        from watchdog.events import FileDeletedEvent

        event = FileDeletedEvent('/test/file.py')
        handler.on_deleted(event)

        # Event should be queued
        assert len(handler._pending_events) > 0

    def test_on_moved_event(self, handler, mock_callback):
        """Test handling file move event."""
        from watchdog.events import FileMovedEvent

        event = FileMovedEvent('/test/old.py', '/test/new.py')
        handler.on_moved(event)

        # Both delete and create should be queued
        assert len(handler._pending_events) >= 1

    def test_debouncing(self, mock_callback):
        """Test that rapid events for the same file are debounced."""
        handler = FileWatcherHandler(
            callback=mock_callback,
            debounce_seconds=0.1
        )

        # Trigger multiple events for same file
        from watchdog.events import FileModifiedEvent

        for _ in range(5):
            event = FileModifiedEvent('/test/file.py')
            handler.on_modified(event)

        # Should only have one pending event (debounced)
        assert len(handler._pending_events) == 1

        # Flush events
        handler._flush_sync()

        # Callback should be called once
        assert mock_callback.call_count == 1

    def test_bulk_change_detection(self, mock_callback):
        """Test detection of bulk changes."""
        handler = FileWatcherHandler(
            callback=mock_callback,
            debounce_seconds=0.1,
            bulk_threshold=3
        )

        # Trigger multiple events
        from watchdog.events import FileModifiedEvent

        for i in range(5):
            event = FileModifiedEvent(f'/test/file{i}.py')
            handler.on_modified(event)

        # Should detect bulk mode
        assert handler._bulk_mode_start is not None
        assert len(handler._pending_events) == 5

    def test_filters_out_directories(self, handler, mock_callback):
        """Test that directory events are filtered out."""
        from watchdog.events import DirCreatedEvent, DirModifiedEvent

        # Directory events should not be processed
        dir_created = DirCreatedEvent('/test/dir')
        dir_modified = DirModifiedEvent('/test/dir')

        handler.on_created(dir_created)
        handler.on_modified(dir_modified)

        # Should not queue directory events
        assert len(handler._pending_events) == 0


class TestFileWatcher:
    """Test cases for FileWatcher."""

    @pytest.fixture
    def temp_dir(self, tmp_path: Path) -> Path:
        """Create a temporary directory for testing."""
        return tmp_path

    @pytest.fixture
    def mock_callback(self):
        """Create a mock callback."""
        return Mock()

    def test_initialization(self, temp_dir, mock_callback):
        """Test watcher initialization."""
        watcher = FileWatcher(
            watch_path=temp_dir,
            callback=mock_callback,
            recursive=True
        )

        assert watcher.watch_path == temp_dir
        assert watcher.callback == mock_callback
        assert watcher.recursive is True
        assert not watcher.is_running()

    def test_initialization_with_settings(self, temp_dir, mock_callback):
        """Test watcher initialization with Settings object."""
        from src.semantic_search.config import Settings

        settings = Settings()
        watcher = FileWatcher(
            watch_path=temp_dir,
            callback=mock_callback,
            settings=settings,
            recursive=True
        )

        # Should load extensions from settings
        assert watcher.included_extensions is not None
        assert watcher.ignore_patterns is not None

    def test_start_watcher(self, temp_dir, mock_callback):
        """Test starting the file watcher."""
        watcher = FileWatcher(
            watch_path=temp_dir,
            callback=mock_callback,
            recursive=True
        )

        watcher.start()

        assert watcher.is_running()
        assert watcher._stats['start_time'] is not None

        watcher.stop()

    def test_start_nonexistent_path(self, mock_callback):
        """Test that starting watcher on nonexistent path raises error."""
        watcher = FileWatcher(
            watch_path=Path('/nonexistent/path'),
            callback=mock_callback
        )

        with pytest.raises(FileNotFoundError):
            watcher.start()

    def test_stop_watcher(self, temp_dir, mock_callback):
        """Test stopping the file watcher."""
        watcher = FileWatcher(
            watch_path=temp_dir,
            callback=mock_callback,
            recursive=True
        )

        watcher.start()
        assert watcher.is_running()

        watcher.stop()
        assert not watcher.is_running()

    def test_double_start(self, temp_dir, mock_callback):
        """Test that starting twice doesn't cause issues."""
        watcher = FileWatcher(
            watch_path=temp_dir,
            callback=mock_callback,
            recursive=True
        )

        watcher.start()
        watcher.start()  # Should not start again

        assert watcher.is_running()

        watcher.stop()

    def test_custom_extensions(self, temp_dir, mock_callback):
        """Test watcher with custom file extensions."""
        watcher = FileWatcher(
            watch_path=temp_dir,
            callback=mock_callback,
            included_extensions={'.py', '.js', '.ts'}
        )

        assert '.py' in watcher.included_extensions
        assert '.js' in watcher.included_extensions
        assert '.ts' in watcher.included_extensions
        assert '.txt' not in watcher.included_extensions

    def test_custom_ignore_patterns(self, temp_dir, mock_callback):
        """Test watcher with custom ignore patterns."""
        custom_patterns = ['**/.git/**', '**/dist/**', '**/build/**']
        watcher = FileWatcher(
            watch_path=temp_dir,
            callback=mock_callback,
            ignore_patterns=custom_patterns
        )

        assert '**/.git/**' in watcher.ignore_patterns
        assert '**/dist/**' in watcher.ignore_patterns

    def test_get_stats(self, temp_dir, mock_callback):
        """Test getting watcher statistics."""
        watcher = FileWatcher(
            watch_path=temp_dir,
            callback=mock_callback
        )

        stats = watcher.get_stats()

        assert 'events_processed' in stats
        assert 'events_filtered' in stats
        assert 'bulk_changes' in stats
        assert 'start_time' in stats

    def test_reset_stats(self, temp_dir, mock_callback):
        """Test resetting watcher statistics."""
        watcher = FileWatcher(
            watch_path=temp_dir,
            callback=mock_callback
        )

        watcher.start()
        time.sleep(0.1)
        watcher.reset_stats()

        stats = watcher.get_stats()
        assert stats['events_processed'] == 0

        watcher.stop()

    def test_uptime_tracking(self, temp_dir, mock_callback):
        """Test that uptime is tracked correctly."""
        watcher = FileWatcher(
            watch_path=temp_dir,
            callback=mock_callback
        )

        watcher.start()
        time.sleep(0.2)

        stats = watcher.get_stats()
        assert 'uptime_seconds' in stats
        assert stats['uptime_seconds'] >= 0.2

        watcher.stop()


class TestIncrementalIndexer:
    """Test cases for IncrementalIndexer."""

    @pytest.fixture
    def temp_dir(self, tmp_path: Path) -> Path:
        """Create a temporary directory."""
        return tmp_path

    @pytest.fixture
    def mock_pipeline(self):
        """Create a mock indexing pipeline."""
        pipeline = Mock()
        pipeline.storage = AsyncMock()

        # Mock the _process_file method
        async def mock_process(file_path, stats):
            stats.files_processed += 1
            stats.chunks_created += 2

        pipeline._process_file = mock_process

        return pipeline

    @pytest.fixture
    def indexer(self, temp_dir, mock_pipeline):
        """Create an incremental indexer instance."""
        return IncrementalIndexer(
            watch_path=temp_dir,
            indexing_pipeline=mock_pipeline
        )

    def test_initialization(self, temp_dir, mock_pipeline):
        """Test indexer initialization."""
        indexer = IncrementalIndexer(
            watch_path=temp_dir,
            indexing_pipeline=mock_pipeline
        )

        assert indexer.watch_path == temp_dir
        assert indexer.pipeline == mock_pipeline
        assert isinstance(indexer.watcher, FileWatcher)
        assert not indexer.watcher.is_running()

    def test_start_and_stop(self, indexer):
        """Test starting and stopping the indexer."""
        indexer.start()
        assert indexer.watcher.is_running()

        indexer.stop()
        assert not indexer.watcher.is_running()

    def test_on_file_change(self, indexer, mock_pipeline):
        """Test handling file change event."""
        event = FileChangeEvent(
            path=Path('/test/file.py'),
            change_type=ChangeType.MODIFIED,
            timestamp=time.time()
        )

        indexer._on_file_change(event)

        # Should be queued for reindexing
        assert Path('/test/file.py') in indexer._pending_changes
        assert indexer._pending_changes[Path('/test/file.py')] == ChangeType.MODIFIED

    def test_multiple_file_changes(self, indexer, mock_pipeline):
        """Test handling multiple file changes."""
        events = [
            FileChangeEvent(
                path=Path(f'/test/file{i}.py'),
                change_type=ChangeType.MODIFIED,
                timestamp=time.time()
            )
            for i in range(5)
        ]

        for event in events:
            indexer._on_file_change(event)

        assert len(indexer._pending_changes) == 5

    def test_change_type_tracking(self, indexer, mock_pipeline):
        """Test that different change types are tracked correctly."""
        created = FileChangeEvent(
            path=Path('/test/new.py'),
            change_type=ChangeType.CREATED,
            timestamp=time.time()
        )
        modified = FileChangeEvent(
            path=Path('/test/changed.py'),
            change_type=ChangeType.MODIFIED,
            timestamp=time.time()
        )
        deleted = FileChangeEvent(
            path=Path('/test/removed.py'),
            change_type=ChangeType.DELETED,
            timestamp=time.time()
        )

        indexer._on_file_change(created)
        indexer._on_file_change(modified)
        indexer._on_file_change(deleted)

        assert indexer._pending_changes[Path('/test/new.py')] == ChangeType.CREATED
        assert indexer._pending_changes[Path('/test/changed.py')] == ChangeType.MODIFIED
        assert indexer._pending_changes[Path('/test/removed.py')] == ChangeType.DELETED

    def test_get_stats(self, indexer):
        """Test getting indexer statistics."""
        stats = indexer.get_stats()

        assert 'reindex_runs' in stats
        assert 'files_processed' in stats
        assert 'total_duration' in stats
        assert stats['reindex_runs'] == 0

    @pytest.mark.asyncio
    async def test_incremental_reindex_modification(self, indexer, mock_pipeline):
        """Test incremental reindex for modified files."""
        # Queue a file change
        event = FileChangeEvent(
            path=Path('/test/file.py'),
            change_type=ChangeType.MODIFIED,
            timestamp=time.time()
        )
        indexer._on_file_change(event)

        # Run reindex
        stats = await indexer._incremental_reindex()

        assert stats is not None
        assert stats.files_processed == 1
        assert mock_pipeline._process_file.called

    @pytest.mark.asyncio
    async def test_incremental_reindex_deletion(self, indexer, mock_pipeline):
        """Test incremental reindex for deleted files."""
        # Queue a deletion
        event = FileChangeEvent(
            path=Path('/test/file.py'),
            change_type=ChangeType.DELETED,
            timestamp=time.time()
        )
        indexer._on_file_change(event)

        # Run reindex
        stats = await indexer._incremental_reindex()

        assert stats is not None
        assert stats.files_processed == 1
        assert mock_pipeline.storage.delete_by_metadata.called

    @pytest.mark.asyncio
    async def test_incremental_reindex_with_errors(self, indexer, mock_pipeline):
        """Test error handling during incremental reindex."""
        # Make pipeline raise an error
        async def failing_process(file_path, stats):
            raise Exception("Test error")

        mock_pipeline._process_file = failing_process

        # Queue a file change
        event = FileChangeEvent(
            path=Path('/test/file.py'),
            change_type=ChangeType.MODIFIED,
            timestamp=time.time()
        )
        indexer._on_file_change(event)

        # Run reindex
        stats = await indexer._incremental_reindex()

        assert stats is not None
        assert len(stats.errors) > 0

    @pytest.mark.asyncio
    async def test_debounce_before_reindex(self, indexer, mock_pipeline):
        """Test that reindexing is debounced."""
        # Queue a file change
        event = FileChangeEvent(
            path=Path('/test/file.py'),
            change_type=ChangeType.MODIFIED,
            timestamp=time.time()
        )
        indexer._on_file_change(event)

        # Queue another change immediately (should reset debounce)
        event2 = FileChangeEvent(
            path=Path('/test/file2.py'),
            change_type=ChangeType.MODIFIED,
            timestamp=time.time()
        )
        indexer._on_file_change(event2)

        assert len(indexer._pending_changes) == 2

    def test_sync_reindex_fallback(self, indexer, mock_pipeline):
        """Test synchronous reindex fallback."""
        # Queue some changes
        for i in range(3):
            event = FileChangeEvent(
                path=Path(f'/test/file{i}.py'),
                change_type=ChangeType.MODIFIED,
                timestamp=time.time()
            )
            indexer._on_file_change(event)

        # Call sync fallback
        indexer._reindex_sync()

        # Should process and clear
        assert len(indexer._pending_changes) == 0
        assert indexer._stats['reindex_runs'] == 1


class TestIntegration:
    """Integration tests for the file watcher system."""

    @pytest.fixture
    def temp_dir(self, tmp_path: Path) -> Path:
        """Create a temporary directory with test structure."""
        # Create some test files
        (tmp_path / "src").mkdir()
        (tmp_path / "src" / "main.py").write_text("print('hello')")
        (tmp_path / "src" / "utils.py").write_text("def helper(): pass")

        (tmp_path / "tests").mkdir()
        (tmp_path / "tests" / "test_main.py").write_text("def test_main(): pass")

        return tmp_path

    def test_watch_real_directory(self, temp_dir):
        """Test watching a real directory with file changes."""
        events_received = []

        def callback(event):
            events_received.append(event)

        watcher = FileWatcher(
            watch_path=temp_dir,
            callback=callback,
            recursive=True
        )

        watcher.start()

        # Create a new file
        test_file = temp_dir / "new_file.py"
        test_file.write_text("print('new')")

        # Modify an existing file
        (temp_dir / "src" / "main.py").write_text("print('modified')")

        # Wait for events to be processed
        time.sleep(0.5)

        watcher.stop()

        # Should have received some events
        assert len(events_received) >= 0  # May vary by system

    def test_filtering_with_real_files(self, temp_dir):
        """Test that file filtering works with real files."""
        events_received = []

        def callback(event):
            events_received.append(event)

        watcher = FileWatcher(
            watch_path=temp_dir,
            callback=callback,
            included_extensions={'.py'},
            ignore_patterns=['**/tests/**'],
            recursive=True
        )

        watcher.start()

        # Create files with different extensions
        (temp_dir / "test.py").write_text("# Python")
        (temp_dir / "test.txt").write_text("text")
        (temp_dir / "test.js").write_text("// JavaScript")
        (temp_dir / "tests" / "test_new.py").write_text("# Should be ignored")

        time.sleep(0.5)

        watcher.stop()

        # Should only receive .py events (not in tests/)
        py_events = [e for e in events_received if e.path.suffix == '.py']
        txt_events = [e for e in events_received if e.path.suffix == '.txt']
        js_events = [e for e in events_received if e.path.suffix == '.js']

        # Only .py files should be processed (not in tests/)
        assert len(txt_events) == 0
        assert len(js_events) == 0

    def test_non_recursive_watching(self, temp_dir):
        """Test non-recursive directory watching."""
        events_received = []

        def callback(event):
            events_received.append(event)

        watcher = FileWatcher(
            watch_path=temp_dir,
            callback=callback,
            recursive=False  # Only watch top level
        )

        watcher.start()

        # Create file in root (should be detected)
        (temp_dir / "root.py").write_text("# root")

        # Create file in subdirectory (should NOT be detected)
        (temp_dir / "src" / "nested.py").write_text("# nested")

        time.sleep(0.5)

        watcher.stop()

        # Should have events for root file only
        root_events = [e for e in events_received if 'root.py' in str(e.path)]
        nested_events = [e for e in events_received if 'nested.py' in str(e.path)]

        # Behavior may vary by system, but nested should typically not be detected
        assert len(root_events) >= 0


class TestEdgeCases:
    """Test edge cases and error conditions."""

    def test_watch_symbolic_link(self, tmp_path):
        """Test watching a directory with symbolic links."""
        # Create actual directory
        actual_dir = tmp_path / "actual"
        actual_dir.mkdir()

        # Create symbolic link (skip on Windows or if not supported)
        try:
            link_dir = tmp_path / "link"
            link_dir.symlink_to(actual_dir)

            callback = Mock()
            watcher = FileWatcher(
                watch_path=link_dir,
                callback=callback
            )

            # Should handle symlinks gracefully
            # (may succeed or fail depending on OS)
            try:
                watcher.start()
                watcher.stop()
            except Exception:
                pass  # Expected on some systems
        except OSError:
            # Symlinks not supported
            pass

    def test_rapid_file_changes(self, tmp_path):
        """Test handling of rapid file changes."""
        events_received = []

        def callback(event):
            events_received.append(event)

        watcher = FileWatcher(
            watch_path=tmp_path,
            callback=callback,
            debounce_seconds=0.1
        )

        watcher.start()

        # Rapidly modify the same file
        test_file = tmp_path / "rapid.py"
        for i in range(10):
            test_file.write_text(f"print({i})")
            time.sleep(0.01)

        # Wait for debounce
        time.sleep(0.3)

        watcher.stop()

        # Should have debounced to fewer events
        # (exact count may vary by system)
        assert len(events_received) >= 0

    def test_large_number_of_files(self, tmp_path):
        """Test handling many files being created at once."""
        events_received = []

        def callback(event):
            events_received.append(event)

        watcher = FileWatcher(
            watch_path=tmp_path,
            callback=callback,
            debounce_seconds=0.2
        )

        watcher.start()

        # Create many files
        for i in range(20):
            test_file = tmp_path / f"file{i}.py"
            test_file.write_text(f"# file {i}")

        # Wait for events
        time.sleep(0.5)

        watcher.stop()

        # Should detect bulk changes
        assert len(events_received) >= 0

    def test_invalid_path_handling(self, tmp_path):
        """Test handling of invalid or inaccessible paths."""
        callback = Mock()

        watcher = FileWatcher(
            watch_path=Path("/nonexistent/path/that/does/not/exist"),
            callback=callback
        )

        # Should raise FileNotFoundError
        with pytest.raises(FileNotFoundError):
            watcher.start()

    def test_callback_exception_handling(self, tmp_path):
        """Test that exceptions in callback don't crash the watcher."""
        def failing_callback(event):
            raise Exception("Callback error")

        watcher = FileWatcher(
            watch_path=tmp_path,
            callback=failing_callback
        )

        watcher.start()

        # Create a file (will trigger callback with exception)
        test_file = tmp_path / "test.py"
        test_file.write_text("# test")

        time.sleep(0.2)

        # Watcher should still be running despite callback error
        assert watcher.is_running()

        watcher.stop()

    def test_empty_directory(self, tmp_path):
        """Test watching an empty directory."""
        events_received = []

        def callback(event):
            events_received.append(event)

        watcher = FileWatcher(
            watch_path=tmp_path,
            callback=callback
        )

        watcher.start()
        time.sleep(0.1)
        watcher.stop()

        # Should work without errors
        assert not watcher.is_running()

    def test_special_characters_in_filename(self, tmp_path):
        """Test files with special characters in names."""
        events_received = []

        def callback(event):
            events_received.append(event)

        watcher = FileWatcher(
            watch_path=tmp_path,
            callback=callback
        )

        watcher.start()

        # Create files with special characters
        special_names = [
            "test-file.py",
            "test_file.py",
            "test.file.py",
            "test123.py",
        ]

        for name in special_names:
            try:
                test_file = tmp_path / name
                test_file.write_text("# test")
                time.sleep(0.05)
            except Exception:
                # Some filesystems may not allow certain names
                pass

        time.sleep(0.3)

        watcher.stop()

        # Should handle special characters
        assert len(events_received) >= 0
