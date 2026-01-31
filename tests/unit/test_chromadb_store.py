"""
Comprehensive unit tests for ChromaDB vector store implementation.

Tests cover:
- HNSW configuration
- Batch insertion
- Search with filters
- File-based operations
- Edge cases and error handling
"""

import pytest
from pathlib import Path
from typing import List, Dict, Any
import numpy as np

from src.semantic_search.storage.chromadb_store import ChromaDBStore
from src.semantic_search.storage.base import SearchResult


class TestChromaDBStoreInitialization:
    """Test ChromaDB store initialization and configuration."""

    @pytest.fixture
    def temp_persist_dir(self, tmp_path: Path) -> Path:
        """Create a temporary persist directory."""
        return tmp_path / "chromadb"

    def test_default_hnsw_config(self, temp_persist_dir: Path):
        """Test that default HNSW parameters are set correctly."""
        store = ChromaDBStore(
            collection_name="test_collection",
            persist_directory=temp_persist_dir
        )

        assert store.hnsw_m == 16
        assert store.hnsw_ef_construction == 100
        assert store.hnsw_ef_search == 10

    def test_custom_hnsw_config(self, temp_persist_dir: Path):
        """Test that custom HNSW parameters are applied."""
        store = ChromaDBStore(
            collection_name="test_collection",
            persist_directory=temp_persist_dir,
            hnsw_m=32,
            hnsw_ef_construction=200,
            hnsw_ef_search=20
        )

        assert store.hnsw_m == 32
        assert store.hnsw_ef_construction == 200
        assert store.hnsw_ef_search == 20

    def test_in_memory_store(self):
        """Test initialization without persistent storage."""
        store = ChromaDBStore(collection_name="test_collection")
        assert store.persist_directory is None

    def test_persistent_store_creates_directory(self, tmp_path: Path):
        """Test that persistent storage creates directory if needed."""
        persist_dir = tmp_path / "new_dir" / "chromadb"
        store = ChromaDBStore(
            collection_name="test_collection",
            persist_directory=persist_dir
        )

        assert persist_dir.exists()
        assert persist_dir.is_dir()


class TestChromaDBStoreBasicOperations:
    """Test basic CRUD operations."""

    @pytest.fixture
    async def store(self, tmp_path: Path) -> ChromaDBStore:
        """Create a clean store for each test."""
        persist_dir = tmp_path / "chromadb"
        store = ChromaDBStore(
            collection_name="test_collection",
            persist_directory=persist_dir
        )
        return store

    @pytest.mark.asyncio
    async def test_add_single_embedding(self, store: ChromaDBStore):
        """Test adding a single embedding."""
        await store.add(
            id="test_id",
            embedding=[0.1] * 768,
            metadata={"file_path": "test.py", "language": "python"},
            content="def hello(): pass"
        )

        count = await store.count()
        assert count == 1

    @pytest.mark.asyncio
    async def test_get_embedding(self, store: ChromaDBStore):
        """Test retrieving an embedding by ID."""
        await store.add(
            id="test_id",
            embedding=[0.1] * 768,
            metadata={"file_path": "test.py"},
            content="def hello(): pass"
        )

        result = await store.get("test_id")

        assert result is not None
        assert result.id == "test_id"
        assert result.content == "def hello(): pass"
        assert result.metadata["file_path"] == "test.py"

    @pytest.mark.asyncio
    async def test_get_nonexistent_embedding(self, store: ChromaDBStore):
        """Test getting an embedding that doesn't exist."""
        result = await store.get("nonexistent_id")
        assert result is None

    @pytest.mark.asyncio
    async def test_delete_embedding(self, store: ChromaDBStore):
        """Test deleting an embedding by ID."""
        await store.add(
            id="to_delete",
            embedding=[0.1] * 768,
            metadata={},
            content="content"
        )

        await store.delete("to_delete")

        result = await store.get("to_delete")
        assert result is None

        count = await store.count()
        assert count == 0


