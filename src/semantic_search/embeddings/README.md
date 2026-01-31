# Embeddings Module

Provides embedding generation for code chunks using various backends including local models (C2LLM) and remote APIs (OpenAI).

## Available Providers

### C2LLM (Local)

**Provider Class**: `C2LLMEmbeddingProvider`

**Features**:
- Local execution (no API calls)
- Code-aware embeddings
- LRU caching
- Batch processing
- CPU/GPU support

**Usage**:
```python
from semantic_search.embeddings import C2LLMEmbeddingProvider

provider = C2LLMEmbeddingProvider()
embedding = provider.embed("Your code here")
```

**Documentation**: See [docs/c2llm_provider_guide.md](../../../docs/c2llm_provider_guide.md)

### Remote (OpenAI, etc.)

**Provider Class**: `RemoteEmbedding`

**Features**:
- Support for OpenAI and compatible APIs
- Async embedding generation
- Configurable endpoints

**Usage**:
```python
from semantic_search.embeddings import RemoteEmbedding

provider = RemoteEmbedding(
    api_key="your-api-key",
    endpoint="https://api.openai.com/v1/embeddings",
    model="text-embedding-3-small"
)
```

## Base Classes

### EmbeddingProvider

New abstract base class for synchronous embedding providers.

**Methods**:
- `embed(text: str) -> List[float]`
- `embed_batch(texts: List[str]) -> List[List[float]]`
- `get_dimension() -> int`

### EmbeddingGenerator

Legacy abstract base class for async embedding generators.

**Methods**:
- `async embed(text: str) -> List[float]`
- `async embed_batch(texts: List[str]) -> List[List[float]]`
- `get_dimension() -> int`
- `async embed_query(query: str) -> List[float]`
- `static normalize(embedding: List[float]) -> List[float]`
- `static cosine_similarity(emb1, emb2) -> float`

## Factory Pattern

Use the `EmbeddingProviderFactory` to create providers from configuration:

```python
from semantic_search.embeddings import EmbeddingProviderFactory
from semantic_search.config import EmbeddingsSettings

settings = EmbeddingsSettings(
    provider="c2llm",
    model="codefuse-ai/C2LLM-0.5B",
    device="cpu"
)

provider = EmbeddingProviderFactory.create(settings)
```

## Configuration

Environment variables:

```bash
EMBEDDINGS_PROVIDER=c2llm
EMBEDDINGS_MODEL=codefuse-ai/C2LLM-0.5B
EMBEDDINGS_DEVICE=cpu
EMBEDDINGS_BATCH_SIZE=32
PERFORMANCE_CACHE_SIZE=1000
```

## Adding a New Provider

1. Create a new class inheriting from `EmbeddingProvider`:

```python
from .base import EmbeddingProvider

class MyProvider(EmbeddingProvider):
    def embed(self, text: str) -> List[float]:
        # Implementation
        pass

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        # Implementation
        pass

    def get_dimension(self) -> int:
        # Return embedding dimension
        pass
```

2. Register in factory:

```python
# In factory.py
@staticmethod
def _create_my_provider(settings):
    return MyProvider(...)
```

3. Add to configuration:

```python
# In config.py
allowed_providers = {"openai", "c2llm", "myprovider"}
```

## Testing

Run tests with:

```bash
pytest tests/unit/test_c2llm.py -v
```

## Examples

See the `examples/` directory:
- `c2llm_example.py` - C2LLM provider usage example

## Performance Considerations

### C2LLM Provider

- **First use**: Model download (~1GB) and load time
- **Subsequent uses**: Fast inference with caching
- **Batch processing**: Recommended for multiple texts
- **Cache size**: Adjust based on memory constraints
- **GPU**: Use `device="cuda"` for faster inference (if available)

### Memory Usage

- Model size: ~1GB for C2LLM-0.5B
- Cache: ~8 bytes per dimension * cache_size
- Example: 1000 cached embeddings = 1000 * 768 * 8 ≈ 6MB

## Troubleshooting

### C2LLM not found

```bash
pip install c2llm
```

### Out of memory

Reduce batch size or cache size:

```python
provider = C2LLMEmbeddingProvider(
    batch_size=8,
    cache_size=100
)
```

### Model download fails

Set Hugging Face mirror:

```bash
export HF_ENDPOINT=https://hf-mirror.com
```

## See Also

- [C2LLM Provider Guide](../../../docs/c2llm_provider_guide.md)
- [Configuration](../../config.py)
- [Vector Store](../storage/)
