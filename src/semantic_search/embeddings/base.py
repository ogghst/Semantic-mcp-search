"""
Base Embedding Provider Abstract Class

Defines the interface for all embedding providers in the semantic search system.
"""

from abc import ABC, abstractmethod
from typing import List, Union
import numpy as np


class EmbeddingProvider(ABC):
    """
    Abstract base class for embedding providers.

    All embedding providers must implement these methods to ensure
    compatibility with the vector store and search pipeline.
    """

    @abstractmethod
    def embed(self, text: str) -> List[float]:
        """
        Generate embedding for a single text.

        Args:
            text: Input text to embed

        Returns:
            Embedding vector as list of floats

        Raises:
            ValueError: If text is empty or invalid
            RuntimeError: If embedding generation fails
        """
        pass

    @abstractmethod
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts.

        This method should handle batching efficiently for better performance.

        Args:
            texts: List of input texts to embed

        Returns:
            List of embedding vectors (one per input text)

        Raises:
            ValueError: If texts list is empty
            RuntimeError: If embedding generation fails
        """
        pass

    @abstractmethod
    def get_dimension(self) -> int:
        """
        Get the dimension of the embedding vectors.

        Returns:
            Embedding dimension (positive integer)
        """
        pass


class EmbeddingGenerator(ABC):
    """
    Abstract base class for embedding generators.

    Implementations support different embedding backends
    including local models (C2LLM) and remote APIs (OpenAI).
    """

    @abstractmethod
    async def embed(self, text: str) -> List[float]:
        """
        Generate embedding for a single text.

        Args:
            text: Input text

        Returns:
            Embedding vector as list of floats
        """
        pass

    @abstractmethod
    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts.

        Args:
            texts: List of input texts

        Returns:
            List of embedding vectors
        """
        pass

    @abstractmethod
    def get_dimension(self) -> int:
        """
        Get the dimension of the embedding vectors.

        Returns:
            Embedding dimension
        """
        pass

    async def embed_query(self, query: str) -> List[float]:
        """
        Generate embedding for a search query.

        Default implementation calls `embed()`, but subclasses
        may override for query-specific processing.

        Args:
            query: Search query text

        Returns:
            Embedding vector
        """
        return await self.embed(query)

    @staticmethod
    def normalize(embedding: List[float]) -> List[float]:
        """
        L2-normalize an embedding vector.

        Args:
            embedding: Embedding vector

        Returns:
            Normalized embedding vector
        """
        arr = np.array(embedding)
        norm = np.linalg.norm(arr)
        if norm == 0:
            return embedding
        return (arr / norm).tolist()

    @staticmethod
    def cosine_similarity(
        embedding1: List[float],
        embedding2: List[float]
    ) -> float:
        """
        Calculate cosine similarity between two embeddings.

        Args:
            embedding1: First embedding vector
            embedding2: Second embedding vector

        Returns:
            Cosine similarity score (-1 to 1)
        """
        arr1 = np.array(embedding1)
        arr2 = np.array(embedding2)

        dot_product = np.dot(arr1, arr2)
        norm1 = np.linalg.norm(arr1)
        norm2 = np.linalg.norm(arr2)

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return float(dot_product / (norm1 * norm2))
