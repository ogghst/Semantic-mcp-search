#!/usr/bin/env python3
"""
Example: Using C2LLM Embedding Provider

This example demonstrates how to use the C2LLMEmbeddingProvider
for generating code-aware embeddings.
"""

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from semantic_search.embeddings import C2LLMEmbeddingProvider


def main():
    """Run the C2LLM embedding example."""
    print("=" * 70)
    print("C2LLM Embedding Provider Example")
    print("=" * 70)

    # Check if C2LLM is available
    provider_check = C2LLMEmbeddingProvider()
    if not provider_check.is_available():
        print("\n❌ C2LLM library is not installed.")
        print("Install with: pip install c2llm")
        return 1

    print("\n✓ C2LLM library is available")

    # Create provider with custom configuration
    print("\n📦 Creating C2LLM embedding provider...")
    provider = C2LLMEmbeddingProvider(
        model_name="codefuse-ai/C2LLM-0.5B",
        device="cpu",
        batch_size=4,
        cache_size=100,
    )

    print(f"   Model: {provider.model_name}")
    print(f"   Device: {provider.device}")
    print(f"   Batch size: {provider.batch_size}")
    print(f"   Cache size: {provider.cache_size}")
    print(f"   Embedding dimension: {provider.get_dimension()}")

    # Example code snippets
    code_snippets = [
        'def add(a, b):\n    """Add two numbers."""\n    return a + b',
        'def multiply(a, b):\n    """Multiply two numbers."""\n    return a * b',
        'class Calculator:\n    def __init__(self):\n        self.result = 0',
        'import numpy as np\n\nx = np.array([1, 2, 3])\ny = x * 2',
        'for i in range(10):\n    print(i)',
    ]

    print(f"\n📝 Processing {len(code_snippets)} code snippets...")
    for i, snippet in enumerate(code_snippets, 1):
        print(f"\n   [{i}] {snippet[:50]}...")

    # Warmup (optional - loads the model)
    print("\n🔥 Warming up model...")
    provider.warmup(sample_texts=code_snippets[:2])
    print("   ✓ Model loaded and ready")

    # Generate embeddings
    print("\n🔄 Generating embeddings...")
    embeddings = provider.embed_batch(code_snippets)

    print(f"   ✓ Generated {len(embeddings)} embeddings")
    print(f"   ✓ Each embedding has {len(embeddings[0])} dimensions")

    # Cache statistics
    print("\n📊 Cache statistics:")
    stats = provider.get_cache_stats()
    print(f"   Hits: {stats['hits']}")
    print(f"   Misses: {stats['misses']}")
    print(f"   Size: {stats['size']}/{stats['max_size']}")

    # Demonstrate cache hit
    print("\n🔄 Re-embedding first snippet (should hit cache)...")
    _ = provider.embed(code_snippets[0])

    stats_after = provider.get_cache_stats()
    print(f"   Cache hits: {stats_after['hits']} (was {stats['hits']})")

    # Calculate similarity between two snippets
    print("\n🔍 Calculating similarity...")

    def cosine_similarity(a, b):
        """Calculate cosine similarity between two vectors."""
        import numpy as np
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

    # Compare similar functions
    similarity = cosine_similarity(embeddings[0], embeddings[1])
    print(f"   Similarity between 'add' and 'multiply' functions: {similarity:.4f}")

    # Compare different code types
    dissimilarity = cosine_similarity(embeddings[0], embeddings[3])
    print(f"   Similarity between 'add' function and numpy code: {dissimilarity:.4f}")

    # Embedding a single query
    print("\n🔍 Embedding a search query...")
    query = "function to add two numbers"
    query_embedding = provider.embed(query)
    print(f"   ✓ Query embedding has {len(query_embedding)} dimensions")

    # Find most similar snippet
    print("\n🎯 Finding most similar code snippet to query...")
    similarities = []
    for i, emb in enumerate(embeddings):
        sim = cosine_similarity(query_embedding, emb)
        similarities.append((i, sim))

    similarities.sort(key=lambda x: x[1], reverse=True)

    print(f"   Query: '{query}'")
    print(f"   Best match (score={similarities[0][1]:.4f}):")
    print(f"   {code_snippets[similarities[0][0]]}")

    print("\n" + "=" * 70)
    print("✓ Example completed successfully!")
    print("=" * 70)

    return 0


if __name__ == "__main__":
    sys.exit(main())
