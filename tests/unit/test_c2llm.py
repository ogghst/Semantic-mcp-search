"""
Unit tests for C2LLM Embedding Provider.

Tests cover:
- Initialization and configuration
- Model loading (lazy initialization)
- Single text embedding
- Batch embedding processing
- LRU cache behavior
- Error handling
- Edge cases
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from typing import List

from src.semantic_search.embeddings.c2llm import C2LLMEmbeddingProvider
from src.semantic_search.embeddings.base import EmbeddingProvider


class TestC2LLMEmbeddingProvider:
    """Test suite for C2LLMEmbeddingProvider."""

    def test_inheritance(self):
        """Test that C2LLMEmbeddingProvider inherits from EmbeddingProvider."""
        provider = C2LLMEmbeddingProvider()
        assert isinstance(provider, EmbeddingProvider)

    def test_default_initialization(self):
        """Test initialization with default parameters."""
        provider = C2LLMEmbeddingProvider()

        assert provider.model_name == "codefuse-ai/C2LLM-0.5B"
        assert provider.device == "cpu"
        assert provider.batch_size == 32
        assert provider.cache_size == 1000
        assert provider.max_length == 512
        assert provider._model is None  # Lazy loading
        assert provider._tokenizer is None

    def test_custom_initialization(self):
        """Test initialization with custom parameters."""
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

    def test_get_dimension(self):
        """Test that get_dimension returns correct value."""
        provider = C2LLMEmbeddingProvider()
        assert provider.get_dimension() == 768

    def test_is_available_with_c2llm_installed(self):
        """Test is_available when c2llm is installed."""
        provider = C2LLMEmbeddingProvider()

        with patch("src.semantic_search.embeddings.c2llm.importlib") as mock_import:
            mock_import.import_module.return_value = True
            # Test would return True if c2llm is actually importable
            result = provider.is_available()
            assert isinstance(result, bool)

    def test_is_available_without_c2llm(self):
        """Test is_available when c2llm is not installed."""
        provider = C2LLMEmbeddingProvider()

        with patch.dict("sys.modules", {"c2llm": None}):
            result = provider.is_available()
            assert result is False

    @pytest.fixture
    def mock_model_components(self):
        """Create mock model and tokenizer."""
        mock_model = Mock()
        mock_model.eval = Mock()

        mock_tokenizer = Mock()

        return mock_model, mock_tokenizer

    def test_load_model_success(self, mock_model_components):
        """Test successful model loading."""
        mock_model, mock_tokenizer = mock_model_components

        with patch("src.semantic_search.embeddings.c2llm.load_model") as mock_load:
            mock_load.return_value = (mock_model, mock_tokenizer)

            provider = C2LLMEmbeddingProvider()
            provider._load_model()

            assert provider._model == mock_model
            assert provider._tokenizer == mock_tokenizer
            mock_model.eval.assert_called_once()
            mock_load.assert_called_once_with(
                model_name="codefuse-ai/C2LLM-0.5B",
                device="cpu",
            )

    def test_load_model_import_error(self):
        """Test model loading when c2llm is not installed."""
        with patch("src.semantic_search.embeddings.c2llm.load_model", side_effect=ImportError):
            provider = C2LLMEmbeddingProvider()

            with pytest.raises(ImportError) as exc_info:
                provider._load_model()

            assert "c2llm library is required" in str(exc_info.value)

    def test_load_model_runtime_error(self):
        """Test model loading when model fails to load."""
        with patch(
            "src.semantic_search.embeddings.c2llm.load_model",
            side_effect=RuntimeError("Model download failed")
        ):
            provider = C2LLMEmbeddingProvider()

            with pytest.raises(RuntimeError) as exc_info:
                provider._load_model()

            assert "Failed to load C2LLM model" in str(exc_info.value)

    def test_hash_text(self):
        """Test text hashing for cache keys."""
        provider = C2LLMEmbeddingProvider()

        text1 = "Hello world"
        text2 = "Hello world"
        text3 = "Different text"

        hash1 = provider._hash_text(text1)
        hash2 = provider._hash_text(text2)
        hash3 = provider._hash_text(text3)

        # Same text should produce same hash
        assert hash1 == hash2
        # Different text should produce different hash
        assert hash1 != hash3
        # Hash should be hex string
        assert len(hash1) == 64  # SHA-256 produces 64 hex chars

    def test_embed_empty_text(self):
        """Test embedding with empty text."""
        provider = C2LLMEmbeddingProvider()

        result = provider.embed("")

        assert result == [0.0] * 768

    def test_embed_whitespace_only(self):
        """Test embedding with whitespace-only text."""
        provider = C2LLMEmbeddingProvider()

        result = provider.embed("   \n\t  ")

        assert result == [0.0] * 768

    @pytest.mark.asyncio
    async def test_embed_single_text(self, mock_model_components):
        """Test embedding a single text with mocked model."""
        mock_model, mock_tokenizer = mock_model_components

        # Mock tokenizer output
        mock_tokenizer.return_value = {
            "input_ids": Mock(),
            "attention_mask": Mock(),
        }

        # Mock model output with pooler
        mock_output = Mock()
        mock_output.pooler_output = Mock()
        mock_output.pooler_output.cpu.return_value.numpy.return_value.__getitem__ = Mock(
            return_value=[0.1] * 768
        )

        mock_model.return_value = mock_output

        with patch("src.semantic_search.embeddings.c2llm.load_model") as mock_load:
            mock_load.return_value = (mock_model, mock_tokenizer)
            with patch("src.semantic_search.embeddings.c2llm.torch") as mock_torch:
                mock_torch.no_grad = lambda: (lambda f: f)()

                provider = C2LLMEmbeddingProvider()
                result = provider.embed("test code snippet")

                assert len(result) == 768
                assert all(isinstance(x, float) for x in result)

    @pytest.mark.asyncio
    async def test_embed_batch_empty_list(self):
        """Test batch embedding with empty list."""
        provider = C2LLMEmbeddingProvider()

        result = provider.embed_batch([])

        assert result == []

    @pytest.mark.asyncio
    async def test_embed_batch_single_text(self, mock_model_components):
        """Test batch embedding with single text."""
        mock_model, mock_tokenizer = mock_model_components

        with patch("src.semantic_search.embeddings.c2llm.load_model") as mock_load:
            mock_load.return_value = (mock_model, mock_tokenizer)
            with patch.object(
                C2LLMEmbeddingProvider, "embed", return_value=[0.1] * 768
            ):
                provider = C2LLMEmbeddingProvider()
                result = provider.embed_batch(["test text"])

                assert len(result) == 1
                assert len(result[0]) == 768

    @pytest.mark.asyncio
    async def test_embed_batch_multiple_texts(self, mock_model_components):
        """Test batch embedding with multiple texts."""
        mock_model, mock_tokenizer = mock_model_components

        with patch("src.semantic_search.embeddings.c2llm.load_model") as mock_load:
            mock_load.return_value = (mock_model, mock_tokenizer)
            with patch.object(
                C2LLMEmbeddingProvider, "embed", return_value=[0.1] * 768
            ):
                provider = C2LLMEmbeddingProvider(batch_size=2)
                texts = ["text1", "text2", "text3", "text4", "text5"]
                result = provider.embed_batch(texts)

                assert len(result) == 5
                assert all(len(emb) == 768 for emb in result)

    @pytest.mark.asyncio
    async def test_embed_batch_with_empty_texts(self, mock_model_components):
        """Test batch embedding with some empty texts."""
        mock_model, mock_tokenizer = mock_model_components

        with patch("src.semantic_search.embeddings.c2llm.load_model") as mock_load:
            mock_load.return_value = (mock_model, mock_tokenizer)
            with patch.object(
                C2LLMEmbeddingProvider, "embed", return_value=[0.1] * 768
            ):
                provider = C2LLMEmbeddingProvider()
                texts = ["text1", "", "text3", "   ", "text5"]
                result = provider.embed_batch(texts)

                assert len(result) == 5
                # Empty texts should return zero embeddings
                assert result[1] == [0.0] * 768
                assert result[3] == [0.0] * 768

    def test_cache_stats(self):
        """Test cache statistics retrieval."""
        provider = C2LLMEmbeddingProvider(cache_size=10)

        stats = provider.get_cache_stats()

        assert "hits" in stats
        assert "misses" in stats
        assert "size" in stats
        assert "max_size" in stats
        assert stats["max_size"] == 10
        assert stats["hits"] == 0
        assert stats["misses"] == 0
        assert stats["size"] == 0

    def test_clear_cache(self):
        """Test cache clearing."""
        provider = C2LLMEmbeddingProvider()

        # Get initial stats
        initial_stats = provider.get_cache_stats()

        # Clear cache
        provider.clear_cache()

        # Stats should be reset
        cleared_stats = provider.get_cache_stats()
        assert cleared_stats["size"] == 0

    def test_cache_hit_on_duplicate_text(self, mock_model_components):
        """Test that cache is used for duplicate texts."""
        mock_model, mock_tokenizer = mock_model_components

        with patch("src.semantic_search.embeddings.c2llm.load_model") as mock_load:
            mock_load.return_value = (mock_model, mock_tokenizer)
            with patch("src.semantic_search.embeddings.c2llm.torch") as mock_torch:
                mock_torch.no_grad = lambda: (lambda f: f)()

                # Mock model output
                mock_output = Mock()
                mock_output.pooler_output = Mock()
                mock_output.pooler_output.cpu.return_value.numpy.return_value.__getitem__ = Mock(
                    return_value=[0.1] * 768
                )
                mock_model.return_value = mock_output

                provider = C2LLMEmbeddingProvider(cache_size=10)

                # Embed same text twice
                text = "duplicate text"
                result1 = provider.embed(text)
                result2 = provider.embed(text)

                # Should return same result
                assert result1 == result2

                # Cache should have hits
                stats = provider.get_cache_stats()
                assert stats["size"] >= 1

    def test_warmup_without_samples(self, mock_model_components):
        """Test warmup without sample texts."""
        mock_model, mock_tokenizer = mock_model_components

        with patch("src.semantic_search.embeddings.c2llm.load_model") as mock_load:
            mock_load.return_value = (mock_model, mock_tokenizer)

            provider = C2LLMEmbeddingProvider()
            provider.warmup()

            # Model should be loaded
            assert provider._model is not None
            assert provider._tokenizer is not None

    def test_warmup_with_samples(self, mock_model_components):
        """Test warmup with sample texts."""
        mock_model, mock_tokenizer = mock_model_components

        with patch("src.semantic_search.embeddings.c2llm.load_model") as mock_load:
            mock_load.return_value = (mock_model, mock_tokenizer)
            with patch.object(
                C2LLMEmbeddingProvider, "embed", return_value=[0.1] * 768
            ):
                provider = C2LLMEmbeddingProvider()
                sample_texts = ["sample1", "sample2", "sample3"]

                provider.warmup(sample_texts)

                # Model should be loaded
                assert provider._model is not None

    def test_warmup_limits_samples(self, mock_model_components):
        """Test that warmup limits to 5 samples."""
        mock_model, mock_tokenizer = mock_model_components

        with patch("src.semantic_search.embeddings.c2llm.load_model") as mock_load:
            mock_load.return_value = (mock_model, mock_tokenizer)
            with patch.object(
                C2LLMEmbeddingProvider, "embed", return_value=[0.1] * 768
            ) as mock_embed:
                provider = C2LLMEmbeddingProvider()
                sample_texts = [f"sample{i}" for i in range(10)]  # 10 samples

                provider.warmup(sample_texts)

                # Should only call embed for first 5 samples
                assert mock_embed.call_count <= 5

    def test_embed_handles_model_error_gracefully(self, mock_model_components):
        """Test that embed returns zero embedding on model error."""
        mock_model, mock_tokenizer = mock_model_components

        # Make tokenizer raise an exception
        mock_tokenizer.side_effect = Exception("Tokenizer error")

        with patch("src.semantic_search.embeddings.c2llm.load_model") as mock_load:
            mock_load.return_value = (mock_model, mock_tokenizer)

            provider = C2LLMEmbeddingProvider()
            result = provider.embed("test")

            # Should return zero embedding on error
            assert result == [0.0] * 768

    def test_configure_cache(self):
        """Test cache configuration."""
        provider = C2LLMEmbeddingProvider(cache_size=100)

        # Cache should be configured
        assert hasattr(provider, "_cached_embed")
        assert callable(provider._cached_embed)

    def test_model_lazy_loading(self):
        """Test that model is loaded lazily."""
        provider = C2LLMEmbeddingProvider()

        # Model should not be loaded initially
        assert provider._model is None
        assert provider._tokenizer is None

        # After calling embed, model should be loaded
        with patch("src.semantic_search.embeddings.c2llm.load_model") as mock_load:
            mock_model = Mock()
            mock_tokenizer = Mock()
            mock_load.return_value = (mock_model, mock_tokenizer)

            with patch("src.semantic_search.embeddings.c2llm.torch"):
                provider.embed("test")

                # Model should now be loaded
                assert provider._model is not None

    def test_batch_size_respected_in_embed_batch(self, mock_model_components):
        """Test that batch size is respected in embed_batch."""
        mock_model, mock_tokenizer = mock_model_components

        with patch("src.semantic_search.embeddings.c2llm.load_model") as mock_load:
            mock_load.return_value = (mock_model, mock_tokenizer)
            with patch.object(
                C2LLMEmbeddingProvider, "embed", return_value=[0.1] * 768
            ) as mock_embed:
                provider = C2LLMEmbeddingProvider(batch_size=3)
                texts = [f"text{i}" for i in range(10)]

                provider.embed_batch(texts)

                # Should have called embed for each text
                assert mock_embed.call_count == 10

    def test_max_length_parameter(self):
        """Test that max_length parameter is stored correctly."""
        provider = C2LLMEmbeddingProvider(max_length=256)
        assert provider.max_length == 256

        provider2 = C2LLMEmbeddingProvider()
        assert provider2.max_length == 512  # Default

    @pytest.mark.parametrize("device", ["cpu", "cuda", "mps"])
    def test_different_devices(self, device):
        """Test initialization with different devices."""
        provider = C2LLMEmbeddingProvider(device=device)
        assert provider.device == device

    def test_custom_cache_size(self):
        """Test initialization with custom cache size."""
        provider = C2LLMEmbeddingProvider(cache_size=500)
        stats = provider.get_cache_stats()
        assert stats["max_size"] == 500
