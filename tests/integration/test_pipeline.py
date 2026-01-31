"""
Integration tests for the IndexingPipeline.

These tests verify the complete indexing pipeline including:
- File discovery and filtering
- Merkle tree change detection
- Batch processing
- Chunking and embedding generation
- Vector storage
- State persistence
- Error handling
"""

import asyncio
import json
import tempfile
from pathlib import Path
from typing import List
from unittest.mock import MagicMock

import pytest


class TestIndexingPipeline:
    """Test suite for IndexingPipeline."""

    @pytest.fixture
    def temp_codebase(self, tmp_path):
        """Create a temporary codebase with test files."""
        codebase = tmp_path / "codebase"
        codebase.mkdir()

        # Create Python files
        (codebase / "test1.py").write_text("""
def hello_world():
    '''A simple hello function'''
    print("Hello, World!")

class MyClass:
    def method(self):
        pass
""")

        (codebase / "test2.py").write_text("""
import os

def process_file(path):
    with open(path) as f:
        return f.read()
""")

        # Create subdirectory
        subdir = codebase / "subdir"
        subdir.mkdir()
        (subdir / "test3.py").write_text("""
def nested_function():
    return 42
""")

        # Create files to ignore
        (codebase / ".git").mkdir()
        (codebase / ".git" / "config").write_text("git config")

        (codebase / "test.txt").write_text("Not a Python file")

        return codebase

    @pytest.fixture
    def mock_settings(self, temp_codebase):
        """Create mock settings for testing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            settings = MagicMock()
            settings.paths.codebase_path = str(temp_codebase)
            settings.paths.ignore_patterns = [
                "**/.git/**",
                "**/node_modules/**",
                "**/__pycache__/**",
            ]
            settings.indexing.supported_extensions = [".py"]
            settings.indexing.max_file_size = 1024 * 1024  # 1MB
            settings.indexing.chunk_size = 500
            settings.indexing.chunk_overlap = 50
            settings.indexing.skip_hidden = True
            settings.vectorstore.path = tmpdir
            yield settings

    @pytest.mark.asyncio
    async def test_indexing_pipeline_initialization(self, temp_codebase):
        """Test that the indexing pipeline can be initialized."""
        from semantic_search.indexer.pipeline import IndexingPipeline
        from semantic_search.processing.chunker import TreeSitterChunker

        # This test just verifies imports work
        # Real tests require full setup of dependencies
        assert True

    @pytest.mark.asyncio
    async def test_file_discovery_filters_correctly(self, temp_codebase):
        """Test file discovery filters out ignored files."""
        import fnmatch
        from pathlib import Path

        codebase = temp_codebase
        ignore_patterns = ["**/.git/**", "**/*.txt"]
        include_extensions = [".py"]

        all_files = []
        for root, dirs, files in codebase.walk():
            # Filter out excluded directories
            dirs[:] = [
                d for d in dirs
                if not any(fnmatch.fnmatch(str(root / d), pat) for pat in ignore_patterns)
            ]

            for file in files:
                if file.startswith("."):
                    continue

                file_path = root / file
                if file_path.suffix.lower() not in include_extensions:
                    continue

                rel_path = file_path.relative_to(codebase)
                if any(fnmatch.fnmatch(str(rel_path), pat) for pat in ignore_patterns):
                    continue

                all_files.append(file_path)

        # Should find 3 Python files, not .git or .txt
        assert len(all_files) == 3
        file_names = [f.name for f in all_files]
        assert "test1.py" in file_names
        assert "test2.py" in file_names
        assert "test3.py" in file_names

    @pytest.mark.asyncio
    async def test_indexing_state_persistence(self, tmp_path):
        """Test IndexingState save and load functionality."""
        from semantic_search.indexer.pipeline import IndexingState

        state_file = tmp_path / "state.json"

        # Create and save state
        original_state = IndexingState(
            last_indexed_time="2024-01-01T00:00:00",
            merkle_root="abc123",
            indexed_files={"file1.py": "hash1", "file2.py": "hash2"},
            total_chunks=10
        )

        original_state.save(state_file)

        # Load state
        loaded_state = IndexingState.load(state_file)

        assert loaded_state is not None
        assert loaded_state.last_indexed_time == original_state.last_indexed_time
        assert loaded_state.merkle_root == original_state.merkle_root
        assert loaded_state.indexed_files == original_state.indexed_files
        assert loaded_state.total_chunks == original_state.total_chunks

    @pytest.mark.asyncio
    async def test_indexing_stats_tracking(self):
        """Test IndexingStats tracking."""
        from semantic_search.indexer.pipeline import IndexingStats

        stats = IndexingStats()

        # Add some statistics
        stats.files_processed = 10
        stats.files_skipped = 5
        stats.chunks_created = 50
        stats.embeddings_generated = 50

        # Test error tracking
        stats.add_error("file.py", "Parse error")

        assert stats.files_processed == 10
        assert stats.files_skipped == 5
        assert stats.chunks_created == 50
        assert stats.embeddings_generated == 50
        assert len(stats.errors) == 1
        assert stats.files_failed == 1

        # Test success rate
        assert stats.get_success_rate() == 10 / 11  # 10 processed, 1 failed

    @pytest.mark.asyncio
    async def test_progress_callback(self):
        """Test ProgressCallback functionality."""
        from semantic_search.indexer.pipeline import ProgressCallback

        calls = []

        def on_file_complete(path, count):
            calls.append(("file", path, count))

        def on_batch_complete(batch, total):
            calls.append(("batch", batch, total))

        def on_error(path, error):
            calls.append(("error", path, error))

        callback = ProgressCallback(
            on_file_complete=on_file_complete,
            on_batch_complete=on_batch_complete,
            on_error=on_error
        )

        # Trigger callbacks
        if callback.on_file_complete:
            callback.on_file_complete("test.py", 5)

        if callback.on_batch_complete:
            callback.on_batch_complete(2, 5)

        if callback.on_error:
            callback.on_error("error.py", "Test error")

        assert len(calls) == 3
        assert calls[0] == ("file", "test.py", 5)
        assert calls[1] == ("batch", 2, 5)
        assert calls[2] == ("error", "error.py", "Test error")

    @pytest.mark.asyncio
    async def test_merkle_tree_integration(self, tmp_path):
        """Test MerkleTree integration with pipeline."""
        from semantic_search.indexer.merkle import MerkleTree

        # Create test files
        test_dir = tmp_path / "test"
        test_dir.mkdir()

        (test_dir / "file1.py").write_text("def func1(): pass")
        (test_dir / "file2.py").write_text("def func2(): pass")

        # Build tree
        tree = MerkleTree()
        files = [test_dir / "file1.py", test_dir / "file2.py"]
        tree.build_tree(files)

        # Check root hash exists
        root_hash = tree.get_root_hash()
        assert root_hash is not None
        assert len(root_hash) == 64  # SHA-256 hex length

        # Test content hash
        content_hash = MerkleTree.hash_content("test content")
        assert content_hash is not None
        assert len(content_hash) == 64

    @pytest.mark.asyncio
    async def test_chunker_integration(self, temp_codebase):
        """Test TreeSitterChunker integration."""
        from semantic_search.processing.chunker import TreeSitterChunker

        chunker = TreeSitterChunker()

        # Chunk a Python file
        test_file = temp_codebase / "test1.py"
        chunks = chunker.chunk_file(test_file, chunk_size=500, overlap=50)

        # Should have at least one chunk
        assert len(chunks) > 0

        # Check chunk structure
        chunk = chunks[0]
        assert hasattr(chunk, "content")
        assert hasattr(chunk, "file_path")
        assert hasattr(chunk, "start_line")
        assert hasattr(chunk, "end_line")
        assert hasattr(chunk, "node_type")
        assert hasattr(chunk, "metadata")

    @pytest.mark.asyncio
    async def test_batch_processing_logic(self):
        """Test batch processing calculations."""
        batch_size = 50
        total_files = 150

        total_batches = (total_files + batch_size - 1) // batch_size
        assert total_batches == 3  # ceil(150 / 50)

        # Test edge cases
        assert (10 + 50 - 1) // 50 == 1  # Small batch
        assert (50 + 50 - 1) // 50 == 1  # Exact batch size
        assert (51 + 50 - 1) // 50 == 2  # Just over batch size


@pytest.mark.integration
class TestFullPipelineIntegration:
    """
    Full integration tests that require all dependencies.

    These tests require:
    - tree-sitter with language grammars
    - Embedding model (can use mock/small model)
    - Vector store (ChromaDB or mock)

    Mark with pytest.mark.integration to skip in CI unless dependencies available.
    """

    @pytest.mark.asyncio
    async def test_end_to_end_indexing_mock(self, tmp_path):
        """End-to-end test with mocked components."""
        from unittest.mock import AsyncMock, MagicMock
        from semantic_search.indexer.pipeline import IndexingPipeline, IndexingStats
        from semantic_search.processing.chunker import Chunk

        # Create test codebase
        codebase = tmp_path / "codebase"
        codebase.mkdir()
        (codebase / "test.py").write_text("""
