#!/usr/bin/env python3
"""
Custom Embeddings Example for Semantic Code Search

This example demonstrates how to use different embedding providers:
1. Local C2LLM (default, fastest, code-specific)
2. HuggingFace transformers (generic models)
3. OpenAI embeddings (cloud-based, high quality)
4. Custom embedding providers

Requirements:
    pip install semantic-code-search[openai]  # For OpenAI support
    or
    pip install semantic-code-search          # For local models only
"""

import asyncio
from typing import List

from semantic_search import get_settings
from semantic_search.searcher import SearchPipeline
from semantic_search.storage.factory import create_vector_store
from semantic_search.embeddings.base import (
    create_embedding_generator,
    EmbeddingGenerator,
)


async def example_local_c2llm():
    """Example: Use local C2LLM embeddings (default)."""

    print("=" * 70)
    print("Example 1: Local C2LLM Embeddings (Default)")
    print("=" * 70)

    print("\nInitializing C2LLM embedding generator...")
    print("  Model: codefuse-ai/C2LLM-0.5B")
    print("  Advantages:")
    print("    - 100% offline, no API keys needed")
    print("    - Fast inference (~10ms per embedding)")
    print("    - Code-specific training (ranks #1 under 1B params)")
    print("    - Privacy-first (data never leaves your machine)")

    embedding_generator = create_embedding_generator(
        provider="c2llm",
        model_name="codefuse-ai/C2LLM-0.5B",
        device="cpu",  # or "cuda" / "mps" for GPU acceleration
    )

    # Generate embeddings
    texts = [
        "def authenticate_user(username, password):",
        "SELECT * FROM users WHERE id = ?",
        "class DatabaseConnection:",
    ]

    print(f"\nGenerating embeddings for {len(texts)} code snippets...")
    embeddings = await embedding_generator.embed_batch(texts)

    print(f"✓ Generated {len(embeddings)} embeddings")
    print(f"  Dimension: {len(embeddings[0])}")
    print(f"  Sample values (first 5): {embeddings[0][:5]}")

    return embedding_generator


async def example_huggingface():
    """Example: Use HuggingFace transformer models."""

    print("\n" + "=" * 70)
    print("Example 2: HuggingFace Transformers")
    print("=" * 70)

    print("\nInitializing HuggingFace embedding generator...")
    print("  Model: sentence-transformers/all-MiniLM-L6-v2")
    print("  Advantages:")
    print("    - Wide variety of models available")
    print("    - Good for general text (not code-specific)")
    print("    - Active community support")

    embedding_generator = create_embedding_generator(
        provider="huggingface",
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        device="cpu",
    )

    # Generate embeddings
    texts = ["How do I connect to a database?", "API authentication"]
    embeddings = await embedding_generator.embed_batch(texts)

    print(f"\n✓ Generated {len(embeddings)} embeddings")
    print(f"  Dimension: {len(embeddings[0])}")

    return embedding_generator


async def example_openai():
    """Example: Use OpenAI embeddings (requires API key)."""

    print("\n" + "=" * 70)
    print("Example 3: OpenAI Embeddings (Cloud)")
    print("=" * 70)

    print("\n⚠️  Note: Requires OPENAI_API_KEY environment variable")
    print("  Set with: export OPENAI_API_KEY='sk-...'")

    try:
        embedding_generator = create_embedding_generator(
            provider="openai",
            model_name="text-embedding-3-small",  # or "text-embedding-3-large"
            # API key is automatically read from OPENAI_API_KEY env var
        )

        print("\nInitializing OpenAI embedding generator...")
        print("  Model: text-embedding-3-small")
        print("  Advantages:")
        print("    - State-of-the-art quality")
        print("    - Hosted API (no local computation)")
        print("    - Consistent performance")
        print("  Trade-offs:")
        print("    - Requires API key")
        print("    - Data sent to OpenAI servers")
        print("    - API costs apply")

        # Generate embeddings
        texts = ["database connection", "user authentication"]
        embeddings = await embedding_generator.embed_batch(texts)

        print(f"\n✓ Generated {len(embeddings)} embeddings")
        print(f"  Dimension: {len(embeddings[0])}")

        return embedding_generator

    except Exception as e:
        print(f"\n❌ Error initializing OpenAI: {e}")
        print("   (This is expected if OPENAI_API_KEY is not set)")
        return None


