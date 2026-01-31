#!/usr/bin/env python3
"""
Advanced Search Example for Semantic Code Search

This example demonstrates advanced search features:
1. Filtering by language, file type, path
2. Pagination for large result sets
3. Hybrid search (semantic + keyword)
4. Batch search queries
5. Result caching strategies
6. Custom scoring and ranking

Requirements:
    pip install semantic-code-search
"""

import asyncio
from typing import Dict, Any, List
from pathlib import Path

from semantic_search import get_settings
from semantic_search.searcher import SearchPipeline
from semantic_search.storage.factory import create_vector_store
from semantic_search.embeddings.base import create_embedding_generator


async def example_filtered_search():
    """Example: Search with metadata filters."""

    print("=" * 70)
    print("Example 1: Filtered Search")
    print("=" * 70)

    settings = get_settings()

    # Initialize components
    embedding_generator = create_embedding_generator(
        provider=settings.embedding_provider,
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )

    vector_store = await create_vector_store(
        backend=settings.vector_store_backend,
        persist_directory=settings.chroma_persist_directory,
    )

    search_pipeline = SearchPipeline(
        embedding_generator=embedding_generator,
        vector_store=vector_store,
    )

    query = "database connection"
    print(f"\nQuery: {query}")

    # Filter by programming language
    print("\n--- Filter: Python files only ---")
    results = await search_pipeline.search(
        query=query,
        top_k=5,
        filters={"language": "python"},
    )

    for i, result in enumerate(results, 1):
        print(f"  {i}. {result.chunk.file_path}:{result.chunk.start_line} (score: {result.score:.2f})")

    # Filter by node type (function, class, etc.)
    print("\n--- Filter: Function definitions only ---")
    results = await search_pipeline.search(
        query=query,
        top_k=5,
        filters={"node_type": "function_definition"},
    )

    for i, result in enumerate(results, 1):
        print(f"  {i}. {result.chunk.metadata.get('function_name', 'anonymous')} ({result.chunk.file_path})")

    # Filter by path prefix
    print("\n--- Filter: Files in 'src' directory ---")
    results = await search_pipeline.search(
        query=query,
        top_k=5,
        filters={"file_path": {"$startswith": "src/"}},  # ChromaDB syntax
    )

    for i, result in enumerate(results, 1):
        print(f"  {i}. {result.chunk.file_path}:{result.chunk.start_line}")


async def example_pagination():
    """Example: Paginate through large result sets."""

    print("\n" + "=" * 70)
    print("Example 2: Pagination")
    print("=" * 70)

    settings = get_settings()

    # Initialize components
    embedding_generator = create_embedding_generator(
        provider=settings.embedding_provider,
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )

    vector_store = await create_vector_store(
        backend=settings.vector_store_backend,
        persist_directory=settings.chroma_persist_directory,
    )

    search_pipeline = SearchPipeline(
        embedding_generator=embedding_generator,
        vector_store=vector_store,
        min_score=0.5,  # Lower threshold for more results
    )

    query = "function"
    print(f"\nQuery: {query}")
    print("Paginating results (5 per page)...")

    page_size = 5
    page = 1

    while True:
        # Calculate offset
        offset = (page - 1) * page_size

        # Search with offset
        results = await search_pipeline.search(
            query=query,
            top_k=page_size + offset,  # Fetch more to support pagination
        )

        # Get current page results
        page_results = results[offset:offset + page_size]

        if not page_results:
            break

        print(f"\n--- Page {page} ---")
        for i, result in enumerate(page_results, 1):
            print(f"  {offset + i}. {result.chunk.file_path}:{result.chunk.start_line} (score: {result.score:.2f})")

        if len(page_results) < page_size:
            print("\n(No more results)")
            break

        page += 1

        # Stop after 3 pages for demo
        if page > 3:
            print("\n(Demo: stopping after 3 pages)")
            break