class TestChromaDBStoreBatchOperations:
    """Test batch insertion and operations."""

    @pytest.fixture
    async def store(self, tmp_path: Path) -> ChromaDBStore:
        """Create a clean store for each test."""
        persist_dir = tmp_path / "chromadb"
        return ChromaDBStore(
            collection_name="test_collection",
            persist_directory=persist_dir
        )

    @pytest.mark.asyncio
    async def test_add_batch(self, store: ChromaDBStore):
        """Test adding multiple embeddings in batch."""
        await store.add_batch(
            ids=["id1", "id2", "id3"],
            embeddings=[[0.1] * 768, [0.2] * 768, [0.3] * 768],
            metadatas=[
                {"file_path": "file1.py", "language": "python"},
                {"file_path": "file2.py", "language": "python"},
                {"file_path": "file3.py", "language": "python"}
            ],
            contents=["content1", "content2", "content3"]
        )

        count = await store.count()
        assert count == 3

    @pytest.mark.asyncio
    async def test_add_batch_large_dataset(self, store: ChromaDBStore):
        """Test batch insertion with larger dataset."""
        n = 100
        ids = [f"chunk_{i}" for i in range(n)]
        embeddings = [[i / n] * 768 for i in range(n)]
        metadatas = [{"file_path": f"file_{i}.py"} for i in range(n)]
        contents = [f"content {i}" for i in range(n)]

        await store.add_batch(ids, embeddings, metadatas, contents)

        count = await store.count()
        assert count == n

    @pytest.mark.asyncio
    async def test_add_batch_mismatched_lengths(self, store: ChromaDBStore):
        """Test that mismatched input lengths raise an error."""
        with pytest.raises(ValueError, match="Length mismatch"):
            await store.add_batch(
                ids=["id1", "id2"],
                embeddings=[[0.1] * 768],
                metadatas=[{}, {}],
                contents=["c1", "c2"]
            )

    @pytest.mark.asyncio
    async def test_add_batch_empty(self, store: ChromaDBStore):
        """Test adding an empty batch."""
        await store.add_batch(
            ids=[],
            embeddings=[],
            metadatas=[],
            contents=[]
        )

        count = await store.count()
        assert count == 0


class TestChromaDBStoreSearch:
    """Test search functionality with various scenarios."""

    @pytest.fixture
    async def populated_store(self, tmp_path: Path) -> ChromaDBStore:
        """Create a store with sample data."""
        store = ChromaDBStore(
            collection_name="test_collection",
            persist_directory=tmp_path / "chromadb"
        )

        # Add sample embeddings
        await store.add_batch(
            ids=["python_auth", "python_db", "js_utils", "python_test"],
            embeddings=[
                [0.1, 0.9, 0.5] + [0] * 765,  # Python authentication
                [0.1, 0.8, 0.6] + [0] * 765,  # Python database
                [0.9, 0.1, 0.5] + [0] * 765,  # JavaScript utilities
                [0.1, 0.7, 0.4] + [0] * 765,  # Python test
            ],
            metadatas=[
                {"file_path": "src/auth/login.py", "language": "python", "type": "function"},
                {"file_path": "src/db/models.py", "language": "python", "type": "class"},
                {"file_path": "frontend/utils.js", "language": "javascript", "type": "function"},
                {"file_path": "tests/test_auth.py", "language": "python", "type": "test"},
            ],
            contents=[
                "def authenticate_user():",
                "class User(Base):",
                "function formatDate()",
                "def test_login():"
            ]
        )

        return store

    @pytest.mark.asyncio
    async def test_search_all_results(self, populated_store: ChromaDBStore):
        """Test searching without filters returns all results."""
        results = await populated_store.search(
            query_embedding=[0.1, 0.8, 0.5] + [0] * 765,
            limit=10
        )

        assert len(results) > 0
        assert all(isinstance(r, SearchResult) for r in results)
        assert all(0 <= r.score <= 1 for r in results)

    @pytest.mark.asyncio
    async def test_search_with_language_filter(self, populated_store: ChromaDBStore):
        """Test searching with language metadata filter."""
        results = await populated_store.search(
            query_embedding=[0.1, 0.8, 0.5] + [0] * 765,
            limit=10,
            filters={"language": "python"}
        )

        assert len(results) > 0
        assert all(r.metadata["language"] == "python" for r in results)

    @pytest.mark.asyncio
    async def test_search_with_file_path_filter(self, populated_store: ChromaDBStore):
        """Test searching with file_path filter."""
        results = await populated_store.search(
            query_embedding=[0.1, 0.9, 0.5] + [0] * 765,
            limit=10,
            filters={"file_path": "src/auth/login.py"}
        )

        assert len(results) == 1
        assert results[0].metadata["file_path"] == "src/auth/login.py"

    @pytest.mark.asyncio
    async def test_search_limit(self, populated_store: ChromaDBStore):
        """Test that search respects the limit parameter."""
        results = await populated_store.search(
            query_embedding=[0.1, 0.8, 0.5] + [0] * 765,
            limit=2
        )

        assert len(results) <= 2

    @pytest.mark.asyncio
    async def test_search_no_results(self, populated_store: ChromaDBStore):
        """Test search with query that matches nothing."""
        results = await populated_store.search(
            query_embedding=[0.99, 0.99, 0.99] + [0] * 765,
            limit=10
        )

        # May return results but with low scores
        assert all(r.score < 0.5 for r in results)

    @pytest.mark.asyncio
    async def test_scores_are_cosine_similarity(self, populated_store: ChromaDBStore):
        """Test that scores represent cosine similarity."""
        # Query similar to first item
        results = await populated_store.search(
            query_embedding=[0.1, 0.9, 0.5] + [0] * 765,
            limit=1
        )

        # Highest score should be very close to 1.0 (perfect match)
        assert results[0].score > 0.95


