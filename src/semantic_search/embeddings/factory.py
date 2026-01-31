"""
Embedding Provider Factory

Factory pattern for creating embedding provider instances.
Supports multiple providers: C2LLM, OpenAI, Cohere, HuggingFace.
"""

from typing import Optional

from .base import EmbeddingGenerator, EmbeddingProvider
from .c2llm import C2LLMEmbedding, C2LLMEmbeddingProvider
from .remote import RemoteEmbedding
from ..config import EmbeddingsSettings


class EmbeddingProviderFactory:
    """
    Factory for creating embedding provider instances.

    Supports pluggable providers through configuration.
    Implementations are selected based on the EmbeddingsSettings.provider.
    """

    @staticmethod
    def create(settings: EmbeddingsSettings) -> EmbeddingGenerator:
        """
        Create an embedding provider instance based on settings.

        Args:
            settings: Embeddings configuration settings

        Returns:
            Configured EmbeddingGenerator instance

        Raises:
            ValueError: If the provider type is not supported

        Examples:
            >>> settings = EmbeddingsSettings(provider="openai")
            >>> provider = EmbeddingProviderFactory.create(settings)
        """
        provider = settings.provider.lower()

        # Normalize provider names
        provider_mapping = {
            "openai": "openai",
            "azure": "azure",
            "c2llm": "c2llm",
            "huggingface": "huggingface",
            "sentence-transformers": "sentence-transformers",
            "cohere": "cohere",
        }

        normalized_provider = provider_mapping.get(provider, provider)

        # Create appropriate provider instance
        if normalized_provider == "openai":
            return EmbeddingProviderFactory._create_openai(settings)
        elif normalized_provider == "azure":
            return EmbeddingProviderFactory._create_azure(settings)
        elif normalized_provider == "c2llm":
            return EmbeddingProviderFactory._create_c2llm(settings)
        elif normalized_provider == "huggingface":
            return EmbeddingProviderFactory._create_huggingface(settings)
        elif normalized_provider == "sentence-transformers":
            return EmbeddingProviderFactory._create_sentence_transformers(settings)
        elif normalized_provider == "cohere":
            return EmbeddingProviderFactory._create_cohere(settings)
        else:
            supported = list(provider_mapping.values())
            raise ValueError(
                f"Unsupported embedding provider: {provider}. "
                f"Supported providers: {set(supported)}"
            )

    @staticmethod
    def _create_openai(settings: EmbeddingsSettings) -> RemoteEmbedding:
        """Create OpenAI embedding provider."""
        api_key = settings.api_key
        endpoint = settings.base_url or "https://api.openai.com/v1/embeddings"
        model = settings.model or "text-embedding-3-small"

        return RemoteEmbedding(
            api_key=api_key,
            endpoint=endpoint,
            model=model,
            batch_size=settings.batch_size
        )

    @staticmethod
    def _create_azure(settings: EmbeddingsSettings) -> RemoteEmbedding:
        """Create Azure OpenAI embedding provider."""
        if not settings.base_url:
            raise ValueError("Azure OpenAI requires base_url to be set")

        api_key = settings.api_key
        endpoint = f"{settings.base_url}/openai/deployments/{settings.model}/embeddings?api-version=2023-05-15"

        return RemoteEmbedding(
            api_key=api_key,
            endpoint=endpoint,
            model=settings.model,
            batch_size=settings.batch_size
        )

    @staticmethod
    def _create_c2llm(settings: EmbeddingsSettings) -> C2LLMEmbeddingProvider:
        """Create C2LLM embedding provider."""
        model_name = settings.model or "codefuse-ai/C2LLM-0.5B"
        device = settings.device or "cpu"

        return C2LLMEmbeddingProvider(
            model_name=model_name,
            device=device,
            batch_size=settings.batch_size,
            cache_size=getattr(settings, "cache_size", 1000),
        )

    @staticmethod
    def _create_huggingface(settings: EmbeddingsSettings) -> EmbeddingGenerator:
        """Create HuggingFace embedding provider."""
        try:
            from .huggingface import HuggingFaceEmbedding
            model_name = settings.model or "sentence-transformers/all-MiniLM-L6-v2"
            device = settings.device or "cpu"

            return HuggingFaceEmbedding(
                model_name=model_name,
                device=device,
                batch_size=settings.batch_size
            )
        except ImportError:
            raise ImportError(
                "HuggingFace transformers is not installed. "
                "Install with: pip install transformers sentence-transformers torch"
            )

    @staticmethod
    def _create_sentence_transformers(settings: EmbeddingsSettings) -> EmbeddingGenerator:
        """Create Sentence Transformers embedding provider."""
        try:
            from .sentence_transformers import SentenceTransformerEmbedding
            model_name = settings.model or "sentence-transformers/all-MiniLM-L6-v2"
            device = settings.device or "cpu"

            return SentenceTransformerEmbedding(
                model_name=model_name,
                device=device,
                batch_size=settings.batch_size
            )
        except ImportError:
            raise ImportError(
                "Sentence Transformers is not installed. "
                "Install with: pip install sentence-transformers"
            )

    @staticmethod
    def _create_cohere(settings: EmbeddingsSettings) -> EmbeddingGenerator:
        """Create Cohere embedding provider."""
        try:
            from .cohere import CohereEmbedding
            api_key = settings.api_key
            model = settings.model or "embed-english-v3.0"

            return CohereEmbedding(
                api_key=api_key,
                model=model,
                batch_size=settings.batch_size
            )
        except ImportError:
            raise ImportError(
                "Cohere SDK is not installed. "
                "Install with: pip install cohere"
            )
