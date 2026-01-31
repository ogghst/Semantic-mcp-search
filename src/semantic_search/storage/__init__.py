"""
Storage Module

Provides vector storage backends for storing and searching
code embeddings using ChromaDB and other vector databases.
"""

from .base import VectorStore, SearchResult
from .chromadb_store import ChromaDBStore
from .factory import VectorStoreFactory

__all__ = [
    "VectorStore",
    "SearchResult",
    "ChromaDBStore",
    "VectorStoreFactory",
]
