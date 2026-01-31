#!/usr/bin/env python3
"""
Basic Usage Example for Semantic Code Search

This example demonstrates how to:
1. Set up the semantic search system
2. Index a codebase
3. Perform semantic searches
4. Display results

Requirements:
    pip install semantic-code-search
"""

import asyncio
import json
from pathlib import Path

from semantic_search import (
    Settings,
    get_settings,
    setup_environment,
)
from semantic_search.indexer.pipeline import IndexingPipeline
from semantic_search.searcher import SearchPipeline
from semantic_search.storage.factory import create_vector_store
from semantic_search.embeddings.base import create_embedding_generator


async def main():
    """Run basic semantic search example."""

    # 1. Setup configuration
    print("=" * 60)
    print("Semantic Code Search - Basic Usage Example")
    print("=" * 60)

    # Load default settings (or customize)
    settings = get_settings()
    print(f"\nConfiguration:")
    print(f"  Embedding Provider: {settings.embedding_provider}")
    print(f"  Vector Store: {settings.vector_store_backend}")
    print(f"  Device: {settings.embedding_device}")

    # 2. Initialize components
    print("\n" + "-" * 60)
    print("Initializing components...")
    print("-" * 60)

    # Create embedding generator
    embedding_generator = create_embedding_generator(
        provider=settings.embedding_provider,
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )
    print(f"✓ Embedding generator initialized")

    # Create vector store
    vector_store = await create_vector_store(
        backend=settings.vector_store_backend,
        persist_directory=settings.chroma_persist_directory,
    )
    print(f"✓ Vector store initialized")

    # Create indexing pipeline
    index_pipeline = IndexingPipeline(
        vector_store=vector_store,
        embedding_generator=embedding_generator,
    )
    print(f"✓ Indexing pipeline initialized")

    # Create search pipeline
    search_pipeline = SearchPipeline(
        embedding_generator=embedding_generator,
        vector_store=vector_store,
        min_score=0.7,  # Only show results with 70%+ similarity
    )
    print(f"✓ Search pipeline initialized")

    # 3. Index a codebase
    print("\n" + "-" * 60)
    print("Indexing codebase...")
    print("-" * 60)

    # Use current directory or specify a path
    codebase_path = Path.cwd()
    print(f"Path: {codebase_path}")

    # Run indexing
    stats = await index_pipeline.index_directory(
        root_path=codebase_path,
        patterns=["**/*.py", "**/*.md"],  # Only index Python and Markdown files
        exclude_patterns=["**/test_*.py", "**/.*"],  # Exclude tests and hidden files
    )

    print(f"\nIndexing complete:")
    print(f"  Files processed: {stats['files_processed']}")
    print(f"  Chunks indexed: {stats['chunks_indexed']}")
    print(f"  Errors: {stats['errors']}")

    # 4. Perform semantic searches
    print("\n" + "-" * 60)
    print("Performing semantic searches...")
    print("-" * 60)

    queries = [
        "How does authentication work?",
        "Database connection handling",
        "Error handling patterns",
        "API endpoint definitions",
    ]

    for query in queries:
        print(f"\n🔍 Query: {query}")

        results = await search_pipeline.search(
            query=query,
            top_k=3,  # Get top 3 results
        )

        if not results:
            print("  No results found")
            continue

        for i, result in enumerate(results, 1):
            print(f"\n  Result {i} (score: {result.score:.2f})")
            print(f"    File: {result.chunk.file_path}")
            print(f"    Lines: {result.chunk.start_line}-{result.chunk.end_line}")
            print(f"    Type: {result.chunk.node_type}")

            # Show preview of content
            content_lines = result.chunk.content.split('\n')
            preview = '\n    '.join(content_lines[:3])
            print(f"    Preview:\n    {preview}...")

            # Show highlights if available
            if result.highlights:
                print(f"    Highlights: {len(result.highlights)} match(es)")

    # 5. Display cache statistics
    print("\n" + "-" * 60)
    print("Cache Statistics")
    print("-" * 60)

    cache_stats = search_pipeline.get_cache_stats()
    print(f"Total queries: {cache_stats['query_count']}")
    print(f"Cache hits: {cache_stats['cache_hits']}")
    print(f"Hit rate: {cache_stats['hit_rate']:.2%}")
    print(f"Cache size: {cache_stats['cache_size']} entries")

    # 6. Advanced: Search with filters
    print("\n" + "-" * 60)
    print("Advanced: Search with filters")
    print("-" * 60)

    # Filter by language/file type
    print("\n🔍 Query: 'function definition' (filtered to Python files)")
    results = await search_pipeline.search(
        query="function definition",
        top_k=5,
        filters={"language": "python"},  # Only Python files
    )

    for i, result in enumerate(results[:3], 1):
        print(f"  {i}. {result.chunk.file_path}:{result.chunk.start_line}")

    # 7. Health check
    print("\n" + "-" * 60)
    print("System Health Check")
    print("-" * 60)

    health = await search_pipeline.health_check()
    print(json.dumps(health, indent=2))

    print("\n" + "=" * 60)
    print("Example complete!")
    print("=" * 60)


if __name__ == "__main__":
    # Run the async main function
    asyncio.run(main())