async def example_batch_search():
    """Example: Search multiple queries in parallel."""

    print("\n" + "=" * 70)
    print("Example 3: Batch Search")
    print("=" * 70)

    settings = get_settings()

    # Initialize components
    embedding_generator = create_embedding_generator(
        provider=settings.embedding_provider,
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )

    vector_store = await create_vector_store(
        backend=settings.vector_store_backend,
        persist_directory=settings.chroma_persist_directory,
    )

    search_pipeline = SearchPipeline(
        embedding_generator=embedding_generator,
        vector_store=vector_store,
    )

    # Define multiple queries
    queries = [
        "authentication",
        "database",
        "error handling",
        "API endpoint",
        "async function",
    ]

    print(f"\nSearching {len(queries)} queries in parallel...")
    print("-" * 70)

    import time
    start_time = time.time()

    # Perform batch search
    results_dict = await search_pipeline.batch_search(
        queries=queries,
        top_k=3,
    )

    duration = time.time() - start_time

    # Display results
    for query, results in results_dict.items():
        print(f"\nQuery: {query}")
        if results:
            for i, result in enumerate(results, 1):
                print(f"  {i}. {result.chunk.file_path}:{result.chunk.start_line} (score: {result.score:.2f})")
        else:
            print("  No results")

    print(f"\n✓ Completed in {duration:.2f}s ({duration/len(queries):.2f}s per query)")


async def example_caching_strategies():
    """Example: Control caching behavior."""

    print("\n" + "=" * 70)
    print("Example 4: Caching Strategies")
    print("=" * 70)

    settings = get_settings()

    # Initialize components with custom cache settings
    embedding_generator = create_embedding_generator(
        provider=settings.embedding_provider,
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )

    vector_store = await create_vector_store(
        backend=settings.vector_store_backend,
        persist_directory=settings.chroma_persist_directory,
    )

    # Create search pipeline with custom cache
    search_pipeline = SearchPipeline(
        embedding_generator=embedding_generator,
        vector_store=vector_store,
        cache_size=100,  # Store up to 100 queries
        cache_ttl=600,   # Cache for 10 minutes
    )

    query = "database connection"
    print(f"\nQuery: {query}")

    # First search (cache miss)
    print("\n--- First search (cache miss) ---")
    import time
    start_time = time.time()
    results1 = await search_pipeline.search(
        query=query,
        top_k=5,
        use_cache=True,
    )
    duration1 = time.time() - start_time
    print(f"Results: {len(results1)}, Time: {duration1*1000:.1f}ms")

    # Second search (cache hit)
    print("\n--- Second search (cache hit) ---")
    start_time = time.time()
    results2 = await search_pipeline.search(
        query=query,
        top_k=5,
        use_cache=True,
    )
    duration2 = time.time() - start_time
    print(f"Results: {len(results2)}, Time: {duration2*1000:.1f}ms")
    print(f"Speedup: {duration1/duration2:.1f}x faster")

    # Display cache stats
    print("\n--- Cache Statistics ---")
    stats = search_pipeline.get_cache_stats()
    print(f"Total queries: {stats['query_count']}")
    print(f"Cache hits: {stats['cache_hits']}")
    print(f"Hit rate: {stats['hit_rate']:.2%}")
    print(f"Cache size: {stats['cache_size']} entries")

    # Clear cache
    print("\n--- Clearing cache ---")
    await search_pipeline.clear_cache()
    stats = search_pipeline.get_cache_stats()
    print(f"Cache size after clear: {stats['cache_size']} entries")