class TestChromaDBStoreFileOperations:
    """Test file-based operations for incremental indexing."""

    @pytest.fixture
    async def store(self, tmp_path: Path) -> ChromaDBStore:
        """Create a clean store for each test."""
        persist_dir = tmp_path / "chromadb"
        return ChromaDBStore(
            collection_name="test_collection",
            persist_directory=persist_dir
        )

    @pytest.mark.asyncio
    async def test_delete_by_file_path(self, store: ChromaDBStore):
        """Test deleting all embeddings for a specific file."""
        # Add chunks from multiple files
        await store.add_batch(
            ids=["file1_chunk1", "file1_chunk2", "file2_chunk1"],
            embeddings=[[0.1] * 768, [0.2] * 768, [0.3] * 768],
            metadatas=[
                {"file_path": "src/auth.py", "start_line": 1},
                {"file_path": "src/auth.py", "start_line": 10},
                {"file_path": "src/db.py", "start_line": 1}
            ],
            contents=["auth code 1", "auth code 2", "db code"]
        )

        # Delete all chunks from auth.py
        await store.delete_by_file_path(Path("src/auth.py"))

        count = await store.count()
        assert count == 1  # Only db.py chunk remains

        result = await store.get("file2_chunk1")
        assert result is not None

    @pytest.mark.asyncio
    async def test_delete_by_metadata(self, store: ChromaDBStore):
        """Test deleting by metadata criteria."""
        await store.add_batch(
            ids=["id1", "id2", "id3"],
            embeddings=[[0.1] * 768, [0.2] * 768, [0.3] * 768],
            metadatas=[
                {"language": "python", "type": "function"},
                {"language": "javascript", "type": "function"},
                {"language": "python", "type": "class"}
            ],
            contents=["code1", "code2", "code3"]
        )

        # Delete all functions
        await store.delete_by_metadata({"type": "function"})

        count = await store.count()
        assert count == 1  # Only class remains

    @pytest.mark.asyncio
    async def test_delete_nonexistent_file(self, store: ChromaDBStore):
        """Test deleting embeddings for a file that doesn't exist."""
        # Should not raise an error
        await store.delete_by_file_path(Path("nonexistent.py"))

        count = await store.count()
        assert count == 0


class TestChromaDBStorePersistence:
    """Test persistence and clearing operations."""

    @pytest.fixture
    def persist_dir(self, tmp_path: Path) -> Path:
        """Create a temporary persist directory."""
        return tmp_path / "chromadb"

    @pytest.mark.asyncio
    async def test_clear_collection(self, persist_dir: Path):
        """Test clearing all data from the store."""
        store = ChromaDBStore(
            collection_name="test_collection",
            persist_directory=persist_dir
        )

        # Add some data
        await store.add_batch(
            ids=["id1", "id2"],
            embeddings=[[0.1] * 768, [0.2] * 768],
            metadatas=[{}, {}],
            contents=["c1", "c2"]
        )

        assert await store.count() == 2

        # Clear
        await store.clear()

        assert await store.count() == 0

    @pytest.mark.asyncio
    async def test_persist_is_noop_for_persistent_client(self, persist_dir: Path):
        """Test that persist() is a no-op for persistent client."""
        store = ChromaDBStore(
            collection_name="test_collection",
            persist_directory=persist_dir
        )

        await store.add(
            id="test_id",
            embedding=[0.1] * 768,
            metadata={},
            content="content"
        )

        # Should not raise an error
        await store.persist()

        # Data should be persisted
        count = await store.count()
        assert count == 1

    @pytest.mark.asyncio
    async def test_persistence_across_instances(self, persist_dir: Path):
        """Test that data persists across store instances."""
        # First instance - add data
        store1 = ChromaDBStore(
            collection_name="test_collection",
            persist_directory=persist_dir
        )
        await store1.add(
            id="persistent_id",
            embedding=[0.1] * 768,
            metadata={"file": "test.py"},
            content="persistent content"
        )

        # Second instance - data should still be there
        store2 = ChromaDBStore(
            collection_name="test_collection",
            persist_directory=persist_dir
        )
        result = await store2.get("persistent_id")

        assert result is not None
        assert result.content == "persistent content"


