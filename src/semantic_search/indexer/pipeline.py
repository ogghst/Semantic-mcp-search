"""
Indexing Pipeline

Orchestrates the complete indexing pipeline including file discovery,
chunking, embedding generation, and storage with incremental updates,
batch processing, and comprehensive error handling.
"""

import asyncio
import hashlib
import json
import logging
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable, Set, Tuple
from concurrent.futures import ThreadPoolExecutor

from ..config import Settings
from ..processing.chunker import TreeSitterChunker, Chunk
from ..embeddings.base import EmbeddingGenerator
from ..storage.base import VectorStore
from .merkle import MerkleTree, MerkleTreeManager


logger = logging.getLogger(__name__)


@dataclass
class IndexingState:
    """Persistent indexing state for incremental updates."""

    last_indexed_time: str = ""
    merkle_root: str = ""
    indexed_files: Dict[str, str] = field(default_factory=dict)  # file_path -> content_hash
    total_chunks: int = 0
    last_updated: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "IndexingState":
        """Create from dictionary."""
        return cls(**data)

    def save(self, path: Path) -> None:
        """Save state to file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def load(cls, path: Path) -> Optional["IndexingState"]:
        """Load state from file."""
        if not path.exists():
            return None
        try:
            with open(path, "r") as f:
                data = json.load(f)
            return cls.from_dict(data)
        except (json.JSONDecodeError, IOError) as e:
            logger.warning(f"Failed to load indexing state from {path}: {e}")
            return None


@dataclass
class IndexingStats:
    """Statistics from an indexing run."""

    files_processed: int = 0
    files_skipped: int = 0
    files_added: int = 0
    files_modified: int = 0
    files_deleted: int = 0
    files_failed: int = 0
    chunks_created: int = 0
    chunks_reused: int = 0
    total_tokens: int = 0
    embeddings_generated: int = 0
    errors: List[str] = field(default_factory=list)
    duration_seconds: float = 0.0
    merkle_root: str = ""
    batch_count: int = 0

    def add_error(self, file_path: str, error: str) -> None:
        """Add an error with context."""
        self.errors.append(f"{file_path}: {error}")
        self.files_failed += 1

    def get_success_rate(self) -> float:
        """Calculate success rate."""
        total = self.files_processed + self.files_failed
        if total == 0:
            return 1.0
        return self.files_processed / total


class ProgressCallback:
    """Callback for tracking indexing progress."""

    def __init__(
        self,
        on_file_complete: Optional[Callable[[str, int], None]] = None,
        on_batch_complete: Optional[Callable[[int, int], None]] = None,
        on_error: Optional[Callable[[str, str], None]] = None
    ):
        """
        Initialize progress callbacks.

        Args:
            on_file_complete: Called when a file is processed (file_path, chunk_count)
            on_batch_complete: Called when a batch completes (batch_num, total_batches)
            on_error: Called when an error occurs (file_path, error_message)
        """
        self.on_file_complete = on_file_complete
        self.on_batch_complete = on_batch_complete
        self.on_error = on_error


class IndexingPipeline:
    """
    Complete indexing pipeline for building semantic search index.

    Pipeline stages:
    1. File discovery and filtering
    2. Content hashing and Merkle tree update
    3. Change detection (added, modified, deleted files)
    4. Batch processing of changed files
    5. Chunking with Tree-sitter
    6. Parallel embedding generation
    7. Vector storage with deduplication
    8. State persistence

    Features:
    - Incremental updates via Merkle tree diffing
    - Batch processing for efficiency
    - Parallel embedding generation
    - Comprehensive error handling
    - Progress tracking with callbacks
    """

    def __init__(
        self,
        settings: Settings,
        chunker: TreeSitterChunker,
        embeddings: EmbeddingGenerator,
        storage: VectorStore,
        state_file: Optional[Path] = None,
        batch_size: int = 50,
        max_workers: int = 4
    ):
        """
        Initialize the indexing pipeline.

        Args:
            settings: Configuration settings
            chunker: Tree-sitter based chunker
            embeddings: Embedding generator
            storage: Vector storage backend
            state_file: Path to persistent state file
            batch_size: Number of files to process per batch
            max_workers: Maximum number of parallel workers
        """
        self.settings = settings
        self.chunker = chunker
        self.embeddings = embeddings
        self.storage = storage
        self.batch_size = batch_size
        self.max_workers = max_workers

        # Initialize state
        self.state_file = state_file or Path(settings.vectorstore.path) / "indexing_state.json"
        self.state: Optional[IndexingState] = IndexingState.load(self.state_file)

        # Initialize Merkle tree manager
        merkle_state_file = Path(settings.vectorstore.path) / "merkle_tree.json"
        self.merkle_manager = MerkleTreeManager(merkle_state_file)

        # Load previous Merkle state
        if self.merkle_manager.load_state() is not None:
            logger.info("Loaded previous Merkle tree state")

        # Thread pool for parallel processing
        self.executor = ThreadPoolExecutor(max_workers=max_workers)

    async def index_repository(
        self,
        force_reindex: bool = False,
        progress_callback: Optional[ProgressCallback] = None
    ) -> IndexingStats:
        """
        Index the entire repository with incremental updates.

        Args:
            force_reindex: If True, reindex all files even if unchanged
            progress_callback: Optional callback for progress tracking

        Returns:
            IndexingStats with statistics about the indexing run
        """
        stats = IndexingStats()
        start_time = time.time()

        try:
            logger.info("Starting repository indexing...")
            if force_reindex:
                logger.info("Force reindex requested - all files will be reindexed")

            # Stage 1: Discover files
            logger.info("Stage 1: Discovering files...")
            files = await self._discover_files()
            logger.info(f"Found {len(files)} files to process")

            # Stage 2: Build Merkle tree and detect changes
            logger.info("Stage 2: Building Merkle tree and detecting changes...")
            added, modified, removed = await self._detect_changes(files, force_reindex)

            stats.files_added = len(added)
            stats.files_modified = len(modified)
            stats.files_deleted = len(removed)

            logger.info(f"Changes detected: {len(added)} added, {len(modified)} modified, {len(removed)} removed")

            # Stage 3: Handle deleted files
            if removed:
                logger.info(f"Stage 3: Removing {len(removed)} deleted files from vector store...")
                await self._remove_deleted_files(removed, stats)

            # Stage 4: Process added and modified files in batches
            files_to_process = added + modified
            if files_to_process:
                logger.info(f"Stage 4: Processing {len(files_to_process)} files in batches...")
                await self._process_files_batch(
                    files_to_process,
                    stats,
                    progress_callback
                )
            else:
                logger.info("No files to process - index is up to date")

            # Stage 5: Update state
            logger.info("Stage 5: Updating indexing state...")
            await self._update_state(files, stats)

            stats.duration_seconds = time.time() - start_time
            stats.files_processed = stats.files_added + stats.files_modified
            stats.files_skipped = len(files) - stats.files_processed

            logger.info(f"Indexing completed in {stats.duration_seconds:.2f}s")
            logger.info(f"Processed: {stats.files_processed}, Skipped: {stats.files_skipped}")
            logger.info(f"Chunks created: {stats.chunks_created}, reused: {stats.chunks_reused}")
            logger.info(f"Embeddings generated: {stats.embeddings_generated}")

        except Exception as e:
            logger.error(f"Pipeline error: {e}", exc_info=True)
            stats.add_error("pipeline", str(e))
            stats.duration_seconds = time.time() - start_time

        return stats

    async def _discover_files(self) -> List[Path]:
        """
        Discover all files matching inclusion patterns.

        Returns:
            List of file paths to process
        """
        import fnmatch

        repo_path = Path(self.settings.paths.codebase_path)
        include_patterns = self.settings.indexing.supported_extensions
        ignore_patterns = self.settings.paths.ignore_patterns
        max_size = self.settings.indexing.max_file_size

        all_files = []
        seen = set()  # Avoid duplicates

        try:
            for root, dirs, files in repo_path.walk():
                # Filter out excluded directories
                dirs[:] = [
                    d for d in dirs
                    if not any(
                        fnmatch.fnmatch(str(root / d), pat)
                        for pat in ignore_patterns
                    ) and not (self.settings.indexing.skip_hidden and d.startswith("."))
                ]

                for file in files:
                    # Skip hidden files if configured
                    if self.settings.indexing.skip_hidden and file.startswith("."):
                        continue

                    file_path = root / file

                    # Skip if already seen (handle symlinks)
                    try:
                        canonical = file_path.resolve()
                        if canonical in seen:
                            continue
                        seen.add(canonical)
                    except OSError:
                        continue

                    # Check file extension
                    if file_path.suffix.lower() not in include_patterns:
                        continue

                    # Check file size
                    try:
                        if file_path.stat().st_size > max_size:
                            logger.debug(f"Skipping {file_path}: exceeds max file size")
                            continue
                    except OSError as e:
                        logger.debug(f"Skipping {file_path}: {e}")
                        continue

                    # Check exclusion patterns
                    rel_path = file_path.relative_to(repo_path)
                    if any(
                        fnmatch.fnmatch(str(rel_path), pat)
                        for pat in ignore_patterns
                    ):
                        continue

                    all_files.append(file_path)

        except Exception as e:
            logger.error(f"Error during file discovery: {e}", exc_info=True)

        return sorted(all_files)

    async def _detect_changes(
        self,
        files: List[Path],
        force_reindex: bool
    ) -> Tuple[List[Path], List[Path], List[Path]]:
        """
        Detect added, modified, and removed files using Merkle tree.

        Args:
            files: Current list of files
            force_reindex: If True, treat all files as changed

        Returns:
            Tuple of (added_files, modified_files, removed_files)
        """
        if force_reindex or not self.state:
            # All files are new/modified
            return files, [], []

        # Get changes from Merkle manager
        added, modified, removed = self.merkle_manager.get_changes(files)

        return added, modified, removed

    async def _remove_deleted_files(
        self,
        removed_files: List[Path],
        stats: IndexingStats
    ) -> None:
        """
        Remove deleted files from vector store.

        Args:
            removed_files: List of removed file paths
            stats: Stats object to update
        """
        for file_path in removed_files:
            try:
                # Convert to relative path for metadata query
                rel_path = str(file_path.relative_to(Path(self.settings.paths.codebase_path)))

                # Delete from vector store
                await self.storage.delete_by_metadata({"file_path": rel_path})

                logger.debug(f"Removed deleted file: {rel_path}")

            except Exception as e:
                logger.warning(f"Failed to remove {file_path} from vector store: {e}")
                stats.add_error(str(file_path), f"Failed to remove: {e}")

    async def _process_files_batch(
        self,
        files: List[Path],
        stats: IndexingStats,
        progress_callback: Optional[ProgressCallback] = None
    ) -> None:
        """
        Process files in batches with parallel embedding generation.

        Args:
            files: List of files to process
            stats: Stats object to update
            progress_callback: Optional progress callback
        """
        total_batches = (len(files) + self.batch_size - 1) // self.batch_size
        stats.batch_count = total_batches

        for batch_num in range(total_batches):
            start_idx = batch_num * self.batch_size
            end_idx = min(start_idx + self.batch_size, len(files))
            batch_files = files[start_idx:end_idx]

            logger.info(f"Processing batch {batch_num + 1}/{total_batches} ({len(batch_files)} files)")

            # Process batch with error handling
            for file_path in batch_files:
                try:
                    await self._process_file(file_path, stats)

                    # Callback
                    if progress_callback and progress_callback.on_file_complete:
                        chunk_count = stats.chunks_created
                        progress_callback.on_file_complete(str(file_path), chunk_count)

                except Exception as e:
                    logger.error(f"Failed to process {file_path}: {e}", exc_info=True)
                    stats.add_error(str(file_path), str(e))

                    if progress_callback and progress_callback.on_error:
                        progress_callback.on_error(str(file_path), str(e))

                    # Continue with next file

            # Batch complete callback
            if progress_callback and progress_callback.on_batch_complete:
                progress_callback.on_batch_complete(batch_num + 1, total_batches)

            logger.info(f"Batch {batch_num + 1}/{total_batches} complete")

        # Persist storage after all batches
        try:
            await self.storage.persist()
            logger.info("Vector store persisted successfully")
        except Exception as e:
            logger.error(f"Failed to persist vector store: {e}", exc_info=True)
            stats.add_error("storage", f"Failed to persist: {e}")

    async def _process_file(self, file_path: Path, stats: IndexingStats) -> None:
        """
        Process a single file: chunk, embed, and store with deduplication.

        Args:
            file_path: Path to the file
            stats: Stats object to update
        """
        # Read file content
        try:
            content = file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            raise IOError(f"Failed to read file: {e}")

        rel_path = file_path.relative_to(Path(self.settings.paths.codebase_path))

        # Delete existing chunks for this file
        try:
            await self.storage.delete_by_metadata({"file_path": str(rel_path)})
        except Exception as e:
            logger.warning(f"Failed to delete old chunks for {file_path}: {e}")

        # Chunk the file using Tree-sitter
        try:
            chunks = self.chunker.chunk_file(
                file_path,
                content,
                chunk_size=self.settings.indexing.chunk_size,
                overlap=self.settings.indexing.chunk_overlap
            )
        except Exception as e:
            raise RuntimeError(f"Chunking failed: {e}")

        if not chunks:
            logger.warning(f"No chunks generated for {file_path}")
            return

        # Process chunks with deduplication
        chunks_to_embed = []
        chunk_embeddings = []

        for chunk in chunks:
            # Compute content hash for deduplication
            chunk_hash = hashlib.sha256(chunk.content.encode()).hexdigest()

            # Check if chunk already exists in vector store
            try:
                existing = await self.storage.get(f"chunk:{chunk_hash}")
                if existing:
                    # Reuse existing embedding
                    stats.chunks_reused += 1
                    chunk_embeddings.append((chunk, existing))
                    continue
            except Exception:
                pass  # Not found or error, will generate new embedding

            chunks_to_embed.append(chunk)

        # Generate embeddings for new chunks in batch
        if chunks_to_embed:
            try:
                chunk_texts = [chunk.content for chunk in chunks_to_embed]
                embeddings_list = await self.embeddings.embed_batch(chunk_texts)

                stats.embeddings_generated += len(embeddings_list)

                # Pair chunks with embeddings
                for chunk, embedding in zip(chunks_to_embed, embeddings_list):
                    chunk_embeddings.append((chunk, embedding))

            except Exception as e:
                raise RuntimeError(f"Embedding generation failed: {e}")

        # Store all chunks
        for chunk, embedding in chunk_embeddings:
            chunk_hash = hashlib.sha256(chunk.content.encode()).hexdigest()

            try:
                await self.storage.add(
                    id=f"chunk:{chunk_hash}",
                    embedding=embedding,
                    metadata={
                        "file_path": str(rel_path),
                        "start_line": chunk.start_line,
                        "end_line": chunk.end_line,
                        "node_type": chunk.node_type,
                        "language": chunk.metadata.get("language", "unknown"),
                        "hash": chunk_hash,
                    },
                    content=chunk.content
                )
                stats.chunks_created += 1

            except Exception as e:
                logger.error(f"Failed to store chunk from {file_path}: {e}")
                raise

    async def _update_state(self, files: List[Path], stats: IndexingStats) -> None:
        """
        Update persistent indexing state.

        Args:
            files: List of all indexed files
            stats: Stats from indexing run
        """
        try:
            # Create or update state
            if not self.state:
                self.state = IndexingState()

            # Update timestamps
            now = datetime.utcnow().isoformat()
            self.state.last_indexed_time = now
            self.state.last_updated = now
            self.state.total_chunks = stats.chunks_created

            # Update Merkle root
            if self.merkle_manager.current_tree:
                self.state.merkle_root = self.merkle_manager.current_tree.get_root_hash() or ""

            # Update indexed files map
            file_hashes = {}
            for file_path in files:
                try:
                    content = file_path.read_text(encoding="utf-8")
                    content_hash = MerkleTree.hash_content(content)
                    rel_path = str(file_path.relative_to(Path(self.settings.paths.codebase_path)))
                    file_hashes[rel_path] = content_hash
                except Exception:
                    pass

            self.state.indexed_files = file_hashes

            # Save state
            self.state.save(self.state_file)
            logger.info(f"Indexing state saved to {self.state_file}")

        except Exception as e:
            logger.error(f"Failed to update indexing state: {e}", exc_info=True)

    async def get_status(self) -> Dict[str, Any]:
        """
        Get current indexing status.

        Returns:
            Dictionary with status information
        """
        status = {
            "state_loaded": self.state is not None,
            "last_indexed": self.state.last_indexed_time if self.state else None,
            "total_chunks": self.state.total_chunks if self.state else 0,
            "merkle_root": self.state.merkle_root if self.state else None,
            "indexed_files": len(self.state.indexed_files) if self.state else 0,
        }

        # Get vector store count
        try:
            status["vector_count"] = await self.storage.count()
        except Exception:
            status["vector_count"] = 0

        return status

    async def clear_index(self) -> None:
        """
        Clear all indexed data and reset state.

        This removes all vectors from storage and resets the indexing state.
        """
        logger.info("Clearing index...")

        # Clear vector store
        try:
            await self.storage.clear()
            logger.info("Vector store cleared")
        except Exception as e:
            logger.error(f"Failed to clear vector store: {e}", exc_info=True)
            raise

        # Clear state
        self.state = None
        if self.state_file.exists():
            self.state_file.unlink()
            logger.info("Indexing state cleared")

        # Clear Merkle tree
        self.merkle_manager.current_tree = None
        merkle_state_file = Path(self.settings.vectorstore.path) / "merkle_tree.json"
        if merkle_state_file.exists():
            merkle_state_file.unlink()
            logger.info("Merkle tree state cleared")

        logger.info("Index cleared successfully")

    def shutdown(self) -> None:
        """
        Shutdown the pipeline and cleanup resources.
        """
        logger.info("Shutting down indexing pipeline...")
        if self.executor:
            self.executor.shutdown(wait=True)
        logger.info("Pipeline shutdown complete")
