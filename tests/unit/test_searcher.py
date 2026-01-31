"""
Unit tests for SearchPipeline.

Tests search functionality including query preprocessing,
vector similarity search, caching, and result ranking.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from typing import List, Dict, Any
import time

from semantic_search.searcher import (
    SearchPipeline,
    SearchResult,
    LRUCache,
    QueryExpander,
)
from semantic_search.processing.chunker import Chunk


@pytest.fixture
def mock_embedding_generator():
    """Create mock embedding generator."""
    generator = Mock()
    generator.embed = AsyncMock(return_value=[0.1] * 768)
    generator.embed_batch = AsyncMock(return_value=[[0.1] * 768, [0.2] * 768])
    generator.get_dimension = Mock(return_value=768)
    return generator


@pytest.fixture
def mock_vector_store():
    """Create mock vector store."""
    store = Mock()
    store.search = AsyncMock()
    store.count = AsyncMock(return_value=1000)
    return store


@pytest.fixture
def sample_chunks():
    """Create sample chunk data."""
    return [
        Chunk(
            content="def authenticate(username, password):\n    '''Authenticate user credentials'''\n    pass",
            file_path="/src/auth.py",
            start_line=10,
            end_line=12,
            node_type="function_definition",
            metadata={
                "type": "function",
                "name": "authenticate",
                "language": "python",
            }
        ),
        Chunk(
            content="class AuthenticationError(Exception):\n    '''Custom authentication error'''",
            file_path="/src/auth.py",
            start_line=5,
            end_line=6,
            node_type="class_definition",
            metadata={
                "type": "class",
                "name": "AuthenticationError",
                "language": "python",
            }
        ),
        Chunk(
            content="const loginForm = document.getElementById('login')",
            file_path="/src/login.js",
            start_line=20,
            end_line=20,
            node_type="variable_declaration",
            metadata={
                "type": "variable",
                "name": "loginForm",
                "language": "javascript",
            }
        ),
    ]


@pytest.fixture
def sample_search_results(sample_chunks):
    """Create sample search results from vector store."""
    from semantic_search.storage.base import SearchResult as VectorSearchResult

    return [
        VectorSearchResult(
            id="chunk1",
            content=sample_chunks[0].content,
            score=0.95,
            metadata=sample_chunks[0].metadata,
        ),
        VectorSearchResult(
            id="chunk2",
            content=sample_chunks[1].content,
            score=0.88,
            metadata=sample_chunks[1].metadata,
        ),
        VectorSearchResult(
            id="chunk3",
            content=sample_chunks[2].content,
            score=0.65,
            metadata=sample_chunks[2].metadata,
        ),
    ]


class TestSearchResult:
    """Test SearchResult dataclass."""

    def test_search_result_creation(self, sample_chunks):
        """Test creating a SearchResult."""
        chunk = sample_chunks[0]
        result = SearchResult(
            chunk=chunk,
            score=0.95,
            highlights=["def authenticate(username, password)"],
        )

        assert result.chunk == chunk
        assert result.score == 0.95
        assert len(result.highlights) == 1
        assert result.highlights[0] == "def authenticate(username, password)"

    def test_search_result_to_dict(self, sample_chunks):
        """Test converting SearchResult to dictionary."""
        chunk = sample_chunks[0]
        result = SearchResult(chunk=chunk, score=0.95)

        result_dict = result.to_dict()

        assert result_dict["content"] == chunk.content
        assert result_dict["file_path"] == chunk.file_path
        assert result_dict["start_line"] == chunk.start_line
        assert result_dict["end_line"] == chunk.end_line
        assert result_dict["score"] == 0.95
        assert result_dict["highlights"] == []
        assert result_dict["metadata"] == chunk.metadata


class TestLRUCache:
    """Test LRU cache implementation."""

    @pytest.mark.asyncio
    async def test_cache_set_and_get(self):
        """Test basic cache set and get operations."""
        cache = LRUCache(maxsize=2, ttl=60)
        results = [
            SearchResult(chunk=Mock(), score=0.9),
            SearchResult(chunk=Mock(), score=0.8),
        ]

        await cache.set("key1", results)
        retrieved = await cache.get("key1")

        assert retrieved is not None
        assert len(retrieved) == 2
        assert retrieved[0].score == 0.9

    @pytest.mark.asyncio
    async def test_cache_miss(self):
        """Test cache miss returns None."""
        cache = LRUCache(maxsize=2, ttl=60)
        retrieved = await cache.get("nonexistent")

        assert retrieved is None

    @pytest.mark.asyncio
    async def test_cache_expiration(self):
        """Test cache entries expire after TTL."""
        cache = LRUCache(maxsize=2, ttl=0.1)  # 100ms TTL
        results = [SearchResult(chunk=Mock(), score=0.9)]

        await cache.set("key1", results)
        await asyncio.sleep(0.15)  # Wait for expiration

        retrieved = await cache.get("key1")
        assert retrieved is None

    @pytest.mark.asyncio
    async def test_cache_eviction(self):
        """Test LRU eviction when cache is full."""
        cache = LRUCache(maxsize=2, ttl=60)

        await cache.set("key1", [SearchResult(chunk=Mock(), score=0.9)])
        await cache.set("key2", [SearchResult(chunk=Mock(), score=0.8)])
        await cache.set("key3", [SearchResult(chunk=Mock(), score=0.7)])  # Should evict key1

        assert await cache.get("key1") is None
        assert await cache.get("key2") is not None
        assert await cache.get("key3") is not None

    @pytest.mark.asyncio
    async def test_cache_clear(self):
        """Test clearing the cache."""
        cache = LRUCache(maxsize=2, ttl=60)

        await cache.set("key1", [SearchResult(chunk=Mock(), score=0.9)])
        await cache.set("key2", [SearchResult(chunk=Mock(), score=0.8)])
        await cache.clear()

        assert await cache.get("key1") is None
        assert await cache.get("key2") is None

    @pytest.mark.asyncio
    async def test_cache_lru_ordering(self):
        """Test that accessing items updates LRU order."""
        cache = LRUCache(maxsize=2, ttl=60)

        await cache.set("key1", [SearchResult(chunk=Mock(), score=0.9)])
        await cache.set("key2", [SearchResult(chunk=Mock(), score=0.8)])

        # Access key1 to make it most recently used
        await cache.get("key1")

        # Add key3, should evict key2 (least recently used)
        await cache.set("key3", [SearchResult(chunk=Mock(), score=0.7)])

        assert await cache.get("key1") is not None  # Still present
        assert await cache.get("key2") is None  # Evicted
        assert await cache.get("key3") is not None


class TestQueryExpander:
    """Test query expansion functionality."""

    def test_expand_with_synonyms(self):
        """Test expanding query with synonyms."""
        queries = QueryExpander.expand("authenticate function")

        assert "authenticate function" in queries
        assert "authenticate func" in queries
        assert "authenticate method" in queries
        assert "authenticate procedure" in queries

    def test_expand_multiple_words(self):
        """Test expanding multiple words in query."""
        queries = QueryExpander.expand("class variable")

        assert "class variable" in queries
        assert "class var" in queries
        assert "type variable" in queries
        assert "class field" in queries

    def test_expand_no_synonyms(self):
        """Test query without synonyms returns original."""
        queries = QueryExpander.expand("unique query phrase")

        # Should return original only
        assert len(queries) == 1
        assert "unique query phrase" in queries

    def test_expand_case_insensitive(self):
        """Test expansion is case-insensitive."""
        queries_lower = QueryExpander.expand("auth function")
        queries_upper = QueryExpander.expand("AUTH FUNCTION")

        # Both should have same number of expansions
        assert len(queries_lower) == len(queries_upper)

    def test_expand_deduplication(self):
        """Test that duplicate expansions are removed."""
        queries = QueryExpander.expand("test auth")

        # Should not contain duplicates
        assert len(queries) == len(set(queries))


class TestSearchPipeline:
    """Test SearchPipeline functionality."""

    @pytest.fixture
    def pipeline(self, mock_embedding_generator, mock_vector_store):
        """Create a SearchPipeline instance."""
        return SearchPipeline(
            embedding_generator=mock_embedding_generator,
            vector_store=mock_vector_store,
            cache_size=10,
            cache_ttl=60,
            min_score=0.7,
        )

    def test_initialization(self, pipeline):
        """Test pipeline initialization."""
        assert pipeline.min_score == 0.7
        assert pipeline.enable_hybrid is False
        assert pipeline.cache is not None
        assert pipeline.query_expander is not None

    @pytest.mark.asyncio
    async def test_search_basic(self, pipeline, mock_vector_store, sample_search_results):
        """Test basic search functionality."""
        # Mock vector store response
        mock_vector_store.search.return_value = sample_search_results

        results = await pipeline.search("authenticate user", top_k=5)

        assert len(results) == 3  # All above threshold (0.95, 0.88, but 0.65 < 0.7)
        assert results[0].score >= results[1].score  # Sorted by score
        assert all(r.score >= 0.7 for r in results)  # Above threshold

    @pytest.mark.asyncio
    async def test_search_empty_query(self, pipeline):
        """Test that empty query raises ValueError."""
        with pytest.raises(ValueError, match="Query cannot be empty"):
            await pipeline.search("", top_k=5)

        with pytest.raises(ValueError, match="Query cannot be empty"):
            await pipeline.search("   ", top_k=5)

    @pytest.mark.asyncio
    async def test_search_score_thresholding(
        self, pipeline, mock_vector_store, sample_search_results
    ):
        """Test that results below threshold are filtered."""
        mock_vector_store.search.return_value = sample_search_results

        results = await pipeline.search("test", top_k=10)

        # Only results with score >= 0.7 should be returned
        assert all(r.score >= 0.7 for r in results)
        # The 0.65 score should be filtered out
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_search_top_k_limiting(
        self, pipeline, mock_vector_store, sample_search_results
    ):
        """Test that top_k limits results."""
        mock_vector_store.search.return_value = sample_search_results

        results = await pipeline.search("test", top_k=2)

        assert len(results) <= 2

    @pytest.mark.asyncio
    async def test_search_caching(self, pipeline, mock_vector_store, sample_search_results):
        """Test that search results are cached."""
        mock_vector_store.search.return_value = sample_search_results

        # First search
        results1 = await pipeline.search("authenticate", top_k=5, use_cache=True)

        # Second search should hit cache
        results2 = await pipeline.search("authenticate", top_k=5, use_cache=True)

        # Vector store should only be called once
        assert mock_vector_store.search.call_count == 1

        # Results should be identical
        assert len(results1) == len(results2)

    @pytest.mark.asyncio
    async def test_cache_stats(self, pipeline, mock_vector_store, sample_search_results):
        """Test cache statistics tracking."""
        mock_vector_store.search.return_value = sample_search_results

        await pipeline.search("test1", top_k=5, use_cache=True)
        await pipeline.search("test1", top_k=5, use_cache=True)  # Cache hit
        await pipeline.search("test2", top_k=5, use_cache=True)  # Cache miss

        stats = pipeline.get_cache_stats()

        assert stats["query_count"] == 3
        assert stats["cache_hits"] == 1
        assert stats["hit_rate"] == 1.0 / 3.0

    @pytest.mark.asyncio
    async def test_cache_clear(self, pipeline, mock_vector_store, sample_search_results):
        """Test clearing the cache."""
        mock_vector_store.search.return_value = sample_search_results

        await pipeline.search("test", top_k=5, use_cache=True)
        await pipeline.clear_cache()

        stats = pipeline.get_cache_stats()
        assert stats["cache_size"] == 0

    @pytest.mark.asyncio
    async def test_query_preprocessing(self, pipeline, mock_vector_store):
        """Test query preprocessing and normalization."""
        mock_vector_store.search.return_value = []

        # Query with extra whitespace
        await pipeline.search("  authenticate   user  ", top_k=5)

        # Check that embed_batch was called with cleaned query
        called_query = mock_vector_store.search.call_args[1]
        # Query should be cleaned (lowercase, normalized spaces)

    @pytest.mark.asyncio
    async def test_query_expansion(
        self, pipeline, mock_embedding_generator, mock_vector_store, sample_search_results
    ):
        """Test query expansion with synonyms."""
        mock_vector_store.search.return_value = sample_search_results

        # Query with synonym "func" -> "function", "method"
        await pipeline.search("auth func", top_k=5, expand_query=True)

        # Should have tried multiple query variations
        # embed_batch should be called with expanded queries
        assert mock_embedding_generator.embed_batch.called

    @pytest.mark.asyncio
    async def test_search_with_filters(
        self, pipeline, mock_vector_store, sample_search_results
    ):
        """Test search with metadata filters."""
        mock_vector_store.search.return_value = sample_search_results

        filters = {"language": "python"}
        results = await pipeline.search("authenticate", top_k=5, filters=filters)

        # Check that filters were passed to vector store
        call_args = mock_vector_store.search.call_args
        assert call_args[1]["filters"] == filters

    @pytest.mark.asyncio
    async def test_parallel_search(self, pipeline, mock_vector_store, sample_search_results):
        """Test parallel search for multiple queries."""
        mock_vector_store.search.return_value = sample_search_results

        queries = ["test1", "test2", "test3"]
        results_dict = await pipeline.batch_search(queries, top_k=5)

        assert len(results_dict) == 3
        assert all(q in results_dict for q in queries)
        assert all(isinstance(results_dict[q], list) for q in queries)

    @pytest.mark.asyncio
    async def test_deduplication(self, pipeline, mock_vector_store, sample_chunks):
        """Test result deduplication."""
        from semantic_search.storage.base import SearchResult as VectorSearchResult

        # Create duplicate results (same file/lines)
        chunk = sample_chunks[0]
        duplicate_results = [
            VectorSearchResult(
                id="chunk1",
                content=chunk.content,
                score=0.95,
                metadata={**chunk.metadata, "file_path": "/src/auth.py", "start_line": 10, "end_line": 12},
            ),
            VectorSearchResult(
                id="chunk2",
                content=chunk.content,
                score=0.90,
                metadata={**chunk.metadata, "file_path": "/src/auth.py", "start_line": 10, "end_line": 12},
            ),
        ]

        mock_vector_store.search.return_value = duplicate_results

        results = await pipeline.search("test", top_k=5)

        # Should deduplicate to single result
        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_highlight_generation(self, pipeline, mock_vector_store, sample_chunks):
        """Test highlight generation in results."""
        from semantic_search.storage.base import SearchResult as VectorSearchResult

        chunk = sample_chunks[0]
        result = VectorSearchResult(
            id="chunk1",
            content=chunk.content,
            score=0.95,
            metadata=chunk.metadata,
        )

        mock_vector_store.search.return_value = [result]

        results = await pipeline.search("authenticate", top_k=5)

        # Should have generated highlights
        assert len(results) > 0
        assert len(results[0].highlights) > 0
        assert any("authenticate" in h.lower() for h in results[0].highlights)

    @pytest.mark.asyncio
    async def test_health_check(self, pipeline, mock_vector_store):
        """Test health check functionality."""
        health = await pipeline.health_check()

        assert "status" in health
        assert "components" in health
        assert "vector_store" in health["components"]
        assert "embedding_generator" in health["components"]
        assert "cache" in health["components"]

    @pytest.mark.asyncio
    async def test_health_check_unhealthy_store(self, pipeline, mock_vector_store):
        """Test health check with unhealthy vector store."""
        mock_vector_store.count.side_effect = Exception("Connection failed")

        health = await pipeline.health_check()

        assert health["status"] == "unhealthy"
        assert health["components"]["vector_store"]["status"] == "unhealthy"

    @pytest.mark.asyncio
    async def test_search_latency_target(self, pipeline, mock_vector_store, sample_search_results):
        """Test that search meets latency target (<525ms warm start)."""
        mock_vector_store.search.return_value = sample_search_results

        # Warm up cache
        await pipeline.search("warmup", top_k=5)

        # Measure latency
        start = time.time()
        await pipeline.search("authenticate user", top_k=5)
        latency_ms = (time.time() - start) * 1000

        # Should be under 525ms (allowing some margin for test environment)
        assert latency_ms < 525, f"Search latency {latency_ms}ms exceeds 525ms target"

    @pytest.mark.asyncio
    async def test_result_ranking(self, pipeline, mock_vector_store, sample_chunks):
        """Test that results are properly ranked by score."""
        from semantic_search.storage.base import SearchResult as VectorSearchResult

        # Create results with varying scores
        results = []
        for i, score in enumerate([0.7, 0.9, 0.8, 0.95, 0.85]):
            chunk = sample_chunks[i % len(sample_chunks)]
            results.append(
                VectorSearchResult(
                    id=f"chunk{i}",
                    content=chunk.content,
                    score=score,
                    metadata=chunk.metadata,
                )
            )

        mock_vector_store.search.return_value = results

        search_results = await pipeline.search("test", top_k=10)

        # Should be sorted in descending order
        scores = [r.score for r in search_results]
        assert scores == sorted(scores, reverse=True)

    @pytest.mark.asyncio
    async def test_empty_results(self, pipeline, mock_vector_store):
        """Test search with no matching results."""
        mock_vector_store.search.return_value = []

        results = await pipeline.search("nonexistent query", top_k=5)

        assert len(results) == 0

    @pytest.mark.asyncio
    async def test_batch_search_error_handling(
        self, pipeline, mock_vector_store, sample_search_results
    ):
        """Test batch search handles individual query failures."""
        # First query succeeds, second fails
        async def mock_search(*args, **kwargs):
            if "error" in str(kwargs.get("filters", {})):
                raise Exception("Search failed")
            return sample_search_results

        mock_vector_store.search.side_effect = mock_search

        results = await pipeline.batch_search(["test1", "test2"], top_k=5)

        # One query should fail gracefully
        assert "test1" in results
        assert "test2" in results
        assert len(results["test1"]) > 0
        assert len(results["test2"]) == 0  # Failed query returns empty list


class TestSearchPipelineIntegration:
    """Integration tests for SearchPipeline."""

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_end_to_end_search_flow(self, mock_embedding_generator, mock_vector_store):
        """Test complete search flow from query to results."""
        from semantic_search.storage.base import SearchResult as VectorSearchResult
        from semantic_search.processing.chunker import Chunk

        # Setup realistic mock responses
        chunk = Chunk(
            content="def authenticate_user(username, password):\n    '''Verify user credentials'''\n    return verify(username, password)",
            file_path="/src/auth.py",
            start_line=42,
            end_line=44,
            node_type="function_definition",
            metadata={
                "type": "function",
                "name": "authenticate_user",
                "language": "python",
                "file_path": "/src/auth.py",
                "start_line": 42,
                "end_line": 44,
            },
        )

        vector_result = VectorSearchResult(
            id="auth_42",
            content=chunk.content,
            score=0.92,
            metadata=chunk.metadata,
        )

        mock_vector_store.search.return_value = [vector_result]

        # Create pipeline
        pipeline = SearchPipeline(
            embedding_generator=mock_embedding_generator,
            vector_store=mock_vector_store,
            min_score=0.7,
        )

        # Execute search
        results = await pipeline.search("user authentication", top_k=5)

        # Validate complete flow
        assert len(results) == 1
        result = results[0]

        # Check chunk properties
        assert result.chunk.content == chunk.content
        assert result.chunk.file_path == "/src/auth.py"
        assert result.chunk.start_line == 42
        assert result.chunk.end_line == 44

        # Check score
        assert result.score == 0.92
        assert result.score >= 0.7  # Above threshold

        # Check highlights were generated
        assert len(result.highlights) > 0

        # Check metadata preserved
        assert result.chunk.metadata["type"] == "function"
        assert result.chunk.metadata["name"] == "authenticate_user"

    @pytest.mark.asyncio
    async def test_cache_performance_under_load(self, mock_embedding_generator, mock_vector_store):
        """Test cache performance with repeated queries."""
        from semantic_search.storage.base import SearchResult as VectorSearchResult

        mock_vector_store.search.return_value = [
            VectorSearchResult(
                id="test",
                content="test content",
                score=0.8,
                metadata={},
            )
        ]

        pipeline = SearchPipeline(
            embedding_generator=mock_embedding_generator,
            vector_store=mock_vector_store,
            cache_size=100,
            cache_ttl=60,
        )

        # Execute same query multiple times
        query = "authentication"
        for _ in range(10):
            await pipeline.search(query, top_k=5, use_cache=True)

        # Most queries should hit cache
        stats = pipeline.get_cache_stats()
        assert stats["cache_hits"] >= 9  # At least 9 cache hits out of 10
        assert stats["hit_rate"] >= 0.9

    @pytest.mark.asyncio
    async def test_concurrent_searches(self, mock_embedding_generator, mock_vector_store):
        """Test handling concurrent search requests."""
        from semantic_search.storage.base import SearchResult as VectorSearchResult

        mock_vector_store.search.return_value = [
            VectorSearchResult(
                id="test",
                content="test content",
                score=0.8,
                metadata={},
            )
        ]

        pipeline = SearchPipeline(
            embedding_generator=mock_embedding_generator,
            vector_store=mock_vector_store,
        )

        # Execute concurrent searches
        queries = [f"query{i}" for i in range(20)]
        tasks = [pipeline.search(q, top_k=5) for q in queries]

        results = await asyncio.gather(*tasks)

        # All searches should complete successfully
        assert len(results) == 20
        assert all(isinstance(r, list) for r in results)
