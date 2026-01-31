# C2LLM Embedding Provider Guide

## Overview

The `C2LLMEmbeddingProvider` is a local embedding provider that uses the C2LLM (Code Contrastive Language Model) library for efficient CPU-based code-aware embeddings.

## Features

- **Local Execution**: Runs entirely on your machine, no API calls needed
- **Code-Aware**: Specifically trained on code corpora for better code understanding
- **Efficient CPU Inference**: Optimized for CPU execution
- **LRU Caching**: Automatic caching of embeddings to avoid recomputation
- **Batch Processing**: Efficient handling of multiple texts
- **Lazy Loading**: Model loads on first use, not during initialization
- **Configurable**: Supports multiple models and configurations

## Installation

```bash
pip install c2llm
```

## Basic Usage

### Direct Instantiation

```python
from semantic_search.embeddings import C2LLMEmbeddingProvider

# Create provider with default settings
provider = C2LLMEmbeddingProvider()

# Embed a single text
text = "def hello_world():\n    print('Hello, World!')"
embedding = provider.embed(text)

print(f"Embedding dimension: {len(embedding)}")  # 768
```

### Using the Factory Pattern

```python
from semantic_search.embeddings import EmbeddingProviderFactory
from semantic_search.config import EmbeddingsSettings

# Configure settings
settings = EmbeddingsSettings(
    provider="c2llm",
    model="codefuse-ai/C2LLM-0.5B",
    device="cpu",
    batch_size=32,
)

# Create provider via factory
provider = EmbeddingProviderFactory.create(settings)
embedding = provider.embed("Your code here")
```

### Batch Embedding

```python
provider = C2LLMEmbeddingProvider(batch_size=32)

code_snippets = [
    "def add(a, b): return a + b",
    "class Calculator:\n    def add(self, a, b): return a + b",
    "import numpy as np\n\nx = np.array([1, 2, 3])",
]

embeddings = provider.embed_batch(code_snippets)
print(f"Generated {len(embeddings)} embeddings")
```

## Configuration Options

### Initialization Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `model_name` | str | `"codefuse-ai/C2LLM-0.5B"` | Model name or path |
| `device` | str | `"cpu"` | Device for inference (`"cpu"` or `"cuda"`) |
| `batch_size` | int | `32` | Batch size for processing |
| `cache_size` | int | `1000` | Maximum number of cached embeddings |
| `max_length` | int | `512` | Maximum sequence length |

### Environment Variables

```bash
# .env file
EMBEDDINGS_PROVIDER=c2llm
EMBEDDINGS_MODEL=codefuse-ai/C2LLM-0.5B
EMBEDDINGS_DEVICE=cpu
EMBEDDINGS_BATCH_SIZE=32
PERFORMANCE_CACHE_SIZE=1000
```

## Advanced Features

### Cache Management

```python
provider = C2LLMEmbeddingProvider(cache_size=500)

# Check cache statistics
stats = provider.get_cache_stats()
print(f"Cache hits: {stats['hits']}")
print(f"Cache misses: {stats['misses']}")
print(f"Cache size: {stats['size']}/{stats['max_size']}")

# Clear cache when needed
provider.clear_cache()
```

### Model Warmup

```python
provider = C2LLMEmbeddingProvider()

# Warmup with sample texts (optional)
sample_texts = [
    "def function():",
    "class MyClass:",
    "import module",
]

provider.warmup(sample_texts)
# Model is now loaded and ready for fast inference
```

### Custom Model

```python
# Use a different C2LLM model
provider = C2LLMEmbeddingProvider(
    model_name="custom/model-path",
    device="cuda",  # Use GPU if available
    max_length=1024,  # Longer sequences
)
```

## Performance Tips

1. **Use Batch Processing**: Always use `embed_batch()` for multiple texts
2. **Enable Caching**: Cache is enabled by default, ensure `cache_size` is appropriate
3. **Warmup**: Call `warmup()` during application startup to avoid first-request latency
4. **Batch Size**: Adjust `batch_size` based on your available memory
5. **Device**: Use `"cuda"` if you have a compatible GPU for faster inference

## Error Handling

```python
from semantic_search.embeddings import C2LLMEmbeddingProvider

try:
    provider = C2LLMEmbeddingProvider()
    embedding = provider.embed("code here")
except ImportError as e:
    print(f"C2LLM library not installed: {e}")
except RuntimeError as e:
    print(f"Model loading failed: {e}")
```

## Integration with Vector Store

```python
from semantic_search.embeddings import C2LLMEmbeddingProvider
from semantic_search.storage import ChromaDBVectorStore

# Create embedding provider
provider = C2LLMEmbeddingProvider()

# Create vector store
vector_store = ChromaDBVectorStore(
    collection_name="codebase",
    embedding_function=provider.embed,
)

# Add documents
documents = ["code snippet 1", "code snippet 2", "code snippet 3"]
vector_store.add_documents(documents)

# Search
query = "how to add two numbers"
results = vector_store.search(query, n_results=5)
```

## Model Information

### Default Model: codefuse-ai/C2LLM-0.5B

- **Parameters**: 0.5B
- **Embedding Dimension**: 768
- **Max Sequence Length**: 512
- **Training Data**: Code corpora
- **Rank**: #1 under 1B on MTEB-Code benchmark

### Model Download

On first use, the model is automatically downloaded from Hugging Face and cached locally. The model size is approximately 1GB.

Cache location: `~/.cache/huggingface/` (or `TRANSFORMERS_CACHE` environment variable)

## Troubleshooting

### ImportError: c2llm library is required

```bash
pip install c2llm
```

### Out of Memory

Reduce batch size:
```python
provider = C2LLMEmbeddingProvider(batch_size=8)
```

### Slow Inference

- Use GPU if available: `device="cuda"`
- Increase batch size for better throughput
- Ensure caching is enabled

### Model Download Fails

Set mirror for Hugging Face:
```bash
export HF_ENDPOINT=https://hf-mirror.com
```

## API Reference

### C2LLMEmbeddingProvider

```python
class C2LLMEmbeddingProvider(EmbeddingProvider):
    def __init__(
        self,
        model_name: Optional[str] = None,
        device: str = "cpu",
        batch_size: int = 32,
        cache_size: int = 1000,
        max_length: int = 512,
    ): ...

    def embed(self, text: str) -> List[float]: ...
    def embed_batch(self, texts: List[str]) -> List[List[float]]: ...
    def get_dimension(self) -> int: ...
    def clear_cache(self) -> None: ...
    def get_cache_stats(self) -> dict: ...
    def warmup(self, sample_texts: Optional[List[str]] = None) -> None: ...
    def is_available(self) -> bool: ...
```

## See Also

- [ARCHITECTURE.md](../../ARCHITECTURE.md) - Overall system architecture
- [Embeddings Module](../README.md) - Other embedding providers
- [Configuration Guide](../config/README.md) - Configuration options
