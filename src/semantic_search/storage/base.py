"""
Base Vector Store

Abstract base class for vector storage implementations.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Dict, Any, Optional


@dataclass
class SearchResult:
    """A search result with metadata."""
    id: str
    content: str
    score: float
    metadata: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "content": self.content,
            "score": self.score,
            "metadata": self.metadata
        }


class VectorStore(ABC):
    """
    Abstract base class for vector storage backends.

    Implementations support various vector databases including
    ChromaDB, FAISS, Weaviate, and Pinecone.
    """

    @abstractmethod
    async def add(
        self,
        id: str,
        embedding: List[float],
        metadata: Dict[str, Any],
        content: str
    ) -> None:
        """
        Add an embedding to the store.

        Args:
            id: Unique identifier
            embedding: Embedding vector
            metadata: Optional metadata dictionary
            content: Original content
        """
        pass

    @abstractmethod
    async def add_batch(
        self,
        ids: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict[str, Any]],
        contents: List[str]
    ) -> None:
        """
        Add multiple embeddings to the store.

        Args:
            ids: List of unique identifiers
            embeddings: List of embedding vectors
            metadatas: List of metadata dictionaries
            contents: List of content strings
        """
        pass

    @abstractmethod
    async def search(
        self,
        query_embedding: List[float],
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[SearchResult]:
        """
        Search for similar embeddings.

        Args:
            query_embedding: Query embedding vector
            limit: Maximum number of results
            filters: Optional metadata filters

        Returns:
            List of search results
        """
        pass

    @abstractmethod
    async def delete(self, id: str) -> None:
        """
        Delete an embedding by ID.

        Args:
            id: Unique identifier
        """
        pass

    @abstractmethod
    async def delete_by_metadata(self, metadata: Dict[str, Any]) -> None:
        """
        Delete embeddings matching metadata criteria.

        Args:
            metadata: Metadata filter criteria
        """
        pass

    @abstractmethod
    async def get(self, id: str) -> Optional[SearchResult]:
        """
        Get an embedding by ID.

        Args:
            id: Unique identifier

        Returns:
            SearchResult or None if not found
        """
        pass

    @abstractmethod
    async def persist(self) -> None:
        """Persist the store to disk."""
        pass

    @abstractmethod
    async def count(self) -> int:
        """
        Get the total number of embeddings in the store.

        Returns:
            Count of embeddings
        """
        pass

    @abstractmethod
    async def clear(self) -> None:
        """Clear all embeddings from the store."""
        pass
