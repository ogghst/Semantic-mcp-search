"""
Integration tests for SemanticSearchOrchestrator.

Tests the complete lifecycle of the orchestrator including:
- Initialization
- Component startup
- Indexing operations
- Search functionality
- File watching
- Graceful shutdown
- Health checks
"""

import asyncio
import json
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock
import pytest

from semantic_search.orchestrator import (
    SemanticSearchOrchestrator,
    OrchestratorState,
    OrchestratorStatus,
    OrchestratorError,
    InitializationError,
    ComponentError,
)
from semantic_search.config import Settings
from semantic_search.indexer.pipeline import IndexingStats
from semantic_search.indexer.watcher import FileChangeEvent, ChangeType


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def temp_dir():
    """Create a temporary directory for test data."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def mock_settings(temp_dir):
    """Create mock settings with temporary paths."""
    settings = Settings()
    settings.paths.codebase_path = str(temp_dir / "codebase")
    settings.vectorstore.path = str(temp_dir / "vectorstore")
    settings.paths.temp_dir = str(temp_dir / "temp")
    settings.paths.logs_dir = str(temp_dir / "logs")

    # Create directories
    for path in [
        settings.paths.codebase_path,
        settings.vectorstore.path,
        settings.paths.temp_dir,
        settings.paths.logs_dir,
    ]:
        Path(path).mkdir(parents=True, exist_ok=True)

    # Create some test files
    (Path(settings.paths.codebase_path) / "test.py").write_text("""
def hello_world():
    print("Hello, World!")

class TestClass:
    def test_method(self):
        return 42
