"""
Integration tests for C2LLM provider that don't require the library to be installed.

These tests verify the structure, API compliance, and configuration handling.
"""

import pytest
from typing import get_type_hints


def test_embedding_provider_abc_exists():
    """Test that EmbeddingProvider ABC exists and has required methods."""
    from src.semantic_search.embeddings.base import EmbeddingProvider
    import abc

    # Check it's an abstract class
    assert isinstance(EmbeddingProvider, abc.ABCMeta)

    # Check it has required abstract methods
    abstract_methods = EmbeddingProvider.__abstractmethods__
    assert "embed" in abstract_methods
    assert "embed_batch" in abstract_methods
    assert "get_dimension" in abstract_methods


def test_c2llm_provider_inherits_from_abc():
    """Test that C2LLMEmbeddingProvider inherits from EmbeddingProvider."""
    from src.semantic_search.embeddings.base import EmbeddingProvider
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    assert issubclass(C2LLMEmbeddingProvider, EmbeddingProvider)


def test_c2llm_provider_has_required_methods():
    """Test that C2LLMEmbeddingProvider implements all required methods."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    # Check methods exist
    assert hasattr(C2LLMEmbeddingProvider, "embed")
    assert hasattr(C2LLMEmbeddingProvider, "embed_batch")
    assert hasattr(C2LLMEmbeddingProvider, "get_dimension")


def test_c2llm_provider_type_hints():
    """Test that C2LLMEmbeddingProvider methods have correct type hints."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider
    from typing import get_type_hints

    # Check embed method signature
    embed_hints = get_type_hints(C2LLMEmbeddingProvider.embed)
    assert "return" in embed_hints

    # Check embed_batch method signature
    batch_hints = get_type_hints(C2LLMEmbeddingProvider.embed_batch)
    assert "return" in batch_hints

    # Check get_dimension method signature
    dim_hints = get_type_hints(C2LLMEmbeddingProvider.get_dimension)
    assert "return" in dim_hints


def test_c2llm_provider_default_values():
    """Test that C2LLMEmbeddingProvider has correct default values."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    # Create instance
    provider = C2LLMEmbeddingProvider()

    # Check defaults
    assert provider.model_name == "codefuse-ai/C2LLM-0.5B"
    assert provider.device == "cpu"
    assert provider.batch_size == 32
    assert provider.cache_size == 1000
    assert provider.max_length == 512
    assert provider.get_dimension() == 768


def test_c2llm_provider_custom_initialization():
    """Test C2LLMEmbeddingProvider with custom parameters."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    provider = C2LLMEmbeddingProvider(
        model_name="custom-model",
        device="cuda",
        batch_size=16,
        cache_size=500,
        max_length=256,
    )

    assert provider.model_name == "custom-model"
    assert provider.device == "cuda"
    assert provider.batch_size == 16
    assert provider.cache_size == 500
    assert provider.max_length == 256


def test_c2llm_provider_cache_methods():
    """Test that cache management methods exist and work."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    provider = C2LLMEmbeddingProvider(cache_size=10)

    # Check methods exist
    assert hasattr(provider, "clear_cache")
    assert hasattr(provider, "get_cache_stats")
    assert callable(provider.clear_cache)
    assert callable(provider.get_cache_stats)

    # Check initial stats
    stats = provider.get_cache_stats()
    assert isinstance(stats, dict)
    assert "hits" in stats
    assert "misses" in stats
    assert "size" in stats
    assert "max_size" in stats


def test_c2llm_provider_warmup_method():
    """Test that warmup method exists."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    provider = C2LLMEmbeddingProvider()

    assert hasattr(provider, "warmup")
    assert callable(provider.warmup)


def test_c2llm_provider_is_available_method():
    """Test that is_available method exists and returns bool."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    provider = C2LLMEmbeddingProvider()

    assert hasattr(provider, "is_available")
    assert callable(provider.is_available)

    # Result should be boolean
    result = provider.is_available()
    assert isinstance(result, bool)


def test_c2llm_provider_handles_empty_text():
    """Test that provider handles empty text gracefully."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    provider = C2LLMEmbeddingProvider()

    # Should return zero embedding for empty text
    result = provider.embed("")
    assert isinstance(result, list)
    assert len(result) == 768
    assert all(x == 0.0 for x in result)


