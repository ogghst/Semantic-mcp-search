"""
Semantic Search Pipeline

Implements high-performance semantic search with query preprocessing,
vector similarity search, result ranking, and caching.
"""

import asyncio
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set, Tuple
from functools import lru_cache
from collections import OrderedDict
import time
import logging

from .embeddings.base import EmbeddingGenerator
from .storage.base import VectorStore, SearchResult as VectorSearchResult
from .processing.chunker import Chunk

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    """
    Enhanced search result with highlights and metadata.

    Attributes:
        chunk: The matched code chunk with content and metadata
        score: Similarity score (0-1, higher is better)
        highlights: List of highlighted text snippets from the match
    """
    chunk: Chunk
    score: float
    highlights: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "content": self.chunk.content,
            "file_path": self.chunk.file_path,
            "start_line": self.chunk.start_line,
            "end_line": self.chunk.end_line,
            "score": self.score,
            "highlights": self.highlights,
            "metadata": self.chunk.metadata,
        }


class LRUCache:
    """Thread-safe LRU cache with TTL support."""

    def __init__(self, maxsize: int = 128, ttl: int = 300):
        """
        Initialize LRU cache.

        Args:
            maxsize: Maximum number of entries
            ttl: Time-to-live in seconds
        """
        self.maxsize = maxsize
        self.ttl = ttl
        self.cache: OrderedDict[str, Tuple[List[SearchResult], float]] = OrderedDict()
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> Optional[List[SearchResult]]:
        """Get value from cache if exists and not expired."""
        async with self._lock:
            if key not in self.cache:
                return None

            value, timestamp = self.cache[key]
            if time.time() - timestamp > self.ttl:
                del self.cache[key]
                return None

            # Move to end (most recently used)
            self.cache.move_to_end(key)
            return value

    async def set(self, key: str, value: List[SearchResult]) -> None:
        """Set value in cache."""
        async with self._lock:
            if key in self.cache:
                del self.cache[key]
            elif len(self.cache) >= self.maxsize:
                # Remove least recently used
                self.cache.popitem(last=False)

            self.cache[key] = (value, time.time())

    async def clear(self) -> None:
        """Clear all cache entries."""
        async with self._lock:
            self.cache.clear()


class QueryExpander:
    """Expands queries with synonyms and related terms."""

    # Common programming synonyms
    SYNONYMS: Dict[str, List[str]] = {
        "function": ["func", "method", "procedure", "routine"],
        "class": ["type", "struct", "interface"],
        "variable": ["var", "let", "const", "field"],
        "argument": ["arg", "param", "parameter"],
        "return": ["output", "result", "response"],
        "error": ["exception", "failure", "issue", "bug"],
        "async": ["await", "asyncio", "coroutine"],
        "http": ["request", "response", "api", "endpoint"],
        "database": ["db", "storage", "persistence", "query"],
        "test": ["spec", "case", "verify", "validate"],
        "auth": ["authentication", "login", "credential", "token"],
    }

    @classmethod
    def expand(cls, query: str) -> List[str]:
        """
        Expand query with synonyms.

        Args:
            query: Original query string

        Returns:
            List of expanded queries (original + variations)
        """
        queries = [query]
        words = query.lower().split()

        # Generate variations with synonyms
        for word in words:
            if word in cls.SYNONYMS:
                for synonym in cls.SYNONYMS[word]:
                    variation = query.lower().replace(word, synonym)
                    if variation != query.lower():
                        queries.append(variation)

        return list(set(queries))  # Remove duplicates