""")

    return settings


@pytest.fixture
def mock_vector_store():
    """Create a mock vector store."""
    store = AsyncMock()
    store.count = AsyncMock(return_value=0)
    store.add = AsyncMock()
    store.add_batch = AsyncMock()
    store.search = AsyncMock(return_value=[])
    store.delete = AsyncMock()
    store.delete_by_metadata = AsyncMock()
    store.get = AsyncMock(return_value=None)
    store.persist = AsyncMock()
    store.clear = AsyncMock()

    return store


@pytest.fixture
def mock_embeddings():
    """Create a mock embedding generator."""
    embeddings = AsyncMock()
    embeddings.embed = AsyncMock(return_value=[0.1] * 1536)
    embeddings.embed_batch = AsyncMock(return_value=[[0.1] * 1536, [0.2] * 1536])
    embeddings.embed_query = AsyncMock(return_value=[0.1] * 1536)
    embeddings.get_dimension = MagicMock(return_value=1536)

    return embeddings


@pytest.fixture
def mock_chunker():
    """Create a mock chunker."""
    chunker = MagicMock()
    chunker.chunk_file = MagicMock(return_value=[
        {
            "content": "def hello_world():\n    print('Hello, World!')",
            "file_path": "test.py",
            "start_line": 1,
            "end_line": 2,
            "token_count": 10,
            "language": "python",
        }
    ])

    return chunker


@pytest.fixture
async def orchestrator_with_mocks(mock_settings, mock_vector_store, mock_embeddings, mock_chunker):
    """Create an orchestrator with all components mocked."""
    orchestrator = SemanticSearchOrchestrator(settings=mock_settings)

    # Manually set mocks to avoid initialization
    orchestrator.vector_store = mock_vector_store
    orchestrator.embeddings = mock_embeddings
    orchestrator.chunker = mock_chunker
    orchestrator._state = OrchestratorState.READY

    return orchestrator


# ============================================================================
# Initialization Tests
# ============================================================================


@pytest.mark.asyncio
async def test_orchestrator_initialization_success(mock_settings):
    """Test successful orchestrator initialization."""
    with patch('semantic_search.orchestrator.VectorStoreFactory') as mock_vs_factory, \
         patch('semantic_search.orchestrator.EmbeddingProviderFactory') as mock_emb_factory, \
         patch('semantic_search.orchestrator.TreeSitterChunker'), \
         patch('semantic_search.orchestrator.IndexingPipeline'), \
         patch('semantic_search.orchestrator.SearchPipeline'), \
         patch('semantic_search.orchestrator.FileWatcher'), \
         patch('semantic_search.orchestrator.IndexingScheduler'):

        # Setup mocks
        mock_vs = AsyncMock()
        mock_vs.count = AsyncMock(return_value=0)
        mock_vs_factory.create.return_value = mock_vs

        mock_emb = AsyncMock()
        mock_emb.get_dimension = MagicMock(return_value=1536)
        mock_emb_factory.create.return_value = mock_emb

        mock_scheduler = AsyncMock()
        mock_scheduler.start = AsyncMock()

        mock_watcher = MagicMock()
        mock_watcher.start = MagicMock()

        # Create and initialize orchestrator
        orchestrator = SemanticSearchOrchestrator(settings=mock_settings)
        assert orchestrator._state == OrchestratorState.UNINITIALIZED

        await orchestrator.initialize()

        # Verify state transitions
        assert orchestrator._state == OrchestratorState.READY
        assert orchestrator.vector_store is not None
        assert orchestrator.embeddings is not None
        assert orchestrator.chunker is not None
        assert orchestrator.indexing_pipeline is not None
        assert orchestrator.search_pipeline is not None


@pytest.mark.asyncio
async def test_orchestrator_initialization_failure_vector_store(mock_settings):
    """Test initialization failure when vector store fails."""
    with patch('semantic_search.orchestrator.VectorStoreFactory') as mock_factory:
        mock_factory.create.side_effect = Exception("Vector store connection failed")

        orchestrator = SemanticSearchOrchestrator(settings=mock_settings)

        with pytest.raises(InitializationError):
            await orchestrator.initialize()

        assert orchestrator._state == OrchestratorState.ERROR
        assert len(orchestrator._status.errors) > 0


@pytest.mark.asyncio
async def test_orchestrator_double_initialization(mock_settings):
    """Test that double initialization raises an error."""
    orchestrator = SemanticSearchOrchestrator(settings=mock_settings)
    orchestrator._state = OrchestratorState.READY

    with pytest.raises(InitializationError):
        await orchestrator.initialize()


# ============================================================================
# Start and Stop Tests
# ============================================================================


@pytest.mark.asyncio
async def test_orchestrator_start_with_initial_index(orchestrator_with_mocks):
    """Test starting orchestrator with initial indexing."""
    orchestrator = orchestrator_with_mocks

    # Mock the pipeline
    orchestrator.indexing_pipeline = AsyncMock()
    orchestrator.indexing_pipeline.index_repository = AsyncMock(
        return_value=IndexingStats(
            files_processed=1,
            chunks_created=5,
            duration_seconds=1.0,
        )
    )
    orchestrator.indexing_pipeline.merkle_tree = MagicMock()
    orchestrator.indexing_pipeline.merkle_tree.to_dict = MagicMock(return_value={})

    with patch.object(orchestrator, '_run_initial_index', new_callable=AsyncMock):
        await orchestrator.start(run_initial_index=True)

        assert orchestrator._state == OrchestratorState.READY


@pytest.mark.asyncio
async def test_orchestrator_start_without_initialization(mock_settings):
    """Test that starting without initialization auto-initializes."""
    with patch('semantic_search.orchestrator.VectorStoreFactory'), \
         patch('semantic_search.orchestrator.EmbeddingProviderFactory'), \
         patch('semantic_search.orchestrator.TreeSitterChunker'), \
         patch('semantic_search.orchestrator.IndexingPipeline'), \
         patch('semantic_search.orchestrator.SearchPipeline'), \
         patch('semantic_search.orchestrator.FileWatcher'), \
         patch('semantic_search.orchestrator.IndexingScheduler'):

        orchestrator = SemanticSearchOrchestrator(settings=mock_settings)

        # Mock initialization to succeed
        async def mock_initialize():
            orchestrator._state = OrchestratorState.READY

        orchestrator.initialize = AsyncMock(side_effect=mock_initialize)

        await orchestrator.start(run_initial_index=False)

        assert orchestrator.initialize.called


@pytest.mark.asyncio
async def test_orchestrator_graceful_shutdown(orchestrator_with_mocks):
    """Test graceful shutdown of the orchestrator."""
    orchestrator = orchestrator_with_mocks

    # Mock scheduler and watcher
    orchestrator.scheduler = AsyncMock()
    orchestrator.scheduler.stop = AsyncMock()
    orchestrator.file_watcher = MagicMock()
    orchestrator.file_watcher.stop = MagicMock()
    orchestrator.search_pipeline = AsyncMock()
    orchestrator.search_pipeline.clear_cache = AsyncMock()

    # Add active task
    async def mock_task():
        await asyncio.sleep(0.1)

    task = asyncio.create_task(mock_task())
    orchestrator._active_tasks.append(task)

    await orchestrator.stop()

    assert orchestrator._state == OrchestratorState.STOPPED
    assert orchestrator.scheduler.stop.called
    assert orchestrator.file_watcher.stop.called


@pytest.mark.asyncio
async def test_orchestrator_shutdown_idempotent(orchestrator_with_mocks):
    """Test that shutdown can be called multiple times safely."""
    orchestrator = orchestrator_with_mocks
    orchestrator._state = OrchestratorState.STOPPED

    # Should not raise an error
    await orchestrator.stop()
    await orchestrator.stop()


# ============================================================================
# Indexing Tests
# ============================================================================


@pytest.mark.asyncio
async def test_run_indexing_success(orchestrator_with_mocks):
    """Test successful indexing run."""
    orchestrator = orchestrator_with_mocks

    # Mock pipeline
    orchestrator.indexing_pipeline = AsyncMock()
    orchestrator.indexing_pipeline.index_repository = AsyncMock(
        return_value=IndexingStats(
            files_processed=10,
            chunks_created=50,
            duration_seconds=5.0,
        )
    )
    orchestrator.indexing_pipeline.merkle_tree = MagicMock()
    orchestrator.indexing_pipeline.merkle_tree.to_dict = MagicMock(return_value={})

    with patch.object(orchestrator, '_persist_state', new_callable=AsyncMock):
        stats = await orchestrator._run_indexing()

        assert stats.files_processed == 10
        assert stats.chunks_created == 50
        assert orchestrator._status.indexed_files == 10
        assert orchestrator._status.total_chunks == 50
        assert orchestrator._state == OrchestratorState.READY


@pytest.mark.asyncio
async def test_run_indexing_with_errors(orchestrator_with_mocks):
    """Test indexing that encounters errors."""
    orchestrator = orchestrator_with_mocks

    # Mock pipeline with errors
    orchestrator.indexing_pipeline = AsyncMock()
    orchestrator.indexing_pipeline.index_repository = AsyncMock(
        return_value=IndexingStats(
            files_processed=10,
            chunks_created=45,
            errors=["file1.py: Parse error", "file2.py: Encoding error"],
            duration_seconds=5.0,
        )
    )
    orchestrator.indexing_pipeline.merkle_tree = MagicMock()
    orchestrator.indexing_pipeline.merkle_tree.to_dict = MagicMock(return_value={})

    with patch.object(orchestrator, '_persist_state', new_callable=AsyncMock):
        stats = await orchestrator._run_indexing()

        assert len(stats.errors) == 2
        assert len(orchestrator._status.errors) >= 2


@pytest.mark.asyncio
async def test_run_indexing_failure(orchestrator_with_mocks):
    """Test indexing failure."""
    orchestrator = orchestrator_with_mocks

    orchestrator.indexing_pipeline = AsyncMock()
    orchestrator.indexing_pipeline.index_repository = AsyncMock(
        side_effect=Exception("Indexing failed")
    )

    with pytest.raises(ComponentError):
        await orchestrator._run_indexing()

    assert orchestrator._state == OrchestratorState.ERROR


@pytest.mark.asyncio
async def test_reindex_triggers_scheduler(orchestrator_with_mocks):
    """Test that reindex triggers the scheduler."""
    orchestrator = orchestrator_with_mocks

    # Mock scheduler
    orchestrator.scheduler = AsyncMock()
    orchestrator.scheduler.trigger_now = AsyncMock()

    await orchestrator.reindex()

    assert orchestrator.scheduler.trigger_now.called


@pytest.mark.asyncio
async def test_reindex_without_scheduler(orchestrator_with_mocks):
    """Test reindex when scheduler is not available."""
    orchestrator = orchestrator_with_mocks
    orchestrator.scheduler = None

    # Mock pipeline
    orchestrator.indexing_pipeline = AsyncMock()
    orchestrator.indexing_pipeline.index_repository = AsyncMock(
        return_value=IndexingStats(files_processed=1, chunks_created=5)
    )
    orchestrator.indexing_pipeline.merkle_tree = MagicMock()
    orchestrator.indexing_pipeline.merkle_tree.to_dict = MagicMock(return_value={})

    with patch.object(orchestrator, '_persist_state', new_callable=AsyncMock):
        await orchestrator.reindex()

        # Should have called _run_indexing with force_reindex=True
        orchestrator.indexing_pipeline.index_repository.assert_called_once_with(
            force_reindex=True
        )


# ============================================================================
# Search Tests
# ============================================================================


@pytest.mark.asyncio
async def test_search_success(orchestrator_with_mocks):
    """Test successful search operation."""
    orchestrator = orchestrator_with_mocks

    # Mock search pipeline
    mock_results = [
        MagicMock(
            chunk=MagicMock(
                content="def hello_world():",
                file_path="test.py",
                start_line=1,
                end_line=2,
            ),
            score=0.95,
        )
    ]

    orchestrator.search_pipeline = AsyncMock()
    orchestrator.search_pipeline.search = AsyncMock(return_value=mock_results)

    results = await orchestrator.search("hello world", top_k=5)

    assert len(results) == 1
    orchestrator.search_pipeline.search.assert_called_once_with(
        query="hello world",
        top_k=5,
        filters=None,
    )


@pytest.mark.asyncio
async def test_search_with_filters(orchestrator_with_mocks):
    """Test search with metadata filters."""
    orchestrator = orchestrator_with_mocks

    orchestrator.search_pipeline = AsyncMock()
    orchestrator.search_pipeline.search = AsyncMock(return_value=[])

    filters = {"language": "python"}
    await orchestrator.search("function", top_k=10, filters=filters)

    orchestrator.search_pipeline.search.assert_called_once_with(
        query="function",
        top_k=10,
        filters=filters,
    )


@pytest.mark.asyncio
async def test_search_not_ready(orchestrator_with_mocks):
    """Test that search fails when orchestrator is not ready."""
    orchestrator = orchestrator_with_mocks
    orchestrator._state = OrchestratorState.STOPPED

    with pytest.raises(OrchestratorError):
        await orchestrator.search("test")


@pytest.mark.asyncio
async def test_search_pipeline_not_initialized(orchestrator_with_mocks):
    """Test that search fails when search pipeline is not initialized."""
    orchestrator = orchestrator_with_mocks
    orchestrator._state = OrchestratorState.READY
    orchestrator.search_pipeline = None

    with pytest.raises(OrchestratorError, match="Search pipeline not initialized"):
        await orchestrator.search("test")


# ============================================================================
# File Watching Tests
# ============================================================================


@pytest.mark.asyncio
async def test_on_file_change_deleted(orchestrator_with_mocks):
    """Test handling of deleted file event."""
    orchestrator = orchestrator_with_mocks

    event = FileChangeEvent(
        path=Path("test.py"),
        change_type=ChangeType.DELETED,
        timestamp=0.0,
    )

    await orchestrator._handle_file_change(event)

    # Should have deleted from vector store
    orchestrator.vector_store.delete_by_metadata.assert_called_once()


@pytest.mark.asyncio
async def test_on_file_change_modified(orchestrator_with_mocks):
    """Test handling of modified file event."""
    orchestrator = orchestrator_with_mocks

    # Mock scheduler
    orchestrator.scheduler = AsyncMock()
    orchestrator.scheduler.trigger_now = AsyncMock()

    event = FileChangeEvent(
        path=Path("test.py"),
        change_type=ChangeType.MODIFIED,
        timestamp=0.0,
    )

    await orchestrator._handle_file_change(event)

    # Should have triggered scheduler
    orchestrator.scheduler.trigger_now.assert_called_once()


@pytest.mark.asyncio
async def test_on_file_change_task_cleanup(orchestrator_with_mocks):
    """Test that file change tasks are properly cleaned up."""
    orchestrator = orchestrator_with_mocks

    event = FileChangeEvent(
        path=Path("test.py"),
        change_type=ChangeType.CREATED,
        timestamp=0.0,
    )

    # Mock scheduler
    orchestrator.scheduler = AsyncMock()
    orchestrator.scheduler.trigger_now = AsyncMock()

    await orchestrator._on_file_change(event)

    # Give task time to complete
    await asyncio.sleep(0.1)

    # Task should be cleaned up
    assert len(orchestrator._active_tasks) == 0


# ============================================================================
# Health Check Tests
# ============================================================================


@pytest.mark.asyncio
async def test_health_check_all_healthy(orchestrator_with_mocks):
    """Test health check when all components are healthy."""
    orchestrator = orchestrator_with_mocks

    # Mock components
    orchestrator.indexing_pipeline.merkle_tree = MagicMock()
    orchestrator.indexing_pipeline.merkle_tree.get_root_hash = MagicMock(
        return_value="abc123"
    )
    orchestrator.file_watcher = MagicMock()
    orchestrator.file_watcher.is_running = MagicMock(return_value=True)
    orchestrator.scheduler = MagicMock()
    orchestrator.scheduler.get_status = MagicMock(
        return_value={"running": True}
    )

    health = await orchestrator.health_check()

    assert health["status"] == "healthy"
    assert health["components"]["vector_store"]["status"] == "healthy"
    assert health["components"]["embeddings"]["status"] == "healthy"
    assert health["components"]["file_watcher"]["status"] == "healthy"
    assert orchestrator._status.vector_store_health == "ok"


@pytest.mark.asyncio
async def test_health_check_vector_store_error(orchestrator_with_mocks):
    """Test health check when vector store fails."""
    orchestrator = orchestrator_with_mocks

    # Mock vector store to fail
    orchestrator.vector_store.count = AsyncMock(
        side_effect=Exception("Connection lost")
    )

    health = await orchestrator.health_check()

    assert health["status"] == "unhealthy"
    assert health["components"]["vector_store"]["status"] == "unhealthy"
    assert orchestrator._status.vector_store_health == "error"


@pytest.mark.asyncio
async def test_health_check_embeddings_error(orchestrator_with_mocks):
    """Test health check when embeddings fail."""
    orchestrator = orchestrator_with_mocks

    # Mock embeddings to fail
    orchestrator.embeddings.get_dimension = MagicMock(
        side_effect=Exception("Model not loaded")
    )

    health = await orchestrator.health_check()

    assert health["status"] == "unhealthy"
    assert health["components"]["embeddings"]["status"] == "unhealthy"


# ============================================================================
# State Persistence Tests
# ============================================================================


@pytest.mark.asyncio
async def test_persist_state(orchestrator_with_mocks, temp_dir):
    """Test state persistence."""
    orchestrator = orchestrator_with_mocks
    orchestrator._state_file = temp_dir / "state.json"

    # Set some status
    orchestrator._status.indexed_files = 100
    orchestrator._status.total_chunks = 500

    # Mock merkle tree
    orchestrator.indexing_pipeline.merkle_tree = MagicMock()
    orchestrator.indexing_pipeline.merkle_tree.to_dict = MagicMock(
        return_value={"root": "abc123"}
    )

    await orchestrator._persist_state()

    # Verify file was created
    assert orchestrator._state_file.exists()

    # Verify contents
    with open(orchestrator._state_file, "r") as f:
        data = json.load(f)

    assert data["indexed_files"] == 100
    assert data["total_chunks"] == 500
    assert data["merkle_tree"]["root"] == "abc123"


@pytest.mark.asyncio
async def test_restore_state(orchestrator_with_mocks, temp_dir):
    """Test state restoration."""
    orchestrator = orchestrator_with_mocks
    orchestrator._state_file = temp_dir / "state.json"

    # Create state file
    state_data = {
        "indexed_files": 50,
        "total_chunks": 250,
        "last_index_time": "2024-01-01T12:00:00",
        "merkle_tree": {"root": "xyz789"},
    }

    with open(orchestrator._state_file, "w") as f:
        json.dump(state_data, f)

    # Mock merkle tree
    orchestrator.indexing_pipeline.merkle_tree = MagicMock()
    orchestrator.indexing_pipeline.merkle_tree.from_dict = MagicMock()

    await orchestrator._restore_state()

    assert orchestrator._status.indexed_files == 50
    assert orchestrator._status.total_chunks == 250
    assert orchestrator._status.last_index_time is not None
    orchestrator.indexing_pipeline.merkle_tree.from_dict.assert_called_once_with(
        {"root": "xyz789"}
    )


@pytest.mark.asyncio
async def test_restore_state_missing_file(orchestrator_with_mocks, temp_dir):
    """Test state restoration when file doesn't exist."""
    orchestrator = orchestrator_with_mocks
    orchestrator._state_file = temp_dir / "nonexistent.json"

    # Should not raise an error
    await orchestrator._restore_state()

    assert orchestrator._status.indexed_files == 0
    assert orchestrator._status.total_chunks == 0


