#!/usr/bin/env python3
"""
Standalone verification script for SearchPipeline.

Tests the implementation by importing only necessary components.
"""

import asyncio
import sys
from pathlib import Path
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple
from functools import lru_cache
from collections import OrderedDict
import time
import re

# Test imports from the searcher module directly
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

# Import just the searcher module components we need to verify
from semantic_search.searcher import (
    SearchPipeline,
    SearchResult,
    LRUCache,
    QueryExpander,
)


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

    async def search(self, query_embedding, limit=10, filters=None):
        from semantic_search.storage.base import SearchResult as VectorSearchResult

        # Return mock results with varying scores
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

    async def count(self):
        return 3


async def test_imports():
    """Test that all components can be imported."""
    print("Testing imports...")

    assert SearchPipeline is not None, "SearchPipeline should be importable"
    assert SearchResult is not None, "SearchResult should be importable"
    assert LRUCache is not None, "LRUCache should be importable"
    assert QueryExpander is not None, "QueryExpander should be importable"

    print("✓ All imports successful")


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

    assert len(results) == 2, f"Expected 2 results above threshold, got {len(results)}"
    assert results[0].score >= results[1].score, "Results should be sorted by score (descending)"
    assert all(r.score >= 0.7 for r in results), "All results should meet score threshold (0.7)"
    assert results[0].chunk.content is not None, "Results should have chunk content"

    print("✓ Basic search works correctly")


async def test_cache_functionality():
    """Test LRU cache."""
    print("Testing LRU cache...")

    cache = LRUCache(maxsize=2, ttl=60)

    # Create mock results
    mock_chunk = type('MockChunk', (), {
        'content': 'test',
        'file_path': '/test.py',
        'start_line': 1,
        'end_line': 2,
        'node_type': 'test',
        'metadata': {}
    })()

    results = [SearchResult(chunk=mock_chunk, score=0.9)]

    # Test set and get
    await cache.set("key1", results)
    retrieved = await cache.get("key1")

    assert retrieved is not None, "Cache should return stored value"
    assert len(retrieved) == 1, "Cached value should be correct"
    assert retrieved[0].score == 0.9, "Cached result score should match"

    # Test cache miss
    miss = await cache.get("nonexistent")
    assert miss is None, "Cache miss should return None"

    # Test LRU eviction
    await cache.set("key2", results)
    await cache.set("key3", results)  # Should evict key1

    assert await cache.get("key1") is None, "LRU eviction should remove oldest entry"
    assert await cache.get("key2") is not None, "key2 should still exist"
    assert await cache.get("key3") is not None, "key3 should exist"

    print("✓ LRU cache works correctly")


async def test_query_expansion():
    """Test query expansion with synonyms."""
    print("Testing query expansion...")

    queries = QueryExpander.expand("authenticate function")

    assert "authenticate function" in queries, "Original query should be in results"
    assert "authenticate func" in queries, "Synonym expansion should find 'func'"
    assert "authenticate method" in queries, "Multiple synonyms should be generated"

    # Test multiple words
    queries = QueryExpander.expand("class variable")
    assert "class variable" in queries
    assert "class var" in queries or "type variable" in queries

    print("✓ Query expansion works correctly")


async def test_query_preprocessing():
    """Test query preprocessing and normalization."""
    print("Testing query preprocessing...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
    )

    # Test whitespace normalization
    cleaned = pipeline._preprocess_query("  authenticate   user  ")
    assert cleaned == "authenticate user", f"Expected 'authenticate user', got '{cleaned}'"

    # Test lowercase conversion
    cleaned = pipeline._preprocess_query("AUTHENTICATE User")
    assert cleaned == "authenticate user", f"Should lowercase: got '{cleaned}'"

    # Test special character removal
    cleaned = pipeline._preprocess_query("test@#$%^&*query")
    assert "@" not in cleaned and "#" not in cleaned, "Should remove special characters"

    print("✓ Query preprocessing works correctly")


async def test_score_thresholding():
    """Test that score thresholding filters results."""
    print("Testing score thresholding...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
        min_score=0.8,  # Higher threshold
    )

    results = await pipeline.search("test", top_k=10)

    # With min_score=0.8, only results with 0.95 and 0.88 should pass
    assert all(r.score >= 0.8 for r in results), f"All results should meet threshold 0.8, got scores: {[r.score for r in results]}"

    print("✓ Score thresholding works correctly")


async def test_highlight_generation():
    """Test highlight generation in results."""
    print("Testing highlight generation...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
    )

    results = await pipeline.search("authenticate", top_k=5)

    # Check that highlights were generated
    for result in results:
        if result.highlights:
            assert isinstance(result.highlights, list), "Highlights should be a list"
            assert all(isinstance(h, str) for h in result.highlights), "Each highlight should be a string"
            # At least one highlight should contain query term
            assert any("authenticate" in h.lower() for h in result.highlights), "Highlights should match query"

    print("✓ Highlight generation works correctly")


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
    assert all(isinstance(results_dict[q], list) for q in queries), "Each result should be a list"

    print("✓ Batch search works correctly")