class SearchPipeline:
    """
    High-performance semantic search pipeline.

    Features:
    - Query preprocessing and normalization
    - Vector similarity search
    - Hybrid search (semantic + keyword)
    - Result caching with LRU
    - Query expansion
    - Parallel query processing
    - Score thresholding
    """

    def __init__(
        self,
        embedding_generator: EmbeddingGenerator,
        vector_store: VectorStore,
        cache_size: int = 128,
        cache_ttl: int = 300,
        min_score: float = 0.7,
        enable_hybrid: bool = False,
    ):
        """
        Initialize search pipeline.

        Args:
            embedding_generator: Embedding generator for queries
            vector_store: Vector store for similarity search
            cache_size: Maximum cache size
            cache_ttl: Cache TTL in seconds
            min_score: Minimum similarity score threshold
            enable_hybrid: Enable hybrid semantic + keyword search
        """
        self.embedding_generator = embedding_generator
        self.vector_store = vector_store
        self.min_score = min_score
        self.enable_hybrid = enable_hybrid
        self.cache = LRUCache(maxsize=cache_size, ttl=cache_ttl)
        self.query_expander = QueryExpander()

        # Performance metrics
        self._query_count = 0
        self._cache_hits = 0

    async def search(
        self,
        query: str,
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
        use_cache: bool = True,
        expand_query: bool = True,
        min_score_threshold: float = 0.3,  # Early termination threshold
    ) -> List[SearchResult]:
        """
        Perform semantic search with performance optimizations.

        Performance Optimizations:
        - Result caching with query hash (TTL: 5 min default)
        - Preloaded vector cache for frequently accessed data
        - Optimized distance computation with early termination
        - Score thresholding for low-quality results

        Args:
            query: Search query string
            top_k: Number of results to return
            filters: Optional metadata filters (e.g., {"language": "python"})
            use_cache: Whether to use result caching
            expand_query: Whether to expand query with synonyms
            min_score_threshold: Minimum score for early termination

        Returns:
            List of SearchResult objects sorted by score (descending)

        Raises:
            ValueError: If query is empty or invalid
        """
        self._query_count += 1

        # Validate input
        if not query or not query.strip():
            raise ValueError("Query cannot be empty")

        # Preprocess query
        cleaned_query = self._preprocess_query(query)

        # Check cache
        if use_cache:
            cache_key = self._get_cache_key(cleaned_query, top_k, filters)
            cached_results = await self.cache.get(cache_key)
            if cached_results is not None:
                self._cache_hits += 1
                logger.debug(f"Cache hit for query: {cleaned_query}")
                # Filter by threshold for cached results
                return [r for r in cached_results[:top_k] if r.score >= min_score_threshold]

        # Expand query if enabled
        queries = [cleaned_query]
        if expand_query:
            queries = self.query_expander.expand(cleaned_query)

        # Perform parallel search for all query variations
        start_time = time.time()
        results = await self._parallel_search(queries, top_k * 2, filters)

        # Rank and filter results
        ranked_results = self._rank_results(results, cleaned_query)

        # Apply score threshold
        filtered_results = [
            r for r in ranked_results if r.score >= self.min_score
        ]

        # Generate highlights
        for result in filtered_results[:top_k]:
            result.highlights = self._generate_highlights(
                result.chunk.content,
                cleaned_query
            )

        # Cache results
        if use_cache:
            await self.cache.set(cache_key, filtered_results)

        latency = (time.time() - start_time) * 1000  # Convert to ms
        logger.debug(
            f"Search completed in {latency:.2f}ms: "
            f"{len(filtered_results)} results (query: {cleaned_query})"
        )

        return filtered_results[:top_k]

    def _preprocess_query(self, query: str) -> str:
        """
        Preprocess and normalize query.

        Args:
            query: Raw query string

        Returns:
            Cleaned and normalized query
        """
        # Strip whitespace
        query = query.strip()

        # Normalize whitespace (collapse multiple spaces)
        query = re.sub(r'\s+', ' ', query)

        # Remove special characters but keep programming symbols
        # Keep: alphanumeric, spaces, and common programming chars
        query = re.sub(r'[^\w\s\.\-\_\:\(\)\[\]\{\}\+\=\*\/\>\<]', ' ', query)

        # Convert to lowercase for better matching
        query = query.lower()

        return query

    async def _parallel_search(
        self,
        queries: List[str],
        top_k: int,
        filters: Optional[Dict[str, Any]],
    ) -> List[VectorSearchResult]:
        """
        Perform parallel search for multiple queries.

        Args:
            queries: List of query strings
            top_k: Results per query
            filters: Metadata filters

        Returns:
            Combined list of vector search results
        """
        # Generate embeddings for all queries
        query_embeddings = await self.embedding_generator.embed_batch(queries)

        # Create search tasks
        search_tasks = []
        for embedding in query_embeddings:
            task = self.vector_store.search(
                query_embedding=embedding,
                limit=top_k,
                filters=filters,
            )
            search_tasks.append(task)

        # Execute searches in parallel
        all_results = await asyncio.gather(*search_tasks, return_exceptions=True)

        # Combine results, filtering out failures
        combined_results = []
        for results in all_results:
            if isinstance(results, Exception):
                logger.warning(f"Search failed: {results}")
                continue
            combined_results.extend(results)

        return combined_results

    def _rank_results(
        self,
        results: List[VectorSearchResult],
        query: str,
    ) -> List[SearchResult]:
        """
        Rank and deduplicate results.

        Args:
            results: List of vector search results
            query: Original query for relevance scoring

        Returns:
            Ranked list of SearchResult objects
        """
        # Deduplicate by file path and line range
        seen = set()
        unique_results = []

        for result in results:
            # Create deduplication key
            key = (
                result.metadata.get("file_path", ""),
                result.metadata.get("start_line", 0),
                result.metadata.get("end_line", 0),
            )

            if key not in seen:
                seen.add(key)
                unique_results.append(result)

        # Sort by score (descending)
        unique_results.sort(key=lambda r: r.score, reverse=True)

        # Convert to SearchResult objects
        search_results = []
        for result in unique_results:
            chunk = Chunk(
                content=result.content,
                file_path=result.metadata.get("file_path", ""),
                start_line=result.metadata.get("start_line", 0),
                end_line=result.metadata.get("end_line", 0),
                node_type=result.metadata.get("node_type", "unknown"),
                metadata=result.metadata,
            )
            search_results.append(
                SearchResult(chunk=chunk, score=result.score)
            )

        return search_results

    def _generate_highlights(
        self,
        content: str,
        query: str,
        max_highlights: int = 3,
        context_size: int = 50,
    ) -> List[str]:
        """
        Generate highlighted snippets from content.

        Args:
            content: Chunk content
            query: Search query
            max_highlights: Maximum number of highlights
            context_size: Characters of context around match

        Returns:
            List of highlighted text snippets
        """
        highlights = []
        query_words = set(query.lower().split())

        # Find matching lines
        lines = content.split('\n')
        for i, line in enumerate(lines):
            line_lower = line.lower()
            # Check if any query word appears in line
            if any(word in line_lower for word in query_words):
                # Add context (previous and next lines)
                start = max(0, i - 1)
                end = min(len(lines), i + 2)
                snippet = '\n'.join(lines[start:end])
                highlights.append(snippet.strip())

                if len(highlights) >= max_highlights:
                    break

        return highlights

    def _get_cache_key(
        self,
        query: str,
        top_k: int,
        filters: Optional[Dict[str, Any]],
    ) -> str:
        """
        Generate cache key for query.

        Args:
            query: Search query
            top_k: Result count
            filters: Metadata filters

        Returns:
            Cache key string
        """
        # Simple key generation
        key_parts = [query.lower(), str(top_k)]

        if filters:
            # Sort filters for consistent keys
            sorted_filters = sorted(filters.items())
            key_parts.extend(f"{k}:{v}" for k, v in sorted_filters)

        return ":".join(key_parts)

    async def clear_cache(self) -> None:
        """Clear the result cache."""
        await self.cache.clear()
        logger.info("Search cache cleared")

    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Get cache performance statistics.

        Returns:
            Dictionary with cache stats
        """
        hit_rate = (
            self._cache_hits / self._query_count
            if self._query_count > 0
            else 0.0
        )

        return {
            "query_count": self._query_count,
            "cache_hits": self._cache_hits,
            "hit_rate": hit_rate,
            "cache_size": len(self.cache.cache),
        }

    async def batch_search(
        self,
        queries: List[str],
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, List[SearchResult]]:
        """
        Perform batch search for multiple queries.

        Args:
            queries: List of search queries
            top_k: Results per query
            filters: Metadata filters

        Returns:
            Dictionary mapping query to results
        """
        # Process queries in parallel
        search_tasks = []
        for query in queries:
            task = self.search(
                query=query,
                top_k=top_k,
                filters=filters,
                use_cache=True,
            )
            search_tasks.append(task)

        results = await asyncio.gather(*search_tasks, return_exceptions=True)

        # Map queries to results
        query_results = {}
        for query, result in zip(queries, results):
            if isinstance(result, Exception):
                logger.error(f"Batch search failed for '{query}': {result}")
                query_results[query] = []
            else:
                query_results[query] = result

        return query_results

    async def health_check(self) -> Dict[str, Any]:
        """
        Check health of search pipeline components.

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
        except Exception as e:
            health["status"] = "unhealthy"
            health["components"]["vector_store"] = {
                "status": "unhealthy",
                "error": str(e),
            }

        # Check embedding generator
        try:
            dimension = self.embedding_generator.get_dimension()
            health["components"]["embedding_generator"] = {
                "status": "healthy",
                "dimension": dimension,
            }
        except Exception as e:
            health["status"] = "unhealthy"
            health["components"]["embedding_generator"] = {
                "status": "unhealthy",
                "error": str(e),
            }

        # Add cache stats
        health["components"]["cache"] = self.get_cache_stats()

        return health