def test_c2llm_provider_handles_whitespace_only():
    """Test that provider handles whitespace-only text gracefully."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    provider = C2LLMEmbeddingProvider()

    # Should return zero embedding for whitespace
    result = provider.embed("   \n\t  ")
    assert isinstance(result, list)
    assert len(result) == 768
    assert all(x == 0.0 for x in result)


def test_c2llm_provider_embed_batch_empty_list():
    """Test that embed_batch handles empty list gracefully."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    provider = C2LLMEmbeddingProvider()

    result = provider.embed_batch([])
    assert result == []


def test_factory_integration():
    """Test that factory can create C2LLM provider."""
    from src.semantic_search.embeddings.factory import EmbeddingProviderFactory
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    # Create via factory
    provider = EmbeddingProviderFactory.create(
        provider_type="c2llm",
        model_name="codefuse-ai/C2LLM-0.5B",
        device="cpu",
        batch_size=16,
        cache_size=500,
    )

    assert isinstance(provider, C2LLMEmbeddingProvider)
    assert provider.model_name == "codefuse-ai/C2LLM-0.5B"
    assert provider.device == "cpu"
    assert provider.batch_size == 16
    assert provider.cache_size == 500


def test_factory_list_providers():
    """Test that factory lists c2llm as available provider."""
    from src.semantic_search.embeddings.factory import EmbeddingProviderFactory

    providers = EmbeddingProviderFactory.list_providers()

    assert isinstance(providers, list)
    assert "c2llm" in providers


def test_module_exports():
    """Test that module exports required classes."""
    from src.semantic_search.embeddings import (
        EmbeddingProvider,
        C2LLMEmbeddingProvider,
    )

    assert EmbeddingProvider is not None
    assert C2LLMEmbeddingProvider is not None


def test_c2llm_provider_docstrings():
    """Test that C2LLMEmbeddingProvider has proper docstrings."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    assert C2LLMEmbeddingProvider.__doc__ is not None
    assert len(C2LLMEmbeddingProvider.__doc__) > 0

    # Check method docstrings
    assert C2LLMEmbeddingProvider.embed.__doc__ is not None
    assert C2LLMEmbeddingProvider.embed_batch.__doc__ is not None
    assert C2LLMEmbeddingProvider.get_dimension.__doc__ is not None


def test_c2llm_provider_constants():
    """Test that provider has correct class constants."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    assert hasattr(C2LLMEmbeddingProvider, "DEFAULT_MODEL")
    assert hasattr(C2LLMEmbeddingProvider, "DEFAULT_DIMENSION")
    assert hasattr(C2LLMEmbeddingProvider, "DEFAULT_BATCH_SIZE")
    assert hasattr(C2LLMEmbeddingProvider, "DEFAULT_MAX_LENGTH")

    assert C2LLMEmbeddingProvider.DEFAULT_MODEL == "codefuse-ai/C2LLM-0.5B"
    assert C2LLMEmbeddingProvider.DEFAULT_DIMENSION == 768
    assert C2LLMEmbeddingProvider.DEFAULT_BATCH_SIZE == 32
    assert C2LLMEmbeddingProvider.DEFAULT_MAX_LENGTH == 512


def test_text_hashing():
    """Test that text hashing works correctly."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    provider = C2LLMEmbeddingProvider()

    text1 = "Hello world"
    text2 = "Hello world"
    text3 = "Different text"

    hash1 = provider._hash_text(text1)
    hash2 = provider._hash_text(text2)
    hash3 = provider._hash_text(text3)

    # Same text = same hash
    assert hash1 == hash2
    # Different text = different hash
    assert hash1 != hash3
    # Hash should be 64 chars (SHA-256 hex)
    assert len(hash1) == 64
    # Hash should be hexadecimal
    assert all(c in "0123456789abcdef" for c in hash1)


def test_cache_configuration():
    """Test that cache is properly configured."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    provider = C2LLMEmbeddingProvider(cache_size=100)

    # Check cache method exists
    assert hasattr(provider, "_cached_embed")
    assert callable(provider._cached_embed)

    # Check cache size
    stats = provider.get_cache_stats()
    assert stats["max_size"] == 100


def test_provider_is_hashable():
    """Test that provider instances are hashable (for caching)."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    provider = C2LLMEmbeddingProvider()

    # Should have __hash__ method (inherited from object)
    assert hasattr(provider, "__hash__")

    # Should be able to create hash
    try:
        hash(provider)
    except TypeError:
        pytest.fail("Provider instance should be hashable")


def test_lazy_loading_initialization():
    """Test that model is lazy loaded (not loaded during __init__)."""
    from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider

    provider = C2LLMEmbeddingProvider()

    # Model should not be loaded initially
    assert provider._model is None
    assert provider._tokenizer is None