async def example_custom_provider():
    """Example: Create a custom embedding provider."""

    print("\n" + "=" * 70)
    print("Example 4: Custom Embedding Provider")
    print("=" * 70)

    print("\nCreating custom embedding provider...")

    # Define a simple custom provider
    class DummyEmbeddingProvider(EmbeddingGenerator):
        """A dummy provider for demonstration."""

        async def embed_batch(self, texts: List[str]) -> List[List[float]]:
            """Generate dummy embeddings (random vectors)."""
            import random
            dimension = 384  # Common dimension
            return [
                [random.random() for _ in range(dimension)]
                for _ in texts
            ]

        async def embed(self, text: str) -> List[float]:
            """Generate dummy embedding for single text."""
            import random
            dimension = 384
            return [random.random() for _ in range(dimension)]

        def get_dimension(self) -> int:
            """Return embedding dimension."""
            return 384

    # Use the custom provider
    custom_provider = DummyEmbeddingProvider()

    texts = ["Custom embedding test"]
    embeddings = await custom_provider.embed_batch(texts)

    print(f"✓ Custom provider generated {len(embeddings)} embeddings")
    print(f"  Dimension: {len(embeddings[0])}")

    print("\nIn real usage, you could:")
    print("  - Wrap any embedding API")
    print("  - Use domain-specific models")
    print("  - Add caching layers")
    print("  - Implement batch optimization")


async def example_benchmark_providers():
    """Example: Benchmark different embedding providers."""

    print("\n" + "=" * 70)
    print("Example 5: Benchmark Embedding Providers")
    print("=" * 70)

    import time

    test_texts = [
        "def hello_world():",
        "class User:",
        "import numpy as np",
        "database connection",
        "error handling",
    ]

    providers = {
        "C2LLM": {
            "provider": "c2llm",
            "model": "codefuse-ai/C2LLM-0.5B",
        },
        "HuggingFace": {
            "provider": "huggingface",
            "model": "sentence-transformers/all-MiniLM-L6-v2",
        },
    }

    print(f"\nBenchmarking {len(providers)} providers with {len(test_texts)} texts...")
    print("-" * 70)

    for name, config in providers.items():
        try:
            gen = create_embedding_generator(
                provider=config["provider"],
                model_name=config["model"],
                device="cpu",
            )

            start_time = time.time()
            embeddings = await gen.embed_batch(test_texts)
            duration = time.time() - start_time

            print(f"\n{name}:")
            print(f"  Time: {duration:.3f}s ({duration/len(test_texts)*1000:.1f}ms per text)")
            print(f"  Dimension: {len(embeddings[0])}")

        except Exception as e:
            print(f"\n{name}: Failed - {e}")


async def example_search_with_embeddings():
    """Example: Use different embeddings for search."""

    print("\n" + "=" * 70)
    print("Example 6: Semantic Search with Custom Embeddings")
    print("=" * 70)

    # Initialize with C2LLM
    embedding_generator = create_embedding_generator(
        provider="c2llm",
        model_name="codefuse-ai/C2LLM-0.5B",
        device="cpu",
    )

    vector_store = await create_vector_store(
        backend="chromadb",
        persist_directory="./data/vectordb",
    )

    search_pipeline = SearchPipeline(
        embedding_generator=embedding_generator,
        vector_store=vector_store,
    )

    # Perform search
    query = "How to handle database errors?"

    print(f"\nQuery: {query}")
    print("Searching with C2LLM embeddings...")

    results = await search_pipeline.search(
        query=query,
        top_k=3,
    )

    print(f"\nFound {len(results)} results:")
    for i, result in enumerate(results, 1):
        print(f"\n  {i}. {result.chunk.file_path}:{result.chunk.start_line}")
        print(f"     Score: {result.score:.2f}")


async def main():
    """Run all embedding examples."""

    try:
        # Run examples
        await example_local_c2llm()
        await example_huggingface()
        await example_openai()  # May fail if no API key
        await example_custom_provider()
        await example_benchmark_providers()
        await example_search_with_embeddings()

        print("\n" + "=" * 70)
        print("All embedding examples complete!")
        print("=" * 70)

        print("\nRecommendations:")
        print("  • Use C2LLM for code search (best performance, offline)")
        print("  • Use HuggingFace for general text")
        print("  • Use OpenAI when quality > cost/privacy")
        print("  • Create custom providers for domain-specific needs")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
