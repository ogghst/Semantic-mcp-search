# File Watcher Implementation

## Overview

The File Watcher implementation provides comprehensive file system monitoring with advanced filtering, debouncing, and integration with the indexing pipeline. This document details the implementation, features, and usage.

## Files

- **Implementation**: `src/semantic_search/indexer/watcher.py` (593 lines)
- **Tests**: `tests/unit/test_watcher.py` (972 lines)

## Architecture

### Core Classes

#### 1. `ChangeType` (Enum)
Defines the types of file changes:
- `CREATED`: New file created
- `MODIFIED`: File content changed
- `DELETED`: File removed

#### 2. `FileChangeEvent` (Dataclass)
Represents a file change event:
```python
@dataclass
class FileChangeEvent:
    path: Path              # File path
    change_type: ChangeType # Type of change
    timestamp: float        # Event timestamp
```

**Features**:
- Hashable for use in sets and dict keys
- Equality comparison based on path, type, and timestamp

#### 3. `BulkChangeSummary` (Dataclass)
Tracks bulk file changes (e.g., git checkout):
```python
@dataclass
class BulkChangeSummary:
    created: Set[Path]   # Created files
    modified: Set[Path]  # Modified files
    deleted: Set[Path]   # Deleted files
    timestamp: float     # Summary timestamp
```

**Methods**:
- `total_changes`: Count all changes
- `is_empty()`: Check if any changes occurred
- `get_all_paths()`: Get all changed file paths

#### 4. `FileWatcherHandler` (FileSystemEventHandler)
Handles file system events with filtering and debouncing.

**Features**:
- File extension filtering
- Ignore pattern matching
- Debouncing of rapid changes
- Bulk change detection
- Move/rename handling

**Constructor Parameters**:
```python
FileWatcherHandler(
    callback: Callable[[FileChangeEvent], None],
    included_extensions: Set[str] = {'.py', '.js', ...},
    ignore_patterns: List[str] = ['**/.git/**', ...],
    debounce_seconds: float = 1.0,
    bulk_threshold: int = 10
)
```

**Methods**:
- `on_created(event)`: Handle file creation
- `on_modified(event)`: Handle file modification
- `on_deleted(event)`: Handle file deletion
- `on_moved(event)`: Handle file move/rename
- `_should_process_file(path)`: Check if file matches filters
- `_queue_event(event)`: Queue event with debouncing
- `_flush_events()`: Flush pending events after debounce

#### 5. `FileWatcher`
High-level file watcher with configuration support.

**Constructor Parameters**:
```python
FileWatcher(
    watch_path: Path,
    callback: Callable[[FileChangeEvent], None],
    settings: Optional[Settings] = None,
    recursive: bool = True,
    included_extensions: Optional[Set[str]] = None,
    ignore_patterns: Optional[List[str]] = None,
    debounce_seconds: float = 1.0
)
```

**Methods**:
- `start()`: Start watching for changes
- `stop()`: Stop watching
- `is_running()`: Check if watcher is active
- `get_stats()`: Get watcher statistics
- `reset_stats()`: Reset statistics

**Statistics Tracked**:
- `events_processed`: Number of events processed
- `events_filtered`: Number of events filtered out
- `bulk_changes`: Number of bulk change events
- `start_time`: When watcher started
- `uptime_seconds`: How long watcher has been running

#### 6. `IncrementalIndexer`
Integrates FileWatcher with IndexingPipeline for automatic reindexing.

**Constructor Parameters**:
```python
IncrementalIndexer(
    watch_path: Path,
    indexing_pipeline: IndexingPipeline,
    settings: Optional[Settings] = None
)
```

**Methods**:
- `start()`: Start watching and auto-reindexing
- `stop()`: Stop watching and wait for pending reindex
- `_on_file_change(event)`: Handle file change event
- `_incremental_reindex()`: Perform incremental reindexing
- `get_stats()`: Get indexer statistics

**Reindexing Behavior**:
- Debounced by 2 seconds to batch rapid changes
- Handles CREATED/MODIFIED by re-indexing file
- Handles DELETED by removing from vector store
- Tracks statistics on reindex runs and performance

## Features

### 1. File Extension Filtering

Monitor only specific file types:
```python
watcher = FileWatcher(
    watch_path=Path("/code"),
    callback=callback,
    included_extensions={'.py', '.js', '.ts'}
)
```

### 2. Ignore Patterns

