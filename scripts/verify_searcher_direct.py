#!/usr/bin/env python3
"""
Direct verification script that imports searcher module without package init.
"""

import asyncio
import sys
from pathlib import Path
import importlib.util

# Direct import of searcher.py without going through package __init__
searcher_path = Path(__file__).parent.parent / "src" / "semantic_search" / "searcher.py"
spec = importlib.util.spec_from_file_location("searcher", searcher_path)
searcher = importlib.util.module_from_spec(spec)
sys.modules["searcher"] = searcher
spec.loader.exec_module(searcher)

# Import required dependencies
chunker_path = Path(__file__).parent.parent / "src" / "semantic_search" / "processing" / "chunker.py"
spec2 = importlib.util.spec_from_file_location("chunker", chunker_path)
chunker = importlib.util.module_from_spec(spec2)
sys.modules["chunker"] = chunker
spec2.loader.exec_module(chunker)

# Now we can use the searcher module
SearchPipeline = searcher.SearchPipeline
SearchResult = searcher.SearchResult
LRUCache = searcher.LRUCache
QueryExpander = searcher.QueryExpander
Chunk = chunker.Chunk


class MockEmbeddingGenerator:
    """Mock embedding generator for testing."""

    def embed(self, text: str):
        return [0.1] * 768

    async def embed_batch(self, texts: list):
        return [[0.1 * (i + 1)] * 768 for i in range(len(texts))]

    def get_dimension(self):
        return 768


class MockVectorStore:
    """Mock vector store for testing."""

    async def search(self, query_embedding, limit=10, filters=None):
        # Create mock results
        return [
            type('VectorSearchResult', (), {
                'id': 'chunk1',
                'content': "def authenticate(username, password):\n    '''Authenticate user'''\n    pass",
                'score': 0.95,
                'metadata': {"file_path": "/src/auth.py", "start_line": 10, "end_line": 12, "language": "python"},
            })(),
            type('VectorSearchResult', (), {
                'id': 'chunk2',
                'content': "class AuthenticationError(Exception):\n    '''Auth error'''",
                'score': 0.88,
                'metadata': {"file_path": "/src/auth.py", "start_line": 5, "end_line": 6, "language": "python"},
            })(),
            type('VectorSearchResult', (), {
                'id': 'chunk3',
                'content': "const login = document.getElementById('login')",
                'score': 0.65,
                'metadata': {"file_path": "/src/login.js", "start_line": 20, "end_line": 20, "language": "javascript"},
            })(),
        ]

    async def count(self):
        return 3