# ============================================================================
# Status Tests
# ============================================================================


@pytest.mark.asyncio
async def test_get_status(orchestrator_with_mocks):
    """Test getting orchestrator status."""
    orchestrator = orchestrator_with_mocks

    # Mock components
    orchestrator.scheduler = MagicMock()
    orchestrator.scheduler.get_status = MagicMock(
        return_value={"running": True, "interval": 300}
    )
    orchestrator.search_pipeline = AsyncMock()
    orchestrator.search_pipeline.health_check = AsyncMock(
        return_value={"status": "healthy", "query_count": 10}
    )

    status = await orchestrator.get_status()

    assert status["state"] == OrchestratorState.READY.value
    assert status["indexed_files"] == 0
    assert status["total_chunks"] == 0
    assert "component_status" in status
    assert "scheduler" in status["component_status"]


# ============================================================================
# Task Management Tests
# ============================================================================


@pytest.mark.asyncio
async def test_wait_for_tasks_completion(orchestrator_with_mocks):
    """Test waiting for tasks to complete."""
    orchestrator = orchestrator_with_mocks

    # Add a task that completes quickly
    async def quick_task():
        await asyncio.sleep(0.1)

    task = asyncio.create_task(quick_task())
    orchestrator._active_tasks.append(task)

    await orchestrator._wait_for_tasks(timeout=5)

    assert len(orchestrator._active_tasks) == 0