Exclude directories and file patterns:
```python
watcher = FileWatcher(
    watch_path=Path("/code"),
    callback=callback,
    ignore_patterns=[
        '**/.git/**',
        '**/node_modules/**',
        '**/__pycache__/**',
        '**/venv/**',
        '**/dist/**',
        '**/build/**'
    ]
)
```

### 3. Debouncing

Automatically debounce rapid changes to the same file:
```python
watcher = FileWatcher(
    watch_path=Path("/code"),
    callback=callback,
    debounce_seconds=1.0  # Wait 1s before processing
)
```

### 4. Bulk Change Detection

Detects bulk operations (git checkout, branch switch) and optimizes:
```python
handler = FileWatcherHandler(
    callback=callback,
    bulk_threshold=10  # Trigger bulk mode after 10 changes
)
```

### 5. Integration with Settings

Load configuration from Settings object:
```python
from semantic_search.config import Settings

settings = Settings()
watcher = FileWatcher(
    watch_path=Path("/code"),
    callback=callback,
    settings=settings  # Loads extensions and patterns from config
)
```

### 6. Recursive Watching

Monitor subdirectories recursively:
```python
watcher = FileWatcher(
    watch_path=Path("/code"),
    callback=callback,
    recursive=True  # Watch all subdirectories
)
```

### 7. Automatic Reindexing

IncrementalIndexer automatically updates the search index:
```python
from semantic_search.indexer.pipeline import IndexingPipeline

pipeline = IndexingPipeline(...)
indexer = IncrementalIndexer(
    watch_path=Path("/code"),
    indexing_pipeline=pipeline
)

indexer.start()  # Starts watching and auto-reindexing
```

## Usage Examples

### Basic File Watching

```python
from pathlib import Path
from semantic_search.indexer.watcher import FileWatcher, FileChangeEvent

def on_file_change(event: FileChangeEvent):
    print(f"File {event.change_type.value}: {event.path}")

watcher = FileWatcher(
    watch_path=Path("./my_project"),
    callback=on_file_change,
    recursive=True
)

watcher.start()

# Watcher runs in background...
# Create, modify, or delete files to see events

watcher.stop()
```

### Advanced Filtering

```python
watcher = FileWatcher(
    watch_path=Path("./my_project"),
    callback=on_file_change,
    included_extensions={'.py', '.js', '.ts', '.jsx', '.tsx'},
    ignore_patterns=[
        '**/.git/**',
        '**/node_modules/**',
        '**/dist/**',
        '**/build/**',
        '**/*.test.js',
        '**/*.spec.ts'
    ],
    debounce_seconds=2.0
)

watcher.start()
```

### Integration with Indexing Pipeline

```python
from semantic_search.indexer.pipeline import IndexingPipeline
from semantic_search.indexer.watcher import IncrementalIndexer
from semantic_search.config import Settings

# Setup
settings = Settings()
pipeline = IndexingPipeline(
    settings=settings,
    chunker=chunker,
    embeddings=embeddings,
    storage=storage
)

# Create indexer
indexer = IncrementalIndexer(
    watch_path=settings.paths.codebase_path,
    indexing_pipeline=pipeline,
    settings=settings
)

# Start automatic reindexing
indexer.start()

# Files are now automatically reindexed when changed
# Check statistics
stats = indexer.get_stats()
print(f"Reindex runs: {stats['reindex_runs']}")
print(f"Files processed: {stats['files_processed']}")

# Stop
indexer.stop()
```

### Custom Event Handling

```python
from semantic_search.indexer.watcher import ChangeType

def smart_callback(event: FileChangeEvent):
    if event.change_type == ChangeType.DELETED:
        # Remove from index
        print(f"Removing {event.path} from index")
    elif event.change_type == ChangeType.CREATED:
        # Index new file
        print(f"Indexing new file {event.path}")
    else:  # MODIFIED
        # Re-index modified file
        print(f"Re-indexing {event.path}")

watcher = FileWatcher(
    watch_path=Path("./code"),
    callback=smart_callback
)
```

## Configuration

### Default Extensions

Monitored by default:
- Python: `.py`
- JavaScript: `.js`, `.jsx`
- TypeScript: `.ts`, `.tsx`
- Markdown: `.md`
- Text: `.txt`
- Config: `.json`, `.yaml`, `.yml`

### Default Ignore Patterns

