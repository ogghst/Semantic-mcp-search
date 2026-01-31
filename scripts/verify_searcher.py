#!/usr/bin/env python3
"""
Verification script for SearchPipeline implementation.

Tests basic functionality without requiring pytest.
"""

import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from semantic_search.searcher import (
    SearchPipeline,
    SearchResult,
    LRUCache,
    QueryExpander,
)
from semantic_search.processing.chunker import Chunk


class MockEmbeddingGenerator:
    """Mock embedding generator for testing."""

    def embed(self, text: str):
        return [0.1] * 768

    async def embed_batch(self, texts: list):
        # Generate different embeddings for different texts
        return [[0.1 * (i + 1)] * 768 for i in range(len(texts))]

    def get_dimension(self):
        return 768


class MockVectorStore:
    """Mock vector store for testing."""

    def __init__(self):
        self.documents = []

    async def add(self, id, embedding, metadata, content):
        self.documents.append({"id": id, "embedding": embedding, "metadata": metadata, "content": content})

    async def add_batch(self, ids, embeddings, metadatas, contents):
        for i, id in enumerate(ids):
            await self.add(id, embeddings[i], metadatas[i], contents[i])

    async def search(self, query_embedding, limit=10, filters=None):
        from semantic_search.storage.base import SearchResult as VectorSearchResult

        # Return mock results
        return [
            VectorSearchResult(
                id="chunk1",
                content="def authenticate(username, password):\n    '''Authenticate user'''\n    pass",
                score=0.95,
                metadata={"file_path": "/src/auth.py", "start_line": 10, "end_line": 12, "language": "python"},
            ),
            VectorSearchResult(
                id="chunk2",
                content="class AuthenticationError(Exception):\n    '''Auth error'''",
                score=0.88,
                metadata={"file_path": "/src/auth.py", "start_line": 5, "end_line": 6, "language": "python"},
            ),
            VectorSearchResult(
                id="chunk3",
                content="const login = document.getElementById('login')",
                score=0.65,
                metadata={"file_path": "/src/login.js", "start_line": 20, "end_line": 20, "language": "javascript"},
            ),
        ]

    async def delete(self, id):
        pass

    async def delete_by_metadata(self, metadata):
        pass

    async def get(self, id):
        pass

    async def persist(self):
        pass

    async def count(self):
        return 3

    async def clear(self):
        pass


async def test_basic_search():
    """Test basic search functionality."""
    print("Testing basic search...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
        min_score=0.7,
    )

    results = await pipeline.search("authenticate user", top_k=5)

    assert len(results) == 2, f"Expected 2 results, got {len(results)}"
    assert results[0].score >= results[1].score, "Results should be sorted by score"
    assert all(r.score >= 0.7 for r in results), "All results should meet score threshold"

    print("✓ Basic search works")


async def test_cache():
    """Test caching functionality."""
    print("Testing cache...")

    cache = LRUCache(maxsize=2, ttl=60)

    # Test set and get
    results = [SearchResult(chunk=Mock(), score=0.9)]
    await cache.set("key1", results)
    retrieved = await cache.get("key1")

    assert retrieved is not None, "Cache should return stored value"
    assert len(retrieved) == 1, "Cached value should be correct"

    # Test cache miss
    miss = await cache.get("nonexistent")
    assert miss is None, "Cache miss should return None"

    # Test eviction
    await cache.set("key2", [SearchResult(chunk=Mock(), score=0.8)])
    await cache.set("key3", [SearchResult(chunk=Mock(), score=0.7)])  # Should evict key1

    assert await cache.get("key1") is None, "LRU eviction should work"
    assert await cache.get("key2") is not None, "key2 should still exist"
    assert await cache.get("key3") is not None, "key3 should exist"

    print("✓ Cache works")


async def test_query_expansion():
    """Test query expansion."""
    print("Testing query expansion...")

    queries = QueryExpander.expand("authenticate function")

    assert "authenticate function" in queries, "Original query should be in results"
    assert "authenticate func" in queries, "Synonym expansion should work"
    assert "authenticate method" in queries, "Multiple synonyms should be found"

    print("✓ Query expansion works")


async def test_query_preprocessing():
    """Test query preprocessing."""
    print("Testing query preprocessing...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
    )

    # Test whitespace normalization
    cleaned = pipeline._preprocess_query("  authenticate   user  ")
    assert cleaned == "authenticate user", "Whitespace should be normalized"

    # Test lowercase conversion
    cleaned = pipeline._preprocess_query("AUTHENTICATE User")
    assert cleaned == "authenticate user", "Should convert to lowercase"

    print("✓ Query preprocessing works")


async def test_score_thresholding():
    """Test score thresholding."""
    print("Testing score thresholding...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
        min_score=0.7,
    )

    results = await pipeline.search("test", top_k=10)

    assert all(r.score >= 0.7 for r in results), "All results should meet threshold"

    print("✓ Score thresholding works")


async def test_highlights():
    """Test highlight generation."""
    print("Testing highlight generation...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
    )

    results = await pipeline.search("authenticate", top_k=5)

    for result in results:
        if result.highlights:
            assert isinstance(result.highlights, list), "Highlights should be a list"
            assert all(isinstance(h, str) for h in result.highlights), "Each highlight should be a string"

    print("✓ Highlight generation works")


async def test_batch_search():
    """Test batch search functionality."""
    print("Testing batch search...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
    )

    queries = ["test1", "test2", "test3"]
    results_dict = await pipeline.batch_search(queries, top_k=5)

    assert len(results_dict) == 3, "Should return results for all queries"
    assert all(q in results_dict for q in queries), "All queries should have results"

    print("✓ Batch search works")


async def test_health_check():
    """Test health check."""
    print("Testing health check...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
    )

    health = await pipeline.health_check()

    assert "status" in health, "Health check should return status"
    assert "components" in health, "Health check should return components"
    assert "vector_store" in health["components"], "Should check vector store"
    assert "embedding_generator" in health["components"], "Should check embedding generator"

    print("✓ Health check works")


async def test_cache_stats():
    """Test cache statistics."""
    print("Testing cache stats...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
    )

    # Execute some searches
    await pipeline.search("test1", top_k=5, use_cache=True)
    await pipeline.search("test1", top_k=5, use_cache=True)  # Cache hit
    await pipeline.search("test2", top_k=5, use_cache=True)  # Cache miss

    stats = pipeline.get_cache_stats()

    assert stats["query_count"] == 3, "Should track query count"
    assert stats["cache_hits"] == 1, "Should track cache hits"
    assert 0 < stats["hit_rate"] < 1, "Should calculate hit rate"

    print("✓ Cache stats work")


async def main():
    """Run all tests."""
    print("=" * 60)
    print("SearchPipeline Verification Tests")
    print("=" * 60)
    print()

    tests = [
        test_basic_search,
        test_cache,
        test_query_expansion,
        test_query_preprocessing,
        test_score_thresholding,
        test_highlights,
        test_batch_search,
        test_health_check,
        test_cache_stats,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            await test()
            passed += 1
        except AssertionError as e:
            print(f"✗ {test.__name__} failed: {e}")
            failed += 1
        except Exception as e:
            print(f"✗ {test.__name__} error: {e}")
            failed += 1

    print()
    print("=" * 60)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 60)

    return failed == 0


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
