"""
Unit tests for vector storage implementations.
"""

import pytest
from pathlib import Path
from unittest.mock import Mock, AsyncMock

from src.semantic_search.storage.base import VectorStore, SearchResult
from src.semantic_search.storage.chromadb_store import ChromaDBStore


class MockVectorStore(VectorStore):
    """Mock vector store for testing."""

    def __init__(self):
        self.data = {}

    async def add(self, id: str, embedding: list, metadata: dict, content: str):
        """Add an embedding."""
        self.data[id] = {
            "embedding": embedding,
            "metadata": metadata,
            "content": content
        }

    async def add_batch(self, ids: list, embeddings: list, metadatas: list, contents: list):
        """Add multiple embeddings."""
        for id, emb, meta, cont in zip(ids, embeddings, metadatas, contents):
            await self.add(id, emb, meta, cont)

    async def search(self, query_embedding: list, limit: int = 10, filters: dict = None):
        """Search for similar embeddings."""
        results = []
        for id, data in list(self.data.items())[:limit]:
            if filters:
                if not all(data["metadata"].get(k) == v for k, v in filters.items()):
                    continue
            results.append(SearchResult(
                id=id,
                content=data["content"],
                score=0.9,
                metadata=data["metadata"]
            ))
        return results

    async def delete(self, id: str):
        """Delete an embedding."""
        if id in self.data:
            del self.data[id]

    async def delete_by_metadata(self, metadata: dict):
        """Delete by metadata."""
        to_delete = [
            id for id, data in self.data.items()
            if all(data["metadata"].get(k) == v for k, v in metadata.items())
        ]
        for id in to_delete:
            del self.data[id]

    async def get(self, id: str):
        """Get an embedding."""
        if id in self.data:
            return SearchResult(
                id=id,
                content=self.data[id]["content"],
                score=1.0,
                metadata=self.data[id]["metadata"]
            )
        return None

    async def persist(self):
        """Persist the store."""
        pass

    async def count(self) -> int:
        """Count embeddings."""
        return len(self.data)

    async def clear(self):
        """Clear the store."""
        self.data.clear()


class TestVectorStore:
    """Test cases for VectorStore base class."""

    @pytest.fixture
    def mock_store(self) -> MockVectorStore:
        """Create a mock vector store."""
        return MockVectorStore()

    @pytest.mark.asyncio
    async def test_add_and_get(self, mock_store: MockVectorStore):
        """Test adding and retrieving embeddings."""
        await mock_store.add(
            id="test_id",
            embedding=[0.1, 0.2, 0.3],
            metadata={"file": "test.py"},
            content="def test(): pass"
        )

        result = await mock_store.get("test_id")

        assert result is not None
        assert result.id == "test_id"
        assert result.content == "def test(): pass"
        assert result.metadata["file"] == "test.py"

    @pytest.mark.asyncio
    async def test_add_batch(self, mock_store: MockVectorStore):
        """Test adding multiple embeddings."""
        await mock_store.add_batch(
            ids=["id1", "id2", "id3"],
            embeddings=[[0.1], [0.2], [0.3]],
            metadatas=[{"file": "f1"}, {"file": "f2"}, {"file": "f3"}],
            contents=["c1", "c2", "c3"]
        )

        count = await mock_store.count()
        assert count == 3

    @pytest.mark.asyncio
    async def test_search(self, mock_store: MockVectorStore):
        """Test searching embeddings."""
        await mock_store.add(
            id="test_id",
            embedding=[0.1, 0.2],
            metadata={"language": "python"},
            content="def hello(): pass"
        )

        results = await mock_store.search(
            query_embedding=[0.1, 0.2],
            limit=10
        )

        assert len(results) > 0
        assert results[0].content == "def hello(): pass"

    @pytest.mark.asyncio
    async def test_search_with_filters(self, mock_store: MockVectorStore):
        """Test searching with metadata filters."""
        await mock_store.add(
            id="python_code",
            embedding=[0.1],
            metadata={"language": "python"},
            content="def python_func(): pass"
        )

        await mock_store.add(
            id="js_code",
            embedding=[0.2],
            metadata={"language": "javascript"},
            content="function jsFunc() {}"
        )

        # Search for Python only
        results = await mock_store.search(
            query_embedding=[0.1],
            limit=10,
            filters={"language": "python"}
        )

        assert len(results) == 1
        assert results[0].id == "python_code"

    @pytest.mark.asyncio
    async def test_delete(self, mock_store: MockVectorStore):
        """Test deleting embeddings."""
        await mock_store.add(
            id="to_delete",
            embedding=[0.1],
            metadata={},
            content="content"
        )

        await mock_store.delete("to_delete")

        result = await mock_store.get("to_delete")
        assert result is None

    @pytest.mark.asyncio
    async def test_delete_by_metadata(self, mock_store: MockVectorStore):
        """Test deleting by metadata criteria."""
        await mock_store.add(
            id="keep",
            embedding=[0.1],
            metadata={"language": "python"},
            content="python code"
        )

        await mock_store.add(
            id="delete",
            embedding=[0.2],
            metadata={"language": "javascript"},
            content="js code"
        )

        await mock_store.delete_by_metadata({"language": "javascript"})

        count = await mock_store.count()
        assert count == 1
        assert await mock_store.get("keep") is not None
        assert await mock_store.get("delete") is None

    @pytest.mark.asyncio
    async def test_clear(self, mock_store: MockVectorStore):
        """Test clearing all embeddings."""
        await mock_store.add_batch(
            ids=["id1", "id2"],
            embeddings=[[0.1], [0.2]],
            metadatas=[{}, {}],
            contents=["c1", "c2"]
        )

        await mock_store.clear()

        count = await mock_store.count()
        assert count == 0