@pytest.mark.asyncio
async def test_wait_for_tasks_timeout(orchestrator_with_mocks):
    """Test waiting for tasks with timeout."""
    orchestrator = orchestrator_with_mocks

    # Add a task that never completes
    async def infinite_task():
        await asyncio.sleep(float('inf'))

    task = asyncio.create_task(infinite_task())
    orchestrator._active_tasks.append(task)

    # Should timeout without raising
    await orchestrator._wait_for_tasks(timeout=0.5)

    # Clean up the task
    task.cancel()


# ============================================================================
# State Transition Tests
# ============================================================================


@pytest.mark.asyncio
async def test_state_transitions_during_lifecycle(orchestrator_with_mocks):
    """Test state transitions throughout orchestrator lifecycle."""
    orchestrator = orchestrator_with_mocks

    # Initial state
    assert orchestrator._state == OrchestratorState.READY

    # Transition to indexing
    await orchestrator._set_state(OrchestratorState.INDEXING)
    assert orchestrator._state == OrchestratorState.INDEXING

    # Back to ready
    await orchestrator._set_state(OrchestratorState.READY)
    assert orchestrator._state == OrchestratorState.READY

    # To stopping
    await orchestrator._set_state(OrchestratorState.STOPPING)
    assert orchestrator._state == OrchestratorState.STOPPING

    # To stopped
    await orchestrator._set_state(OrchestratorState.STOPPED)
    assert orchestrator._state == OrchestratorState.STOPPED


