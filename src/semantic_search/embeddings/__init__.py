"""
Embeddings Module

Provides embedding generation for code chunks using various
backends including C2LLM, OpenAI, and remote services.
"""

from .base import EmbeddingGenerator, EmbeddingProvider
from .c2llm import C2LLMEmbedding, C2LLMEmbeddingProvider
from .remote import RemoteEmbedding
from .factory import EmbeddingProviderFactory

__all__ = [
    "EmbeddingGenerator",
    "EmbeddingProvider",
    "C2LLMEmbedding",
    "C2LLMEmbeddingProvider",
    "RemoteEmbedding",
    "EmbeddingProviderFactory",
]
