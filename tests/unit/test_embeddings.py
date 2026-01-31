"""
Unit tests for embedding generators.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch

from src.semantic_search.embeddings.base import EmbeddingGenerator
from src.semantic_search.embeddings.c2llm import C2LLMEmbedding
from src.semantic_search.embeddings.remote import RemoteEmbedding


class MockEmbeddingGenerator(EmbeddingGenerator):
    """Mock embedding generator for testing."""

    def __init__(self, dimension: int = 768):
        self.dimension = dimension

    async def embed(self, text: str) -> list:
        """Return a mock embedding."""
        return [0.1] * self.dimension

    async def embed_batch(self, texts: list) -> list:
        """Return mock embeddings."""
        return [[0.1] * self.dimension for _ in texts]

    def get_dimension(self) -> int:
        """Return the dimension."""
        return self.dimension


class TestEmbeddingGenerator:
    """Test cases for EmbeddingGenerator base class."""

    @pytest.fixture
    def mock_generator(self) -> MockEmbeddingGenerator:
        """Create a mock embedding generator."""
        return MockEmbeddingGenerator(dimension=768)

    @pytest.mark.asyncio
    async def test_embed(self, mock_generator: MockEmbeddingGenerator):
        """Test embedding a single text."""
        embedding = await mock_generator.embed("test text")

        assert len(embedding) == 768
        assert all(isinstance(x, float) for x in embedding)

    @pytest.mark.asyncio
    async def test_embed_batch(self, mock_generator: MockEmbeddingGenerator):
        """Test embedding multiple texts."""
        texts = ["text1", "text2", "text3"]
        embeddings = await mock_generator.embed_batch(texts)

        assert len(embeddings) == 3
        assert all(len(emb) == 768 for emb in embeddings)

    def test_get_dimension(self, mock_generator: MockEmbeddingGenerator):
        """Test getting the dimension."""
        assert mock_generator.get_dimension() == 768

    @pytest.mark.asyncio
    async def test_embed_query(self, mock_generator: MockEmbeddingGenerator):
        """Test embedding a query."""
        embedding = await mock_generator.embed_query("search query")

        assert len(embedding) == 768

    def test_normalize(self):
        """Test L2 normalization."""
        embedding = [3.0, 4.0]  # Norm should be 5
        normalized = EmbeddingGenerator.normalize(embedding)

        # Check that norm is approximately 1
        import numpy as np
        norm = np.linalg.norm(np.array(normalized))
        assert abs(norm - 1.0) < 0.0001

    def test_cosine_similarity(self):
        """Test cosine similarity calculation."""
        embedding1 = [1.0, 0.0, 0.0]
        embedding2 = [0.0, 1.0, 0.0]
        embedding3 = [1.0, 0.0, 0.0]

        # Orthogonal vectors should have similarity 0
        sim1 = EmbeddingGenerator.cosine_similarity(embedding1, embedding2)
        assert abs(sim1 - 0.0) < 0.0001

        # Identical vectors should have similarity 1
        sim2 = EmbeddingGenerator.cosine_similarity(embedding1, embedding3)
        assert abs(sim2 - 1.0) < 0.0001


class TestC2LLMEmbedding:
    """Test cases for C2LLMEmbedding."""

    def test_init_requires_transformers(self):
        """Test that initialization fails without transformers."""
        with patch.dict('sys.modules', {'transformers': None}):
            with pytest.raises(ImportError):
                C2LLMEmbedding()


class TestRemoteEmbedding:
    """Test cases for RemoteEmbedding."""

    def test_init_requires_api_key(self):
        """Test that initialization fails without API key."""
        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(ValueError):
                RemoteEmbedding(api_key=None)

    @pytest.mark.asyncio
    async def test_embed_batch_api_call(self):
        """Test that embed_batch makes correct API calls."""
        import aiohttp

        embedding = RemoteEmbedding(
            api_key="test_key",
            endpoint="https://api.example.com/embeddings",
            model="test-model"
        )

        # Mock the HTTP response
        mock_response = Mock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={
            "data": [
                {"embedding": [0.1] * 1536},
                {"embedding": [0.2] * 1536}
            ]
        })

        with patch('aiohttp.ClientSession') as mock_session:
            mock_post = AsyncMock(return_value=mock_response)
            mock_session.return_value.__aenter__.return_value.post = mock_post

            embeddings = await embedding.embed_batch(["text1", "text2"])

            assert len(embeddings) == 2
            assert len(embeddings[0]) == 1536