class TestSearchResult:
    """Test cases for SearchResult."""

    def test_to_dict(self):
        """Test converting to dictionary."""
        result = SearchResult(
            id="test_id",
            content="test content",
            score=0.95,
            metadata={"file": "test.py"}
        )

        data = result.to_dict()

        assert data["id"] == "test_id"
        assert data["content"] == "test content"
        assert data["score"] == 0.95
        assert data["metadata"]["file"] == "test.py"


class TestChromaDBStore:
    """Test cases for ChromaDBStore."""

    @pytest.fixture
    def temp_persist_dir(self, tmp_path: Path) -> Path:
        """Create a temporary persist directory."""
        return tmp_path / "chromadb"

    @pytest.fixture
    def chroma_store(self, temp_persist_dir: Path) -> ChromaDBStore:
        """Create a ChromaDB store instance."""
        return ChromaDBStore(
            collection_name="test_collection",
            persist_directory=temp_persist_dir
        )

    @pytest.mark.asyncio
    async def test_add_and_search(self, chroma_store: ChromaDBStore):
        """Test adding and searching embeddings."""
        await chroma_store.add(
            id="test_id",
            embedding=[0.1] * 768,
            metadata={"file": "test.py", "start_line": 1},
            content="def test(): pass"
        )

        results = await chroma_store.search(
            query_embedding=[0.1] * 768,
            limit=10
        )

        assert len(results) > 0

    @pytest.mark.asyncio
    async def test_count(self, chroma_store: ChromaDBStore):
        """Test counting embeddings."""
        count_before = await chroma_store.count()

        await chroma_store.add_batch(
            ids=["id1", "id2", "id3"],
            embeddings=[[0.1] * 768, [0.2] * 768, [0.3] * 768],
            metadatas=[{}, {}, {}],
            contents=["c1", "c2", "c3"]
        )

        count_after = await chroma_store.count()

        assert count_after == count_before + 3

    @pytest.mark.asyncio
    async def test_clear(self, chroma_store: ChromaDBStore):
        """Test clearing the store."""
        await chroma_store.add(
            id="test_id",
            embedding=[0.1] * 768,
            metadata={},
            content="test"
        )

        await chroma_store.clear()

        count = await chroma_store.count()
        assert count == 0
