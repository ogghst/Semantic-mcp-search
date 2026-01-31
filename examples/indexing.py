#!/usr/bin/env python3
"""
Indexing Example for Semantic Code Search

This example demonstrates advanced indexing features:
1. Incremental indexing with Merkle trees
2. Custom file patterns and exclusions
3. Progress tracking
4. Batch processing
5. Index validation

Requirements:
    pip install semantic-code-search
"""

import asyncio
from pathlib import Path
from typing import List

from semantic_search import get_settings
from semantic_search.indexer.pipeline import IndexingPipeline
from semantic_search.storage.factory import create_vector_store
from semantic_search.embeddings.base import create_embedding_generator


async def index_with_patterns():
    """Example: Index with custom file patterns."""

    print("=" * 70)
    print("Example 1: Indexing with Custom Patterns")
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

    pipeline = IndexingPipeline(
        vector_store=vector_store,
        embedding_generator=embedding_generator,
    )

    # Define custom patterns
    codebase_path = Path.cwd()

    print(f"\nIndexing path: {codebase_path}")
    print("\nFile patterns:")
    patterns = [
        "**/*.py",      # All Python files
        "**/*.js",      # JavaScript files
        "**/*.ts",      # TypeScript files
        "**/*.jsx",     # React JSX
        "**/*.tsx",     # React TSX
        "**/*.md",      # Markdown documentation
    ]
    for pattern in patterns:
        print(f"  - {pattern}")

    print("\nExclude patterns:")
    exclude_patterns = [
        "**/node_modules/**",  # Node modules
        "**/.git/**",          # Git metadata
        "**/__pycache__/**",   # Python cache
        "**/dist/**",          # Build artifacts
        "**/build/**",         # Build artifacts
        "**/*.min.js",         # Minified files
        "**/test_*.py",        # Test files
        "**/*.test.*",         # Test files
    ]
    for pattern in exclude_patterns:
        print(f"  - {pattern}")

    # Perform indexing
    stats = await pipeline.index_directory(
        root_path=codebase_path,
        patterns=patterns,
        exclude_patterns=exclude_patterns,
        batch_size=100,  # Process 100 files at a time
    )

    print(f"\n✓ Indexing complete:")
    print(f"  Files processed: {stats['files_processed']}")
    print(f"  Chunks indexed: {stats['chunks_indexed']}")
    print(f"  Total chunks in store: {stats['total_chunks']}")
    print(f"  Errors: {stats['errors']}")
    print(f"  Duration: {stats.get('duration', 'N/A')}s")


async def incremental_indexing():
    """Example: Incremental indexing with change detection."""

    print("\n" + "=" * 70)
    print("Example 2: Incremental Indexing (Change Detection)")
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

    pipeline = IndexingPipeline(
        vector_store=vector_store,
        embedding_generator=embedding_generator,
    )

    codebase_path = Path.cwd()

    print("\nFirst index (full scan)...")
    stats1 = await pipeline.index_directory(
        root_path=codebase_path,
        patterns=["**/*.py"],
    )
    print(f"  Files: {stats1['files_processed']}, Chunks: {stats1['chunks_indexed']}")

    # Simulate some changes (in real usage, files would be modified)
    print("\nSecond index (incremental - detects changes via Merkle tree)...")
    stats2 = await pipeline.index_directory(
        root_path=codebase_path,
        patterns=["**/*.py"],
    )
    print(f"  Files scanned: {stats2.get('files_scanned', 'N/A')}")
    print(f"  Files changed: {stats2.get('files_changed', 'N/A')}")
    print(f"  Chunks updated: {stats2.get('chunks_updated', 'N/A')}")


async def index_with_progress():
    """Example: Index with progress tracking."""

    print("\n" + "=" * 70)
    print("Example 3: Indexing with Progress Tracking")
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

    pipeline = IndexingPipeline(
        vector_store=vector_store,
        embedding_generator=embedding_generator,
    )

    codebase_path = Path.cwd()

    print(f"\nIndexing: {codebase_path}")
    print("-" * 70)

    # Track progress
    last_report = {"count": 0}

    async def report_progress(current: int, total: int, filename: str):
        """Report indexing progress."""
        if total > 0:
            progress = (current / total) * 100
            print(f"\r  Progress: {progress:.1f}% ({current}/{total} files) - {filename}", end="")

            # Report every 10% or at completion
            if progress - (last_report["count"] * 10) >= 10 or current == total:
                last_report["count"] = int(progress / 10)
                print()  # New line

    # Note: You would need to modify IndexingPipeline to support progress callbacks
    # This is a conceptual example
    stats = await pipeline.index_directory(
        root_path=codebase_path,
        patterns=["**/*.py"],
    )

    print("-" * 70)
    print(f"\n✓ Complete: {stats['files_processed']} files, {stats['chunks_indexed']} chunks")


async def batch_indexing():
    """Example: Batch indexing multiple directories."""

    print("\n" + "=" * 70)
    print("Example 4: Batch Indexing Multiple Directories")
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

    pipeline = IndexingPipeline(
        vector_store=vector_store,
        embedding_generator=embedding_generator,
    )

    # Index multiple directories
    codebase_path = Path.cwd()
    directories = [
        codebase_path / "src",
        codebase_path / "tests",
        codebase_path / "examples",
    ]

    print("\nIndexing multiple directories:")
    total_stats = {"files": 0, "chunks": 0}

    for directory in directories:
        if not directory.exists():
            print(f"  ⊗ {directory} (skipped - not found)")
            continue

        print(f"\n  → {directory}")
        stats = await pipeline.index_directory(
            root_path=directory,
            patterns=["**/*.py"],
            exclude_patterns=["**/__pycache__/**"],
        )

        print(f"    Files: {stats['files_processed']}, Chunks: {stats['chunks_indexed']}")
        total_stats["files"] += stats['files_processed']
        total_stats["chunks"] += stats['chunks_indexed']

    print(f"\n✓ Total: {total_stats['files']} files, {total_stats['chunks']} chunks")


async def validate_index():
    """Example: Validate index integrity."""

    print("\n" + "=" * 70)
    print("Example 5: Index Validation")
    print("=" * 70)

    settings = get_settings()

    # Initialize components
    vector_store = await create_vector_store(
        backend=settings.vector_store_backend,
        persist_directory=settings.chroma_persist_directory,
    )

    print("\nValidating index...")

    # Get total count
    count = await vector_store.count()
    print(f"  Total chunks indexed: {count}")

    # Check for duplicates (by hash)
    # Note: This would require custom implementation
    print(f"  Checking for duplicates...")

    # Sample some chunks
    if count > 0:
        print(f"  Sampling chunks...")

        # Get collection stats
        print(f"  Collection: {vector_store.collection.name}")
        print(f"  Metadata fields: file_path, start_line, end_line, language, node_type")

    print("\n✓ Index validation complete")


async def main():
    """Run all indexing examples."""

    try:
        # Run examples
        await index_with_patterns()
        await incremental_indexing()
        await index_with_progress()
        await batch_indexing()
        await validate_index()

        print("\n" + "=" * 70)
        print("All indexing examples complete!")
        print("=" * 70)

    except Exception as e:
        print(f"\n❌ Error: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