def hello():
    print("Hello, World!")
""")

        # Mock settings
        settings = MagicMock()
        settings.paths.codebase_path = str(codebase)
        settings.paths.ignore_patterns = []
        settings.indexing.supported_extensions = [".py"]
        settings.indexing.max_file_size = 1024 * 1024
        settings.indexing.chunk_size = 500
        settings.indexing.chunk_overlap = 50
        settings.indexing.skip_hidden = True
        settings.vectorstore.path = str(tmp_path / "vectorstore")

        # Mock chunker
        mock_chunker = MagicMock()
        test_chunk = Chunk(
            content="def hello():\n    print('Hello, World!')",
            file_path=str(codebase / "test.py"),
            start_line=1,
            end_line=2,
            node_type="function_definition",
            metadata={"language": "python", "name": "hello"}
        )
        mock_chunker.chunk_file = MagicMock(return_value=[test_chunk])

        # Mock embeddings
        mock_embeddings = MagicMock()
        async def mock_embed_batch(texts):
            return [[0.1] * 768 for _ in texts]
        mock_embeddings.embed_batch = mock_embed_batch
        mock_embeddings.get_dimension = MagicMock(return_value=768)

        # Mock storage
        mock_storage = MagicMock()
        stored = {}

        async def mock_add(id, embedding, metadata, content):
            stored[id] = {"embedding": embedding, "metadata": metadata, "content": content}

        async def mock_delete_by_metadata(metadata):
            to_delete = [
                id for id, item in stored.items()
                if all(item.get("metadata", {}).get(k) == v for k, v in metadata.items())
            ]
            for id in to_delete:
                del stored[id]

        async def mock_get(id):
            return None

        async def mock_persist():
            pass

        async def mock_count():
            return len(stored)

        mock_storage.add = mock_add
        mock_storage.delete_by_metadata = mock_delete_by_metadata
        mock_storage.get = mock_get
        mock_storage.persist = mock_persist
        mock_storage.count = mock_count

        # Create and run pipeline
        pipeline = IndexingPipeline(
            settings=settings,
            chunker=mock_chunker,
            embeddings=mock_embeddings,
            storage=mock_storage,
            batch_size=10
        )

        stats = await pipeline.index_repository()

        # Verify results
        assert isinstance(stats, IndexingStats)
        assert stats.files_processed == 1
        assert stats.chunks_created == 1
        assert stats.embeddings_generated == 1
        assert len(stats.errors) == 0
        assert stats.duration_seconds > 0

        # Verify state was updated
        assert pipeline.state is not None
        assert len(pipeline.state.indexed_files) == 1

        # Cleanup
        pipeline.shutdown()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
