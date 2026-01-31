# Indexing Pipeline Implementation

## Overview

Complete implementation of the indexing pipeline with incremental updates, batch processing, and comprehensive error handling.

## Files Modified/Created

### 1. `/home/nicola/dev/Semantic-mcp-search/src/semantic_search/indexer/pipeline.py`

**Enhanced with the following features:**

#### IndexingState Dataclass
```python
@dataclass
class IndexingState:
    """Persistent indexing state for incremental updates."""
    last_indexed_time: str
    merkle_root: str
    indexed_files: Dict[str, str]  # file_path -> content_hash
    total_chunks: int
    last_updated: str
```

**Methods:**
- `to_dict()` - Serialize to dictionary
- `from_dict()` - Deserialize from dictionary
- `save(path)` - Persist state to file
- `load(path)` - Load state from file

#### Enhanced IndexingStats Dataclass
```python
@dataclass
class IndexingStats:
    """Statistics from an indexing run."""
    files_processed: int
    files_skipped: int
    files_added: int
    files_modified: int
    files_deleted: int
    files_failed: int
    chunks_created: int
    chunks_reused: int
    total_tokens: int
    embeddings_generated: int
    errors: List[str]
    duration_seconds: float
    merkle_root: str
    batch_count: int
```

**Methods:**
- `add_error(file_path, error)` - Add error with context
- `get_success_rate()` - Calculate success rate

#### ProgressCallback Class
```python
class ProgressCallback:
    """Callback for tracking indexing progress."""
```

**Callbacks:**
- `on_file_complete(path, count)` - Called when file processing completes
- `on_batch_complete(batch_num, total)` - Called when batch completes
- `on_error(path, error)` - Called when error occurs

#### IndexingPipeline Class

**Constructor Parameters:**
- `settings` - Configuration settings
- `chunker` - Tree-sitter chunker
- `embeddings` - Embedding generator
- `storage` - Vector store backend
- `state_file` - Path to persistent state file (optional)
- `batch_size` - Files per batch (default: 50)
- `max_workers` - Parallel workers (default: 4)

**Main Methods:**

1. `index_repository(force_reindex=False, progress_callback=None)`
   - Orchestrates complete indexing pipeline
   - Detects added/modified/removed files via Merkle tree
   - Processes files in batches
   - Returns IndexingStats

2. `_discover_files()`
   - Scans codebase for files matching patterns
   - Filters by extension, size, and ignore patterns
   - Handles symlinks and hidden files
   - Returns sorted list of Path objects

3. `_detect_changes(files, force_reindex)`
   - Uses MerkleTreeManager to detect changes
   - Returns (added, modified, removed) file lists

4. `_process_files_batch(files, stats, progress_callback)`
   - Processes files in configurable batches
   - Calls progress callbacks
   - Handles errors per-file (continues on error)
   - Persists storage after all batches

5. `_process_file(file_path, stats)`
   - Chunks file with Tree-sitter
   - Performs deduplication via content hashes
   - Generates embeddings in batch
   - Stores in vector database
   - Tracks statistics

6. `_remove_deleted_files(removed_files, stats)`
   - Removes deleted files from vector store
   - Handles errors gracefully

7. `_update_state(files, stats)`
   - Updates IndexingState with timestamps
   - Updates Merkle root
   - Updates indexed files map
   - Persists to disk

8. `get_status()`
   - Returns current indexing status
   - Includes vector count, timestamps, stats

9. `clear_index()`
   - Clears all indexed data
   - Resets state and Merkle tree
   - Cleans up storage

10. `shutdown()`
    - Cleanup resources
    - Shutdown thread pool

### 2. `/home/nicola/dev/Semantic-mcp-search/src/semantic_search/indexer/merkle.py`

**Added static method:**
```python
@staticmethod
def hash_content(content: str) -> str:
    """Compute SHA-256 hash of text content."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()
```

### 3. `/home/nicola/dev/Semantic-mcp-search/tests/integration/test_pipeline.py`

**Comprehensive test suite with the following test classes:**

#### TestIndexingPipeline
- `test_indexing_pipeline_initialization` - Verifies imports
- `test_file_discovery_filters_correctly` - Tests file filtering logic
- `test_indexing_state_persistence` - Tests state save/load
- `test_indexing_stats_tracking` - Tests statistics tracking
- `test_progress_callback` - Tests callback system
- `test_merkle_tree_integration` - Tests Merkle tree hashing
- `test_chunker_integration` - Tests Tree-sitter chunking
- `test_batch_processing_logic` - Tests batch calculations

#### TestFullPipelineIntegration
- `test_end_to_end_indexing_mock` - Full E2E test with mocks

## Key Features

### 1. Incremental Updates
- Uses Merkle tree to detect changed files
- Only reindexes added/modified files
- Removes deleted files from vector store
- Tracks file content hashes for deduplication

### 2. Batch Processing
- Configurable batch size (default: 50 files)
- Processes files in batches for efficiency
- Tracks batch progress
- Persists after each batch completes

### 3. Parallel Embedding Generation
- Batches embedding requests
- Uses ThreadPoolExecutor for parallelism
- Configurable worker count (default: 4)

### 4. Chunk Deduplication
- Computes SHA-256 hash for each chunk
- Checks vector store before generating embeddings
- Reuses existing embeddings when content unchanged
- Tracks `chunks_reused` statistic

### 5. Error Handling
- Skips files that fail parsing
- Logs errors with full context
- Continues processing after errors
- Tracks `files_failed` and error messages
- Graceful degradation on non-fatal errors

### 6. Progress Tracking
- Optional callbacks for progress monitoring
- File complete callback with chunk count
- Batch complete callback with progress
- Error callback for failed files

