"""
Remote Embeddings

Embedding generation using remote APIs such as OpenAI.
"""

from typing import List
import os

from .base import EmbeddingGenerator


class RemoteEmbedding(EmbeddingGenerator):
    """
    Remote API-based embedding generator.

    Supports OpenAI and compatible APIs for generating embeddings.
    """

    def __init__(
        self,
        api_key: str = None,
        endpoint: str = "https://api.openai.com/v1/embeddings",
        model: str = "text-embedding-3-small",
        batch_size: int = 100
    ):
        """
        Initialize remote embedding generator.

        Args:
            api_key: API key (or use OPENAI_API_KEY env var)
            endpoint: API endpoint URL
            model: Model name
            batch_size: Batch size for API requests
        """
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self.endpoint = endpoint
        self.model = model
        self.batch_size = batch_size
        self._dimension = None

        if not self.api_key:
            raise ValueError(
                "API key must be provided or set OPENAI_API_KEY environment variable"
            )

    async def embed(self, text: str) -> List[float]:
        """
        Generate embedding for a single text.

        Args:
            text: Input text

        Returns:
            Embedding vector
        """
        embeddings = await self.embed_batch([text])
        return embeddings[0]

    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts.

        Args:
            texts: List of input texts

        Returns:
            List of embedding vectors
        """
        import aiohttp

        embeddings = []

        # Process in batches
        for i in range(0, len(texts), self.batch_size):
            batch_texts = texts[i:i + self.batch_size]

            # Make API request
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            data = {
                "input": batch_texts,
                "model": self.model
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.endpoint,
                    headers=headers,
                    json=data
                ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        raise Exception(f"API error: {error_text}")

                    result = await response.json()

            # Extract embeddings
            for item in result["data"]:
                embedding = item["embedding"]
                normalized = self.normalize(embedding)
                embeddings.append(normalized)

            # Store dimension from first response
            if embeddings and not self._dimension:
                self._dimension = len(embeddings[0])

        return embeddings

    def get_dimension(self) -> int:
        """
        Get the dimension of the embedding vectors.

        Returns:
            Embedding dimension (1536 for text-embedding-3-small)
        """
        if self._dimension is None:
            # Default dimension for text-embedding-3-small
            return 1536
        return self._dimension