class TestChromaDBStoreEdgeCases:
    """Test edge cases and error handling."""

    @pytest.fixture
    async def store(self, tmp_path: Path) -> ChromaDBStore:
        """Create a clean store for each test."""
        persist_dir = tmp_path / "chromadb"
        return ChromaDBStore(
            collection_name="test_collection",
            persist_directory=persist_dir
        )

    @pytest.mark.asyncio
    async def test_add_duplicate_id(self, store: ChromaDBStore):
        """Test that adding duplicate ID updates the existing entry."""
        await store.add(
            id="duplicate",
            embedding=[0.1] * 768,
            metadata={"version": 1},
            content="original"
        )

        # Add with same ID but different content
        await store.add(
            id="duplicate",
            embedding=[0.2] * 768,
            metadata={"version": 2},
            content="updated"
        )

        # Should still have only one entry
        count = await store.count()
        assert count == 1

        # Content should be updated
        result = await store.get("duplicate")
        assert result.content == "updated"
        assert result.metadata["version"] == 2

    @pytest.mark.asyncio
    async def test_search_empty_store(self, store: ChromaDBStore):
        """Test searching an empty store."""
        results = await store.search(
            query_embedding=[0.1] * 768,
            limit=10
        )

        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_filter_nonexistent_metadata(self, store: ChromaDBStore):
        """Test filtering by metadata field that doesn't exist."""
        await store.add(
            id="test_id",
            embedding=[0.1] * 768,
            metadata={"language": "python"},
            content="code"
        )

        # Filter by non-existent field
        results = await store.search(
            query_embedding=[0.1] * 768,
            limit=10,
            filters={"nonexistent": "value"}
        )

        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_count_operations(self, store: ChromaDBStore):
        """Test count accuracy through various operations."""
        assert await store.count() == 0

        await store.add_batch(
            ids=["id1", "id2", "id3"],
            embeddings=[[0.1] * 768, [0.2] * 768, [0.3] * 768],
            metadatas=[{}, {}, {}],
            contents=["c1", "c2", "c3"]
        )
        assert await store.count() == 3

        await store.delete("id2")
        assert await store.count() == 2

        await store.clear()
        assert await store.count() == 0


class TestSearchResultDataclass:
    """Test SearchResult dataclass functionality."""

    def test_search_result_creation(self):
        """Test creating a SearchResult."""
        result = SearchResult(
            id="test_id",
            content="test content",
            score=0.95,
            metadata={"file": "test.py"}
        )

        assert result.id == "test_id"
        assert result.content == "test content"
        assert result.score == 0.95
        assert result.metadata["file"] == "test.py"

    def test_search_result_to_dict(self):
        """Test converting SearchResult to dictionary."""
        result = SearchResult(
            id="test_id",
            content="test content",
            score=0.95,
            metadata={"file": "test.py"}
        )

        data = result.to_dict()

        assert isinstance(data, dict)
        assert data["id"] == "test_id"
        assert data["content"] == "test content"
        assert data["score"] == 0.95
        assert data["metadata"]["file"] == "test.py"

    def test_search_result_immutability(self):
        """Test that SearchResult doesn't modify original metadata."""
        original_metadata = {"file": "test.py", "line": 42}
        result = SearchResult(
            id="test_id",
            content="test",
            score=0.9,
            metadata=original_metadata.copy()
        )

        # Convert to dict (which internally pops content)
        data = result.to_dict()

        # Original metadata should be unchanged
        assert "content" not in original_metadata
        assert original_metadata == {"file": "test.py", "line": 42}