### 7. State Persistence
- IndexingState saved to JSON
- Tracks last indexed time
- Stores file hashes for change detection
- Merkle root for tree-level validation
- Survives process restarts

## Pipeline Stages

```
1. File Discovery
   └─> Scan codebase, apply filters, return file list

2. Change Detection
   └─> Build Merkle tree, compare with state
   └─> Identify added/modified/removed files

3. Deleted File Cleanup
   └─> Remove from vector store

4. Batch Processing
   └─> For each batch:
       ├─> For each file:
       │   ├─> Chunk with Tree-sitter
       │   ├─> Check for duplicates
       │   ├─> Generate embeddings
       │   └─> Store in vector DB
       └─> Persist storage

5. State Update
   └─> Update IndexingState
   └─> Save to disk
```

## Usage Example

```python
from semantic_search.indexer.pipeline import IndexingPipeline, ProgressCallback
from semantic_search.processing.chunker import TreeSitterChunker
from semantic_search.embeddings.factory import create_embedding_generator
from semantic_search.storage.factory import create_vector_store
from semantic_search.config import get_settings

# Setup
settings = get_settings()
chunker = TreeSitterChunker()
embeddings = create_embedding_generator(settings)
storage = create_vector_store(settings)

# Create pipeline
pipeline = IndexingPipeline(
    settings=settings,
    chunker=chunker,
    embeddings=embeddings,
    storage=storage,
    batch_size=50,
    max_workers=4
)

# Optional: progress tracking
def on_file_complete(path, count):
    print(f"Indexed {path}: {count} chunks")

def on_batch_complete(batch, total):
    print(f"Batch {batch}/{total} complete")

progress = ProgressCallback(
    on_file_complete=on_file_complete,
    on_batch_complete=on_batch_complete
)

# Run indexing
stats = await pipeline.index_repository(
    force_reindex=False,
    progress_callback=progress
)

# Check results
print(f"Processed: {stats.files_processed}")
print(f"Skipped: {stats.files_skipped}")
print(f"Chunks: {stats.chunks_created}")
print(f"Duration: {stats.duration_seconds:.2f}s")
print(f"Success rate: {stats.get_success_rate():.1%}")

# Get status
status = await pipeline.get_status()
print(f"Total vectors: {status['vector_count']}")

# Cleanup
pipeline.shutdown()
```

## Statistics Tracked

The `IndexingStats` dataclass tracks:
- **Files:** processed, skipped, added, modified, deleted, failed
- **Chunks:** created, reused
- **Tokens:** total count
- **Embeddings:** generated
- **Batches:** processed
- **Merkle root:** for validation
- **Duration:** in seconds
- **Errors:** list with context

## Configuration

Pipeline behavior controlled by settings:

```python
# File discovery
settings.paths.codebase_path  # Root path to index
settings.paths.ignore_patterns  # Glob patterns to ignore
settings.indexing.supported_extensions  # File extensions to index
settings.indexing.max_file_size  # Max file size in bytes
settings.indexing.skip_hidden  # Skip dotfiles

# Chunking
settings.indexing.chunk_size  # Target chunk size
settings.indexing.chunk_overlap  # Overlap between chunks

# Storage
settings.vectorstore.path  # Vector store directory
```

## Error Handling Strategy

1. **File Reading Errors**
   - Skip file, log error, continue processing

2. **Parsing Errors**
   - Log error, skip file, continue

3. **Embedding Errors**
   - Log error, skip file, continue

4. **Storage Errors**
   - Log error, mark file as failed, continue

5. **State Persistence Errors**
   - Log warning, don't fail indexing

All errors include:
- File path
- Error message
- Stack trace (in logs)
- Added to `stats.errors` list

## Performance Considerations

1. **Memory Efficiency**
   - Files processed one at a time
   - Embeddings batched
   - State persisted incrementally

2. **Parallelism**
   - ThreadPoolExecutor for concurrent operations
   - Configurable worker count

3. **I/O Optimization**
   - Single pass for file discovery
   - Batched storage operations
   - Persistent state reduces rescans

4. **Deduplication**
   - Content hashes avoid re-embedding
   - Chunk reuse reduces API calls

## Testing

Run tests with:
```bash
# All tests
pytest tests/integration/test_pipeline.py -v

# Specific test
pytest tests/integration/test_pipeline.py::TestIndexingPipeline::test_indexing_state_persistence -v

# Integration tests only
pytest tests/integration/test_pipeline.py::TestFullPipelineIntegration -v -m integration
```

## Future Enhancements

Potential improvements:
1. **Parallel File Processing** - Process multiple files concurrently
2. **Streaming Embeddings** - Stream embeddings as chunks are generated
3. **Checkpointing** - Save progress mid-batch for resumability
4. **Priority Queuing** - Prioritize frequently changed files
5. **Compression** - Compress state file for large codebases
6. **Metrics Export** - Export metrics to monitoring systems
7. **Webhooks** - Notify external systems on completion

## Dependencies

Required modules:
- `asyncio` - Async operations
- `hashlib` - Content hashing
- `json` - State serialization
- `logging` - Error logging
- `pathlib` - Path handling
- `dataclasses` - Data structures
- `datetime` - Timestamps
- `concurrent.futures` - Parallelism
- `typing` - Type hints
- `fnmatch` - Pattern matching

## Notes

- All file paths stored as relative to codebase root
- Content hashes use SHA-256 (64 hex characters)
- State file in JSON for human readability/editability
- Merkle tree state persisted separately
- Thread pool shutdown required for cleanup
- Async methods require async/await or asyncio.run()
