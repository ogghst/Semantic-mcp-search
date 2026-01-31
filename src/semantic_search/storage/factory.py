"""
Vector Store Factory

Factory pattern for creating vector store instances.
Supports multiple backends: ChromaDB, FAISS, Milvus, Qdrant.
"""

from typing import Optional
from pathlib import Path

from .base import VectorStore
from .chromadb_store import ChromaDBStore
from ..config import VectorStoreSettings


class VectorStoreFactory:
    """
    Factory for creating vector store instances.

    Supports pluggable backends through configuration.
    Implementations are selected based on the VectorStoreSettings.type.
    """

    @staticmethod
    def create(settings: VectorStoreSettings) -> VectorStore:
        """
        Create a vector store instance based on settings.

        Args:
            settings: Vector store configuration settings

        Returns:
            Configured VectorStore instance

        Raises:
            ValueError: If the vector store type is not supported

        Examples:
            >>> settings = VectorStoreSettings(type="chroma", path="./data")
            >>> store = VectorStoreFactory.create(settings)
        """
        store_type = settings.type.lower()

        # Normalize type names
        type_mapping = {
            "chroma": "chroma",
            "chromadb": "chroma",
            "faiss": "faiss",
            "milvus": "milvus",
            "qdrant": "qdrant",
            "memory": "memory",
        }

        normalized_type = type_mapping.get(store_type, store_type)

        # Create appropriate store instance
        if normalized_type == "chroma":
            return VectorStoreFactory._create_chroma(settings)
        elif normalized_type == "faiss":
            return VectorStoreFactory._create_faiss(settings)
        elif normalized_type == "milvus":
            return VectorStoreFactory._create_milvus(settings)
        elif normalized_type == "qdrant":
            return VectorStoreFactory._create_qdrant(settings)
        elif normalized_type == "memory":
            return VectorStoreFactory._create_memory(settings)
        else:
            supported = list(type_mapping.values())
            raise ValueError(
                f"Unsupported vector store type: {store_type}. "
                f"Supported types: {set(supported)}"
            )

    @staticmethod
    def _create_chroma(settings: VectorStoreSettings) -> ChromaDBStore:
        """Create ChromaDB store instance."""
        persist_dir = Path(settings.persist_directory or settings.path)

        return ChromaDBStore(
            collection_name=settings.collection_name,
            persist_directory=persist_dir
        )

    @staticmethod
    def _create_faiss(settings: VectorStoreSettings) -> VectorStore:
        """Create FAISS store instance."""
        try:
            from .faiss_store import FAISSStore
            return FAISSStore(
                index_path=settings.path,
                dimension=settings.dimension or 1536
            )
        except ImportError:
            raise ImportError(
                "FAISS is not installed. "
                "Install with: pip install faiss-cpu  # or faiss-gpu"
            )

    @staticmethod
    def _create_milvus(settings: VectorStoreSettings) -> VectorStore:
        """Create Milvus store instance."""
        try:
            from .milvus_store import MilvusStore
            return MilvusStore(
                collection_name=settings.collection_name,
                host=settings.host or "localhost",
                port=settings.port or 19530,
                dimension=settings.dimension or 1536
            )
        except ImportError:
            raise ImportError(
                "Milvus client is not installed. "
                "Install with: pip install pymilvus"
            )

    @staticmethod
    def _create_qdrant(settings: VectorStoreSettings) -> VectorStore:
        """Create Qdrant store instance."""
        try:
            from .qdrant_store import QdrantStore
            persist_dir = Path(settings.persist_directory or settings.path)

            return QdrantStore(
                collection_name=settings.collection_name,
                path=persist_dir,
                dimension=settings.dimension or 1536
            )
        except ImportError:
            raise ImportError(
                "Qdrant client is not installed. "
                "Install with: pip install qdrant-client"
            )

    @staticmethod
    def _create_memory(settings: VectorStoreSettings) -> VectorStore:
        """Create in-memory store instance."""
        from .memory_store import MemoryStore
        return MemoryStore(
            distance_metric=settings.distance_metric or "cosine"
        )