async def test_health_check():
    """Test health check functionality."""
    print("Testing health check...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
    )

    health = await pipeline.health_check()

    assert "status" in health, "Health check should return status"
    assert "components" in health, "Health check should return components dict"
    assert "vector_store" in health["components"], "Should check vector store component"
    assert "embedding_generator" in health["components"], "Should check embedding generator"
    assert "cache" in health["components"], "Should include cache stats"

    print("✓ Health check works correctly")


async def test_cache_statistics():
    """Test cache statistics tracking."""
    print("Testing cache statistics...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
    )

    # Execute searches
    await pipeline.search("test1", top_k=5, use_cache=True)
    await pipeline.search("test1", top_k=5, use_cache=True)  # Cache hit
    await pipeline.search("test2", top_k=5, use_cache=True)  # Cache miss

    stats = pipeline.get_cache_stats()

    assert stats["query_count"] == 3, f"Expected 3 queries, got {stats['query_count']}"
    assert stats["cache_hits"] == 1, f"Expected 1 cache hit, got {stats['cache_hits']}"
    assert 0 < stats["hit_rate"] <= 1, "Hit rate should be between 0 and 1"

    print("✓ Cache statistics work correctly")


async def test_result_ranking():
    """Test that results are properly ranked by score."""
    print("Testing result ranking...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
    )

    results = await pipeline.search("test", top_k=10)

    # Check that results are sorted by score (descending)
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True), "Results should be sorted by score (descending)"

    print("✓ Result ranking works correctly")


async def test_search_with_filters():
    """Test search with metadata filters."""
    print("Testing search with filters...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
    )

    filters = {"language": "python"}
    results = await pipeline.search("authenticate", top_k=5, filters=filters)

    # Results should be returned (filters are passed to vector store)
    assert isinstance(results, list), "Should return list of results"

    print("✓ Search with filters works correctly")


async def test_deduplication():
    """Test result deduplication."""
    print("Testing result deduplication...")

    # Create custom vector store that returns duplicates
    class DuplicateMockVectorStore:
        async def search(self, query_embedding, limit=10, filters=None):
            from semantic_search.storage.base import SearchResult as VectorSearchResult

            # Return results with same file/line (duplicates)
            return [
                VectorSearchResult(
                    id="chunk1",
                    content="def authenticate(): pass",
                    score=0.95,
                    metadata={"file_path": "/src/auth.py", "start_line": 10, "end_line": 12},
                ),
                VectorSearchResult(
                    id="chunk2",
                    content="def authenticate(): pass",
                    score=0.90,
                    metadata={"file_path": "/src/auth.py", "start_line": 10, "end_line": 12},
                ),
            ]

        async def count(self):
            return 2

    embedding_gen = MockEmbeddingGenerator()
    vector_store = DuplicateMockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
    )

    results = await pipeline.search("test", top_k=10)

    # Should deduplicate to single result (same file/lines)
    assert len(results) == 1, f"Should deduplicate results, got {len(results)}"

    print("✓ Result deduplication works correctly")


async def test_empty_query_validation():
    """Test that empty queries are rejected."""
    print("Testing empty query validation...")

    embedding_gen = MockEmbeddingGenerator()
    vector_store = MockVectorStore()

    pipeline = SearchPipeline(
        embedding_generator=embedding_gen,
        vector_store=vector_store,
    )

    # Test empty string
    try:
        await pipeline.search("", top_k=5)
        assert False, "Should raise ValueError for empty query"
    except ValueError as e:
        assert "cannot be empty" in str(e).lower(), "Error message should mention empty query"

    # Test whitespace-only
    try:
        await pipeline.search("   ", top_k=5)
        assert False, "Should raise ValueError for whitespace-only query"
    except ValueError:
        pass  # Expected

    print("✓ Empty query validation works correctly")


async def main():
    """Run all verification tests."""
    print("=" * 70)
    print("SearchPipeline Implementation Verification")
    print("=" * 70)
    print()

    tests = [
        test_imports,
        test_basic_search,
        test_cache_functionality,
        test_query_expansion,
        test_query_preprocessing,
        test_score_thresholding,
        test_highlight_generation,
        test_batch_search,
        test_health_check,
        test_cache_statistics,
        test_result_ranking,
        test_search_with_filters,
        test_deduplication,
        test_empty_query_validation,
    ]

    passed = 0
    failed = 0
    errors = []

    for test in tests:
        try:
            await test()
            passed += 1
        except AssertionError as e:
            print(f"✗ {test.__name__} FAILED: {e}")
            failed += 1
            errors.append((test.__name__, str(e)))
        except Exception as e:
            print(f"✗ {test.__name__} ERROR: {e}")
            failed += 1
            errors.append((test.__name__, str(e)))

    print()
    print("=" * 70)
    print(f"Results: {passed} passed, {failed} failed out of {len(tests)} tests")
    print("=" * 70)

    if errors:
        print("\nFailed tests:")
        for name, error in errors:
            print(f"  - {name}: {error}")

    return failed == 0


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
