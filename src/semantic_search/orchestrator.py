"""
Semantic Search Orchestrator

Main orchestrator that manages the lifecycle of all components in the
semantic search system including indexing, search, file watching, and scheduling.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable
import json

from .config import Settings
from .indexer.pipeline import IndexingPipeline, IndexingStats
from .indexer.watcher import FileWatcher, FileChangeEvent, ChangeType
from .indexer.scheduler import IndexingScheduler
from .searcher import SearchPipeline
from .processing.chunker import TreeSitterChunker
from .embeddings.base import EmbeddingGenerator
from .embeddings.factory import EmbeddingProviderFactory
from .storage.base import VectorStore
from .storage.factory import VectorStoreFactory


logger = logging.getLogger(__name__)


class OrchestratorState(Enum):
    """Orchestrator lifecycle states."""
    UNINITIALIZED = "uninitialized"
    INITIALIZING = "initializing"
    READY = "ready"
    INDEXING = "indexing"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"


@dataclass
class OrchestratorStatus:
    """Current status of the orchestrator."""
    state: OrchestratorState = OrchestratorState.UNINITIALIZED
    message: str = ""
    progress: float = 0.0
    current_file: Optional[str] = None
    indexed_files: int = 0
    total_chunks: int = 0
    vector_store_health: str = "unknown"
    last_index_time: Optional[datetime] = None
    errors: List[str] = field(default_factory=list)
    component_status: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "state": self.state.value,
            "message": self.message,
            "progress": self.progress,
            "current_file": self.current_file,
            "indexed_files": self.indexed_files,
            "total_chunks": self.total_chunks,
            "vector_store_health": self.vector_store_health,
            "last_index_time": self.last_index_time.isoformat() if self.last_index_time else None,
            "errors": self.errors,
            "component_status": self.component_status,
        }


class OrchestratorError(Exception):
    """Base exception for orchestrator errors."""
    pass


class InitializationError(OrchestratorError):
    """Raised when initialization fails."""
    pass


class ComponentError(OrchestratorError):
    """Raised when a component fails."""
    pass


class SemanticSearchOrchestrator:
    """
    Main orchestrator for the semantic search system.

    Manages the complete lifecycle of all components:
    - Configuration loading and validation
    - Component initialization (vector store, embeddings, chunker)
    - Indexing pipeline orchestration
    - File watching for changes
    - Scheduled reindexing
    - Search pipeline management
    - Graceful shutdown and state persistence

    The orchestrator follows this startup sequence:
    1. Load and validate configuration
    2. Initialize vector store
    3. Initialize embedding provider
    4. Restore indexing state (Merkle tree)
    5. Initialize chunker and pipelines
    6. Start file watcher and scheduler
    7. Run initial indexing if needed

    Shutdown sequence:
    1. Stop accepting new tasks
    2. Wait for active indexing to complete
    3. Stop file watcher and scheduler
    4. Persist state (Merkle tree)
    5. Close connections (vector store)
    """

    def __init__(self, settings: Optional[Settings] = None):
        """
        Initialize the orchestrator.

        Args:
            settings: Configuration settings. If None, loads from environment.
        """
        # Load settings
        self.settings = settings or Settings()

        # State management
        self._state = OrchestratorState.UNINITIALIZED
        self._status = OrchestratorStatus()
        self._state_lock = asyncio.Lock()
        self._shutdown_event = asyncio.Event()

        # Components (initialized during startup)
        self.vector_store: Optional[VectorStore] = None
        self.embeddings: Optional[EmbeddingGenerator] = None
        self.chunker: Optional[TreeSitterChunker] = None
        self.indexing_pipeline: Optional[IndexingPipeline] = None
        self.search_pipeline: Optional[SearchPipeline] = None
        self.file_watcher: Optional[FileWatcher] = None
        self.scheduler: Optional[IndexingScheduler] = None

        # Task management
        self._active_tasks: List[asyncio.Task] = []
        self._task_lock = asyncio.Lock()

        # State persistence
        self._state_file = self.settings.paths.temp_dir / "orchestrator_state.json"

        # Health check callbacks
        self._health_callbacks: List[Callable] = []

        logger.info("Orchestrator created (state: UNINITIALIZED)")

    async def initialize(self) -> None:
        """
        Initialize all components.

        Raises:
            InitializationError: If initialization fails
        """
        async with self._state_lock:
            if self._state != OrchestratorState.UNINITIALIZED:
                raise InitializationError(
                    f"Cannot initialize: current state is {self._state.value}"
                )

            await self._set_state(OrchestratorState.INITIALIZING)

        try:
            logger.info("Starting initialization...")

            # Stage 1: Initialize vector store
            await self._init_vector_store()

            # Stage 2: Initialize embedding provider
            await self._init_embeddings()

            # Stage 3: Initialize chunker
            await self._init_chunker()

            # Stage 4: Initialize indexing pipeline
            await self._init_indexing_pipeline()

            # Stage 5: Initialize search pipeline
            await self._init_search_pipeline()

            # Stage 6: Restore state
            await self._restore_state()

            # Stage 7: Start background services
            await self._start_background_services()

            await self._set_state(OrchestratorState.READY)
            self._status.message = "System ready"

            logger.info("Initialization complete")

        except Exception as e:
            logger.error(f"Initialization failed: {e}", exc_info=True)
            await self._set_state(OrchestratorState.ERROR)
            self._status.errors.append(f"Initialization failed: {str(e)}")
            raise InitializationError(f"Failed to initialize: {e}") from e

    async def _init_vector_store(self) -> None:
        """Initialize the vector store."""
        logger.info("Initializing vector store...")

        try:
            self.vector_store = VectorStoreFactory.create(
                self.settings.vectorstore
            )

            # Test connection
            count = await self.vector_store.count()
            logger.info(f"Vector store initialized (documents: {count})")

            self._status.component_status["vector_store"] = {
                "status": "healthy",
                "type": self.settings.vectorstore.type,
                "document_count": count,
            }

        except Exception as e:
            logger.error(f"Vector store initialization failed: {e}")
            self._status.component_status["vector_store"] = {
                "status": "unhealthy",
                "error": str(e),
            }
            raise

    async def _init_embeddings(self) -> None:
        """Initialize the embedding provider."""
        logger.info("Initializing embedding provider...")

        try:
            self.embeddings = EmbeddingProviderFactory.create(
                self.settings.embeddings
            )

            dimension = self.embeddings.get_dimension()
            logger.info(
                f"Embedding provider initialized "
                f"(provider: {self.settings.embeddings.provider}, "
                f"model: {self.settings.embeddings.model}, "
                f"dimension: {dimension})"
            )

            self._status.component_status["embeddings"] = {
                "status": "healthy",
                "provider": self.settings.embeddings.provider,
                "model": self.settings.embeddings.model,
                "dimension": dimension,
            }

        except Exception as e:
            logger.error(f"Embedding provider initialization failed: {e}")
            self._status.component_status["embeddings"] = {
                "status": "unhealthy",
                "error": str(e),
            }
            raise

    async def _init_chunker(self) -> None:
        """Initialize the chunker."""
        logger.info("Initializing chunker...")

        try:
            self.chunker = TreeSitterChunker()
            logger.info("Chunker initialized")

            self._status.component_status["chunker"] = {
                "status": "healthy",
            }

        except Exception as e:
            logger.error(f"Chunker initialization failed: {e}")
            self._status.component_status["chunker"] = {
                "status": "unhealthy",
                "error": str(e),
            }
            raise

    async def _init_indexing_pipeline(self) -> None:
        """Initialize the indexing pipeline."""
        logger.info("Initializing indexing pipeline...")

        try:
            self.indexing_pipeline = IndexingPipeline(
                settings=self.settings,
                chunker=self.chunker,
                embeddings=self.embeddings,
                storage=self.vector_store,
            )

            logger.info("Indexing pipeline initialized")

            self._status.component_status["indexing_pipeline"] = {
                "status": "healthy",
            }

        except Exception as e:
            logger.error(f"Indexing pipeline initialization failed: {e}")
            self._status.component_status["indexing_pipeline"] = {
                "status": "unhealthy",
                "error": str(e),
            }
            raise

    async def _init_search_pipeline(self) -> None:
        """Initialize the search pipeline."""
        logger.info("Initializing search pipeline...")

        try:
            self.search_pipeline = SearchPipeline(
                embedding_generator=self.embeddings,
                vector_store=self.vector_store,
                cache_size=self.settings.performance.cache_size,
                min_score=self.settings.performance.search_threshold,
            )

            logger.info("Search pipeline initialized")

            self._status.component_status["search_pipeline"] = {
                "status": "healthy",
            }

        except Exception as e:
            logger.error(f"Search pipeline initialization failed: {e}")
            self._status.component_status["search_pipeline"] = {
                "status": "unhealthy",
                "error": str(e),
            }
            raise

    async def _restore_state(self) -> None:
        """Restore persisted state (Merkle tree, stats)."""
        logger.info("Restoring state...")

        try:
            # Load state file if exists
            if self._state_file.exists():
                with open(self._state_file, "r") as f:
                    state_data = json.load(f)

                # Restore Merkle tree state
                if "merkle_tree" in state_data and self.indexing_pipeline:
                    self.indexing_pipeline.merkle_tree.from_dict(
                        state_data["merkle_tree"]
                    )

                # Restore stats
                self._status.indexed_files = state_data.get("indexed_files", 0)
                self._status.total_chunks = state_data.get("total_chunks", 0)

                if "last_index_time" in state_data:
                    self._status.last_index_time = datetime.fromisoformat(
                        state_data["last_index_time"]
                    )

                logger.info("State restored successfully")

        except Exception as e:
            logger.warning(f"State restoration failed (will start fresh): {e}")

    async def _start_background_services(self) -> None:
        """Start file watcher and scheduler."""
        logger.info("Starting background services...")

        try:
            # Start file watcher
            repo_path = Path(self.settings.paths.codebase_path)
            self.file_watcher = FileWatcher(
                watch_path=repo_path,
                callback=self._on_file_change,
                recursive=self.settings.indexer.recursive,
            )
            self.file_watcher.start()
            logger.info("File watcher started")

            # Start scheduler
            self.scheduler = IndexingScheduler(
                pipeline=self.indexing_pipeline,
                interval_seconds=300,  # 5 minutes
            )
            await self.scheduler.start()
            logger.info("Scheduler started")

            self._status.component_status["file_watcher"] = {
                "status": "healthy",
                "running": True,
            }
            self._status.component_status["scheduler"] = {
                "status": "healthy",
                "running": True,
            }

        except Exception as e:
            logger.error(f"Background services failed to start: {e}")
            raise

    async def start(self, run_initial_index: bool = True) -> None:
        """
        Start the orchestrator.

        Args:
            run_initial_index: Whether to run initial indexing if needed

        Raises:
            InitializationError: If not initialized
            OrchestratorError: If start fails
        """
        if self._state == OrchestratorState.UNINITIALIZED:
            await self.initialize()

        if self._state != OrchestratorState.READY:
            raise OrchestratorError(
                f"Cannot start: current state is {self._state.value}"
            )

        logger.info("Starting orchestrator...")

        try:
            # Run initial indexing if needed
            if run_initial_index:
                await self._run_initial_index()

            logger.info("Orchestrator started successfully")

        except Exception as e:
            logger.error(f"Failed to start: {e}", exc_info=True)
            await self._set_state(OrchestratorState.ERROR)
            raise OrchestratorError(f"Failed to start: {e}") from e

    async def _run_initial_index(self) -> None:
        """Run initial indexing if the repository is not indexed."""
        logger.info("Checking if initial indexing is needed...")

        try:
            # Check if vector store is empty
            count = await self.vector_store.count()

            if count == 0:
                logger.info("Vector store is empty, running initial indexing...")
                await self._run_indexing()
            else:
                logger.info(f"Vector store has {count} documents, skipping initial index")

        except Exception as e:
            logger.warning(f"Initial indexing check failed: {e}")

    async def _run_indexing(self, force_reindex: bool = False) -> IndexingStats:
        """
        Run the indexing pipeline.

        Args:
            force_reindex: Whether to force reindex all files

        Returns:
            IndexingStats with indexing results
        """
        async with self._state_lock:
            if self._state not in [OrchestratorState.READY, OrchestratorState.INDEXING]:
                raise OrchestratorError(
                    f"Cannot run indexing: current state is {self._state.value}"
                )

            await self._set_state(OrchestratorState.INDEXING)

        logger.info("Starting indexing pipeline...")

        try:
            # Run indexing
            stats = await self.indexing_pipeline.index_repository(
                force_reindex=force_reindex
            )

            # Update status
            self._status.indexed_files = stats.files_processed
            self._status.total_chunks = stats.chunks_created
            self._status.last_index_time = datetime.now()
            self._status.progress = 100.0
            self._status.current_file = None

            if stats.errors:
                self._status.errors.extend(stats.errors)
                logger.warning(f"Indexing completed with {len(stats.errors)} errors")
            else:
                logger.info(
                    f"Indexing completed: "
                    f"{stats.files_processed} files, "
                    f"{stats.chunks_created} chunks, "
                    f"{stats.duration_seconds:.2f}s"
                )

            await self._set_state(OrchestratorState.READY)
            await self._persist_state()

            return stats

        except Exception as e:
            logger.error(f"Indexing failed: {e}", exc_info=True)
            await self._set_state(OrchestratorState.ERROR)
            self._status.errors.append(f"Indexing failed: {str(e)}")
            raise ComponentError(f"Indexing failed: {e}") from e

    async def search(self, query: str, top_k: int = 10, filters: Optional[Dict[str, Any]] = None):
        """
        Perform semantic search.

        Args:
            query: Search query
            top_k: Number of results to return
            filters: Optional metadata filters

        Returns:
            List of search results

        Raises:
            OrchestratorError: If search cannot be performed
        """
        if self._state not in [OrchestratorState.READY, OrchestratorState.INDEXING]:
            raise OrchestratorError(
                f"Cannot search: current state is {self._state.value}"
            )

        if not self.search_pipeline:
            raise OrchestratorError("Search pipeline not initialized")

        logger.debug(f"Searching: query='{query}', top_k={top_k}")

        try:
            results = await self.search_pipeline.search(
                query=query,
                top_k=top_k,
                filters=filters,
            )

            logger.debug(f"Search returned {len(results)} results")
            return results

        except Exception as e:
            logger.error(f"Search failed: {e}", exc_info=True)
            raise OrchestratorError(f"Search failed: {e}") from e

    async def reindex(self, path: Optional[str] = None) -> None:
        """
        Trigger a reindexing operation.

        Args:
            path: Optional path to reindex. If None, reindexes entire repository.
        """
        logger.info(f"Reindexing requested (path: {path or 'full repository'})")

        # Trigger immediate indexing
        if self.scheduler:
            await self.scheduler.trigger_now()
        else:
            await self._run_indexing(force_reindex=True)

    async def _on_file_change(self, event: FileChangeEvent) -> None:
        """
        Handle file change events from the watcher.

        Args:
            event: File change event
        """
        logger.debug(
            f"File change detected: {event.path} ({event.change_type.value})"
        )

        # Schedule indexing task
        task = asyncio.create_task(self._handle_file_change(event))

        async with self._task_lock:
            self._active_tasks.append(task)

        # Clean up completed tasks
        task.add_done_callback(lambda t: self._remove_task(t))

    async def _handle_file_change(self, event: FileChangeEvent) -> None:
        """Handle a single file change event."""
        try:
            if event.change_type == ChangeType.DELETED:
                # Remove from vector store
                await self.vector_store.delete_by_metadata({
                    "file_path": str(event.path)
                })
                logger.debug(f"Removed deleted file: {event.path}")

            else:
                # Schedule incremental indexing
                # For now, just trigger full indexing
                # TODO: Implement incremental indexing for single file
                if self.scheduler:
                    await self.scheduler.trigger_now()

        except Exception as e:
            logger.error(f"Failed to handle file change {event.path}: {e}")

    def _remove_task(self, task: asyncio.Task) -> None:
        """Remove a completed task from active tasks."""
        # Schedule in next event loop iteration to avoid deadlock
        asyncio.create_task(self._remove_task_async(task))

    async def _remove_task_async(self, task: asyncio.Task) -> None:
        """Async version of _remove_task."""
        async with self._task_lock:
            if task in self._active_tasks:
                self._active_tasks.remove(task)

    async def get_status(self) -> Dict[str, Any]:
        """
        Get current orchestrator status.

        Returns:
            Status dictionary
        """
        async with self._state_lock:
            # Update component statuses
            if self.scheduler:
                self._status.component_status["scheduler"] = self.scheduler.get_status()

            if self.search_pipeline:
                self._status.component_status["search_pipeline"] = (
                    await self.search_pipeline.health_check()
                )

            return self._status.to_dict()

    async def health_check(self) -> Dict[str, Any]:
        """
        Perform comprehensive health check.

        Returns:
            Health status dictionary
        """
        health = {
            "status": "healthy",
            "components": {},
        }

        # Check vector store
        try:
            count = await self.vector_store.count()
            health["components"]["vector_store"] = {
                "status": "healthy",
                "document_count": count,
            }
            self._status.vector_store_health = "ok"
        except Exception as e:
            health["status"] = "unhealthy"
            health["components"]["vector_store"] = {
                "status": "unhealthy",
                "error": str(e),
            }
            self._status.vector_store_health = "error"

        # Check embeddings
        try:
            dimension = self.embeddings.get_dimension()
            health["components"]["embeddings"] = {
                "status": "healthy",
                "dimension": dimension,
            }
        except Exception as e:
            health["status"] = "unhealthy"
            health["components"]["embeddings"] = {
                "status": "unhealthy",
                "error": str(e),
            }

        # Check indexing pipeline
        if self.indexing_pipeline and self.indexing_pipeline.merkle_tree:
            health["components"]["merkle_tree"] = {
                "status": "healthy",
                "root_hash": self.indexing_pipeline.merkle_tree.get_root_hash(),
            }

        # Check file watcher
        if self.file_watcher:
            health["components"]["file_watcher"] = {
                "status": "healthy" if self.file_watcher.is_running() else "stopped",
                "running": self.file_watcher.is_running(),
            }

        # Check scheduler
        if self.scheduler:
            health["components"]["scheduler"] = self.scheduler.get_status()

        return health

    async def _persist_state(self) -> None:
        """Persist orchestrator state to disk."""
        try:
            state_data = {
                "indexed_files": self._status.indexed_files,
                "total_chunks": self._status.total_chunks,
                "last_index_time": (
                    self._status.last_index_time.isoformat()
                    if self._status.last_index_time
                    else None
                ),
            }

            # Persist Merkle tree state
            if self.indexing_pipeline and self.indexing_pipeline.merkle_tree:
                state_data["merkle_tree"] = (
                    self.indexing_pipeline.merkle_tree.to_dict()
                )

            # Write to file
            self._state_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self._state_file, "w") as f:
                json.dump(state_data, f, indent=2)

            logger.debug("State persisted successfully")

        except Exception as e:
            logger.error(f"Failed to persist state: {e}")

    async def _set_state(self, new_state: OrchestratorState) -> None:
        """Set the orchestrator state."""
        old_state = self._state
        self._state = new_state
        self._status.state = new_state

        logger.debug(f"State transition: {old_state.value} -> {new_state.value}")

    async def stop(self) -> None:
        """
        Stop the orchestrator gracefully.

        Shutdown sequence:
        1. Stop accepting new tasks
        2. Wait for active tasks to complete
        3. Stop file watcher and scheduler
        4. Persist state
        5. Close connections
        """
        async with self._state_lock:
            if self._state in [OrchestratorState.STOPPED, OrchestratorState.STOPPING]:
                logger.info("Already stopped or stopping")
                return

            await self._set_state(OrchestratorState.STOPPING)

        logger.info("Stopping orchestrator...")

        try:
            # Signal shutdown
            self._shutdown_event.set()

            # Stop accepting new tasks
            logger.info("Stopping background services...")

            # Stop scheduler
            if self.scheduler:
                try:
                    await self.scheduler.stop()
                    logger.info("Scheduler stopped")
                except Exception as e:
                    logger.error(f"Failed to stop scheduler: {e}")

            # Stop file watcher
            if self.file_watcher:
                try:
                    self.file_watcher.stop()
                    logger.info("File watcher stopped")
                except Exception as e:
                    logger.error(f"Failed to stop file watcher: {e}")

            # Wait for active tasks to complete
            logger.info("Waiting for active tasks to complete...")
            await self._wait_for_tasks(timeout=30)

            # Persist state
            logger.info("Persisting state...")
            await self._persist_state()

            # Close vector store connection
            if self.vector_store:
                try:
                    await self.vector_store.persist()
                    logger.info("Vector store persisted")
                except Exception as e:
                    logger.error(f"Failed to persist vector store: {e}")

            # Clear search cache
            if self.search_pipeline:
                try:
                    await self.search_pipeline.clear_cache()
                    logger.info("Search cache cleared")
                except Exception as e:
                    logger.error(f"Failed to clear cache: {e}")

            await self._set_state(OrchestratorState.STOPPED)
            self._status.message = "Orchestrator stopped"

            logger.info("Orchestrator stopped successfully")

        except Exception as e:
            logger.error(f"Error during shutdown: {e}", exc_info=True)
            await self._set_state(OrchestratorState.ERROR)
            raise

    async def _wait_for_tasks(self, timeout: float = 30) -> None:
        """
        Wait for all active tasks to complete.

        Args:
            timeout: Maximum time to wait in seconds
        """
        start_time = asyncio.get_event_loop().time()

        while True:
            async with self._task_lock:
                active_count = len(self._active_tasks)

            if active_count == 0:
                logger.info("All tasks completed")
                break

            elapsed = asyncio.get_event_loop().time() - start_time
            if elapsed >= timeout:
                logger.warning(
                    f"Timeout waiting for tasks ({active_count} still active)"
                )
                break

            logger.debug(f"Waiting for {active_count} active tasks...")
            await asyncio.sleep(0.5)

    async def shutdown(self) -> None:
        """
        Shutdown the orchestrator completely.

        This is an alias for stop() for backward compatibility.
        """
        await self.stop()

    def __del__(self):
        """Destructor to ensure cleanup."""
        if self._state not in [OrchestratorState.STOPPED, OrchestratorState.UNINITIALIZED]:
            logger.warning(
                "Orchestrator was not properly stopped. "
                "Ensure await orchestrator.stop() is called."
            )