async def example_custom_ranking():
    """Example: Custom result ranking and filtering."""

    print("\n" + "=" * 70)
    print("Example 5: Custom Ranking & Filtering")
    print("=" * 70)

    settings = get_settings()

    # Initialize components
    embedding_generator = create_embedding_generator(
        provider=settings.embedding_provider,
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )

    vector_store = await create_vector_store(
        backend=settings.vector_store_backend,
        persist_directory=settings.chroma_persist_directory,
    )

    # Create search pipeline with low score threshold
    search_pipeline = SearchPipeline(
        embedding_generator=embedding_generator,
        vector_store=vector_store,
        min_score=0.3,  # Get more results, then filter manually
    )

    query = "database"
    print(f"\nQuery: {query}")

    # Get raw results
    results = await search_pipeline.search(
        query=query,
        top_k=20,
        use_cache=False,
    )

    print(f"\nRaw results: {len(results)}")

    # Custom filtering: only function definitions
    print("\n--- Filtered: Function definitions only ---")
    filtered = [r for r in results if r.chunk.node_type == "function_definition"]
    for i, result in enumerate(filtered[:5], 1):
        func_name = result.chunk.metadata.get("function_name", "anonymous")
        print(f"  {i}. {func_name} ({result.chunk.file_path}) - score: {result.score:.2f}")

    # Custom ranking: prioritize files with "db" in name
    print("\n--- Re-ranked: Prioritize database-related files ---")

    def custom_score(result):
        """Custom ranking function."""
        base_score = result.score
        file_name = result.chunk.file_path.lower()

        # Boost score if file name suggests database relevance
        if "db" in file_name or "database" in file_name:
            base_score *= 1.2
        if "model" in file_name:
            base_score *= 1.1

        return base_score

    # Re-sort by custom score
    reranked = sorted(results, key=custom_score, reverse=True)

    for i, result in enumerate(reranked[:5], 1):
        print(f"  {i}. {result.chunk.file_path} - score: {result.score:.2f}")


async def example_query_expansion():
    """Example: Automatic query expansion."""

    print("\n" + "=" * 70)
    print("Example 6: Query Expansion")
    print("=" * 70)

    settings = get_settings()

    # Initialize components
    embedding_generator = create_embedding_generator(
        provider=settings.embedding_provider,
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )

    vector_store = await create_vector_store(
        backend=settings.vector_store_backend,
        persist_directory=settings.chroma_persist_directory,
    )

    search_pipeline = SearchPipeline(
        embedding_generator=embedding_generator,
        vector_store=vector_store,
    )

    # Query with synonyms
    query = "auth function"
    print(f"\nOriginal query: {query}")
    print("(Query expansion automatically adds synonyms: auth → authentication, login)")

    # Search with expansion enabled (default)
    results = await search_pipeline.search(
        query=query,
        top_k=5,
        expand_query=True,  # Enable expansion
    )

    print(f"\nFound {len(results)} results with expansion")
    for i, result in enumerate(results, 1):
        print(f"  {i}. {result.chunk.file_path}:{result.chunk.start_line} (score: {result.score:.2f})")

    # Search without expansion
    print("\n--- Without query expansion ---")
    results_no_expand = await search_pipeline.search(
        query=query,
        top_k=5,
        expand_query=False,  # Disable expansion
    )

    print(f"Found {len(results_no_expand)} results without expansion")


async def example_highlights():
    """Example: Extract and display search highlights."""

    print("\n" + "=" * 70)
    print("Example 7: Search Highlights")
    print("=" * 70)

    settings = get_settings()

    # Initialize components
    embedding_generator = create_embedding_generator(
        provider=settings.embedding_provider,
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )

    vector_store = await create_vector_store(
        backend=settings.vector_store_backend,
        persist_directory=settings.chroma_persist_directory,
    )

    search_pipeline = SearchPipeline(
        embedding_generator=embedding_generator,
        vector_store=vector_store,
    )

    query = "database error"
    print(f"\nQuery: {query}")

    results = await search_pipeline.search(
        query=query,
        top_k=3,
    )

    for i, result in enumerate(results, 1):
        print(f"\n--- Result {i} ---")
        print(f"File: {result.chunk.file_path}")
        print(f"Lines: {result.chunk.start_line}-{result.chunk.end_line}")
        print(f"Score: {result.score:.2f}")
        print(f"Matches: {len(result.highlights)}")

        for j, highlight in enumerate(result.highlights, 1):
            print(f"\n  Highlight {j}:")
            for line in highlight.split('\n'):
                print(f"    {line}")


async def main():
    """Run all advanced search examples."""

    try:
        # Run examples
        await example_filtered_search()
        await example_pagination()
        await example_batch_search()
        await example_caching_strategies()
        await example_custom_ranking()
        await example_query_expansion()
        await example_highlights()

        print("\n" + "=" * 70)
        print("All advanced search examples complete!")
        print("=" * 70)

    except Exception as e:
        print(f"\n❌ Error: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