Ignored by default:
- `**/.git/**` - Git directory
- `**/node_modules/**` - Node.js dependencies
- `**/__pycache__/**` - Python cache
- `**/.pytest_cache/**` - Pytest cache
- `**/venv/**` - Python virtual environment
- `**/env/**` - Python environment
- `**/.venv/**` - Python virtual environment
- `**/dist/**` - Distribution files
- `**/build/**` - Build artifacts
- `**/*.pyc` - Python bytecode
- `**/*.pyo` - Python optimized bytecode
- `**/.DS_Store` - macOS metadata
- `**/Thumbs.db` - Windows thumbnail cache

## Testing

### Test Coverage

The implementation includes comprehensive tests:

1. **TestFileChangeEvent** (3 tests)
   - Event creation
   - Hashability for sets/dicts
   - Equality comparison

2. **TestBulkChangeSummary** (2 tests)
   - Empty summary
   - Summary with various changes

3. **TestFileWatcherHandler** (9 tests)
   - Extension filtering
   - Ignore pattern matching
   - Combined filters
   - Event handling (created, modified, deleted, moved)
   - Debouncing
   - Bulk change detection
   - Directory filtering

4. **TestFileWatcher** (10 tests)
   - Initialization
   - Starting/stopping
   - Error handling (nonexistent path)
   - Custom extensions and patterns
   - Statistics tracking
   - Uptime tracking

5. **TestIncrementalIndexer** (8 tests)
   - Initialization
   - Start/stop
   - File change handling
   - Change type tracking
   - Incremental reindex (modified, deleted)
   - Error handling
   - Debouncing

6. **TestIntegration** (3 tests)
   - Real directory watching
   - File filtering with real files
   - Recursive vs non-recursive

7. **TestEdgeCases** (8 tests)
   - Symbolic links
   - Rapid file changes
   - Large number of files
   - Invalid paths
   - Callback exceptions
   - Empty directory
   - Special characters in filenames

### Running Tests

```bash
# Run all watcher tests
pytest tests/unit/test_watcher.py -v

# Run specific test class
pytest tests/unit/test_watcher.py::TestFileWatcher -v

# Run with coverage
pytest tests/unit/test_watcher.py --cov=src/semantic_search/indexer/watcher

# Run specific test
pytest tests/unit/test_watcher.py::TestFileWatcher::test_start_watcher -v
```

## Performance Considerations

### Debouncing

- Default debounce: 1 second
- Prevents excessive reindexing during rapid changes
- Can be configured per instance

### Bulk Changes

- Threshold: 10 files
- Automatically detects bulk operations
- Logs bulk mode for monitoring

### Statistics Tracking

- Minimal overhead
- Useful for monitoring and debugging
- Can be reset without stopping watcher

### Async/Sync Fallback

- Uses async when event loop is available
- Falls back to sync for testing or non-async contexts
- Handles both gracefully

## Error Handling

### Watcher Errors

- Nonexistent path: Raises `FileNotFoundError`
- Already running: Logs warning, no-op
- Stop without start: No-op, safe to call

### Callback Errors

- Exceptions in callback are logged but don't crash watcher
- Watcher continues running after callback errors
- Errors are logged with file path details

### Reindexing Errors

- File processing errors are recorded in stats
- Other files continue processing
- Full error list available in `IndexingStats.errors`

## Best Practices

1. **Always stop the watcher** when done to release resources
2. **Use appropriate debounce intervals** for your use case
3. **Filter aggressively** with ignore patterns to reduce noise
4. **Monitor statistics** to understand watcher behavior
5. **Handle exceptions** in callbacks appropriately
6. **Test with real files** before production use
7. **Consider filesystem limitations** (network drives, etc.)

## Limitations

1. **Network filesystems**: May have inconsistent behavior on network drives
2. **Symbolic links**: Handling varies by operating system
3. **Rapid changes**: Very rapid changes (>100/sec) may be missed
4. **File system events**: Some filesystems have limited event support

## Dependencies

- `watchdog`: File system event monitoring
- `asyncio`: Async event handling
- `pathlib`: Path operations
- `logging`: Structured logging
- `fnmatch`: Pattern matching
- `time`: Timestamps and debouncing

## Future Enhancements

Potential improvements:
1. Configurable bulk threshold
2. Pattern-based callbacks (different callbacks per pattern)
3. Event replay for missed events
4. Persistent event queue
5. Multi-directory watching
6. Performance metrics dashboard
7. Event prioritization
8. Rate limiting

## License

Apache-2.0

## Author

ogghst (nicola@ogghst.com)