# ============================================================================
# Integration Tests
# ============================================================================


@pytest.mark.asyncio
async def test_full_lifecycle_integration(mock_settings):
    """Test complete orchestrator lifecycle from start to stop."""
    with patch('semantic_search.orchestrator.VectorStoreFactory') as mock_vs_factory, \
         patch('semantic_search.orchestrator.EmbeddingProviderFactory') as mock_emb_factory, \
         patch('semantic_search.orchestrator.TreeSitterChunker'), \
         patch('semantic_search.orchestrator.IndexingPipeline') as mock_pipeline_class, \
         patch('semantic_search.orchestrator.SearchPipeline'), \
         patch('semantic_search.orchestrator.FileWatcher'), \
         patch('semantic_search.orchestrator.IndexingScheduler') as mock_scheduler_class:

        # Setup vector store mock
        mock_vs = AsyncMock()
        mock_vs.count = AsyncMock(return_value=0)
        mock_vs.persist = AsyncMock()
        mock_vs_factory.create.return_value = mock_vs

        # Setup embeddings mock
        mock_emb = AsyncMock()
        mock_emb.get_dimension = MagicMock(return_value=1536)
        mock_emb_factory.create.return_value = mock_emb

        # Setup pipeline mock
        mock_pipeline = AsyncMock()
        mock_pipeline.index_repository = AsyncMock(
            return_value=IndexingStats(
                files_processed=1,
                chunks_created=5,
                duration_seconds=1.0,
            )
        )
        mock_pipeline.merkle_tree = MagicMock()
        mock_pipeline.merkle_tree.to_dict = MagicMock(return_value={})
        mock_pipeline_class.return_value = mock_pipeline

        # Setup scheduler mock
        mock_scheduler = AsyncMock()
        mock_scheduler.start = AsyncMock()
        mock_scheduler.stop = AsyncMock()
        mock_scheduler_class.return_value = mock_scheduler

        # Setup file watcher mock
        mock_watcher_instance = MagicMock()
        mock_watcher_instance.start = MagicMock()
        mock_watcher_instance.stop = MagicMock()

        with patch('semantic_search.orchestrator.FileWatcher') as mock_watcher_class:
            mock_watcher_class.return_value = mock_watcher_instance

            # Create orchestrator
            orchestrator = SemanticSearchOrchestrator(settings=mock_settings)

            # Initialize
            await orchestrator.initialize()
            assert orchestrator._state == OrchestratorState.READY

            # Start
            await orchestrator.start(run_initial_index=False)
            assert orchestrator._state == OrchestratorState.READY

            # Stop
            await orchestrator.stop()
            assert orchestrator._state == OrchestratorState.STOPPED

            # Verify cleanup
            assert mock_scheduler.stop.called
            assert mock_watcher_instance.stop.called


@pytest.mark.asyncio
async def test_error_recovery_after_indexing_failure(orchestrator_with_mocks):
    """Test that orchestrator can recover from indexing errors."""
    orchestrator = orchestrator_with_mocks

    # Mock pipeline to fail first time, succeed second time
    orchestrator.indexing_pipeline = AsyncMock()
    orchestrator.indexing_pipeline.index_repository = AsyncMock(
        side_effect=[
            Exception("First attempt failed"),
            IndexingStats(files_processed=1, chunks_created=5),
        ]
    )
    orchestrator.indexing_pipeline.merkle_tree = MagicMock()
    orchestrator.indexing_pipeline.merkle_tree.to_dict = MagicMock(return_value={})

    with patch.object(orchestrator, '_persist_state', new_callable=AsyncMock):
        # First attempt fails
        with pytest.raises(ComponentError):
            await orchestrator._run_indexing()

        assert orchestrator._state == OrchestratorState.ERROR

        # Reset state
        await orchestrator._set_state(OrchestratorState.READY)

        # Second attempt succeeds
        stats = await orchestrator._run_indexing()

        assert stats.files_processed == 1
        assert orchestrator._state == OrchestratorState.READY