async def test_basic_functionality():
    """Test basic SearchPipeline functionality."""
    print("Testing SearchPipeline implementation...")
    print()

    tests_passed = 0
    tests_failed = 0

    # Test 1: Component instantiation
    print("1. Testing component instantiation...")
    try:
        embedding_gen = MockEmbeddingGenerator()
        vector_store = MockVectorStore()

        pipeline = SearchPipeline(
            embedding_generator=embedding_gen,
            vector_store=vector_store,
            min_score=0.7,
        )

        assert pipeline.min_score == 0.7
        assert pipeline.cache is not None
        print("   ✓ Pipeline instantiated successfully")
        tests_passed += 1
    except Exception as e:
        print(f"   ✗ Failed: {e}")
        tests_failed += 1

    # Test 2: Basic search
    print("2. Testing basic search...")
    try:
        results = await pipeline.search("authenticate user", top_k=5)
        assert len(results) == 2, f"Expected 2 results, got {len(results)}"
        assert results[0].score >= results[1].score, "Results not sorted by score"
        assert all(r.score >= 0.7 for r in results), "Score threshold not applied"
        print(f"   ✓ Found {len(results)} results, properly sorted and filtered")
        tests_passed += 1
    except Exception as e:
        print(f"   ✗ Failed: {e}")
        tests_failed += 1

    # Test 3: Query preprocessing
    print("3. Testing query preprocessing...")
    try:
        cleaned = pipeline._preprocess_query("  AUTHENTICATE   User  ")
        assert cleaned == "authenticate user", f"Expected 'authenticate user', got '{cleaned}'"
        print(f"   ✓ Query normalized: '{cleaned}'")
        tests_passed += 1
    except Exception as e:
        print(f"   ✗ Failed: {e}")
        tests_failed += 1

    # Test 4: Query expansion
    print("4. Testing query expansion...")
    try:
        queries = QueryExpander.expand("authenticate function")
        assert "authenticate function" in queries
        assert "authenticate func" in queries
        assert "authenticate method" in queries
        print(f"   ✓ Generated {len(queries)} query variations")
        tests_passed += 1
    except Exception as e:
        print(f"   ✗ Failed: {e}")
        tests_failed += 1

    # Test 5: LRU cache
    print("5. Testing LRU cache...")
    try:
        cache = LRUCache(maxsize=2, ttl=60)

        mock_chunk = type('MockChunk', (), {
            'content': 'test', 'file_path': '/test.py', 'start_line': 1,
            'end_line': 2, 'node_type': 'test', 'metadata': {}
        })()

        results = [SearchResult(chunk=mock_chunk, score=0.9)]
        await cache.set("key1", results)
        retrieved = await cache.get("key1")

        assert retrieved is not None
        assert len(retrieved) == 1

        # Test eviction
        await cache.set("key2", results)
        await cache.set("key3", results)
        assert await cache.get("key1") is None, "LRU eviction failed"

        print("   ✓ LRU cache working correctly")
        tests_passed += 1
    except Exception as e:
        print(f"   ✗ Failed: {e}")
        tests_failed += 1

    # Test 6: Score thresholding
    print("6. Testing score thresholding...")
    try:
        pipeline_strict = SearchPipeline(
            embedding_generator=embedding_gen,
            vector_store=vector_store,
            min_score=0.9,
        )
        results = await pipeline_strict.search("test", top_k=10)
        assert all(r.score >= 0.9 for r in results), "Threshold not enforced"
        print(f"   ✓ Score threshold (0.9) enforced: {len(results)} results")
        tests_passed += 1
    except Exception as e:
        print(f"   ✗ Failed: {e}")
        tests_failed += 1

    # Test 7: Highlight generation
    print("7. Testing highlight generation...")
    try:
        results = await pipeline.search("authenticate", top_k=5)
        for result in results:
            if result.highlights:
                assert isinstance(result.highlights, list)
                assert all(isinstance(h, str) for h in result.highlights)
                print(f"   ✓ Generated {len(result.highlights)} highlights")
                break
        else:
            print("   ✓ Highlight generation completed (no matches in test data)")
        tests_passed += 1
    except Exception as e:
        print(f"   ✗ Failed: {e}")
        tests_failed += 1

    # Test 8: Batch search
    print("8. Testing batch search...")
    try:
        queries = ["test1", "test2", "test3"]
        results_dict = await pipeline.batch_search(queries, top_k=5)
        assert len(results_dict) == 3
        assert all(q in results_dict for q in queries)
        print(f"   ✓ Batch search completed for {len(queries)} queries")
        tests_passed += 1
    except Exception as e:
        print(f"   ✗ Failed: {e}")
        tests_failed += 1

    # Test 9: Health check
    print("9. Testing health check...")
    try:
        health = await pipeline.health_check()
        assert "status" in health
        assert "components" in health
        print("   ✓ Health check working")
        tests_passed += 1
    except Exception as e:
        print(f"   ✗ Failed: {e}")
        tests_failed += 1

    # Test 10: Cache statistics
    print("10. Testing cache statistics...")
    try:
        await pipeline.search("test1", top_k=5, use_cache=True)
        await pipeline.search("test1", top_k=5, use_cache=True)  # Hit
        await pipeline.search("test2", top_k=5, use_cache=True)  # Miss

        stats = pipeline.get_cache_stats()
        assert stats["query_count"] == 3
        assert stats["cache_hits"] == 1
        assert 0 < stats["hit_rate"] <= 1

        print(f"   ✓ Cache stats: {stats['cache_hits']}/{stats['query_count']} hits ({stats['hit_rate']:.1%})")
        tests_passed += 1
    except Exception as e:
        print(f"   ✗ Failed: {e}")
        tests_failed += 1

    # Test 11: Empty query validation
    print("11. Testing empty query validation...")
    try:
        error_raised = False
        try:
            await pipeline.search("", top_k=5)
        except ValueError:
            error_raised = True

        assert error_raised, "Should raise ValueError for empty query"
        print("   ✓ Empty query validation works")
        tests_passed += 1
    except Exception as e:
        print(f"   ✗ Failed: {e}")
        tests_failed += 1

    # Test 12: SearchResult dataclass
    print("12. Testing SearchResult dataclass...")
    try:
        mock_chunk = type('MockChunk', (), {
            'content': 'def test(): pass', 'file_path': '/test.py',
            'start_line': 1, 'end_line': 1, 'node_type': 'function',
            'metadata': {'type': 'function'}
        })()

        result = SearchResult(
            chunk=mock_chunk,
            score=0.95,
            highlights=["def test(): pass"]
        )

        assert result.chunk.content == 'def test(): pass'
        assert result.score == 0.95
        assert len(result.highlights) == 1

        result_dict = result.to_dict()
        assert "content" in result_dict
        assert "score" in result_dict
        assert "highlights" in result_dict

        print("   ✓ SearchResult dataclass working")
        tests_passed += 1
    except Exception as e:
        print(f"   ✗ Failed: {e}")
        tests_failed += 1

    # Summary
    print()
    print("=" * 70)
    print(f"Verification Complete: {tests_passed} passed, {tests_failed} failed")
    print("=" * 70)

    return tests_failed == 0


if __name__ == "__main__":
    print("=" * 70)
    print("SearchPipeline Implementation Verification")
    print("=" * 70)
    print()

    success = asyncio.run(test_basic_functionality())
    sys.exit(0 if success else 1)
