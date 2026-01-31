# ADR-002: Embedding Provider Strategy

## Status
Accepted

## Context
The semantic search system requires high-quality code embeddings to understand programming language syntax, semantics, and patterns. Several embedding options exist:

### Provider Options

**Local Models:**
- **C2LLM-0.5B**: Code-specialized, ranks #1 under 1B params on MTEB-Code, ~100MB model
- **CodeBERT**: Microsoft's code-aware model, 768 dimensions
- **StarCoder**: Large code model, good embeddings but heavy
- **Sentence Transformers**: General-purpose, less code-aware

**Cloud APIs:**
- **OpenAI text-embedding-3-small**: 1536 dimensions, $0.02/1M tokens, high quality
- **OpenAI text-embedding-3-large**: 3072 dimensions, $0.13/1M tokens, best quality
- **Cohere embed-v3**: 1024 dimensions, good multilingual support
- **Azure OpenAI**: Same as OpenAI but with data residency

### Requirements
1. **Code-aware**: Must understand programming language syntax and semantics
2. **Privacy**: Local-first preference for sensitive codebases
3. **Cost**: Minimize API costs for large codebases
4. **Performance**: Fast embedding generation for incremental indexing
5. **Quality**: High relevance for semantic code search
6. **Flexibility**: Allow users to choose based on their constraints

## Decision
Implement a **Pluggable Embedding Provider Architecture** using the **Strategy Pattern** with **C2LLM-0.5B as the default local model**.

### Architecture

```python
from abc import ABC, abstractmethod

class EmbeddingGenerator(ABC):
    """Abstract interface for embedding providers."""

    @abstractmethod
    async def embed(self, text: str) -> List[float]:
        """Generate embedding for a single text."""

    @abstractmethod
    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts."""

    @abstractmethod
    def get_dimension(self) -> int:
        """Get the dimension of the embedding vectors."""
```

### Factory Pattern

```python
class EmbeddingProviderFactory:
    """Factory for creating embedding provider instances."""

    @staticmethod
    def create(settings: EmbeddingsSettings) -> EmbeddingGenerator:
        provider = settings.provider.lower()

        if provider == "c2llm":
            return C2LLMEmbedding(...)
        elif provider == "openai":
            return RemoteEmbedding(...)  # OpenAI
        elif provider == "cohere":
            return CohereEmbedding(...)
        # ...
```

### Configuration

```bash
# .env
EMBEDDINGS_PROVIDER=c2llm  # or openai, cohere, huggingface
EMBEDDINGS_MODEL=codefuse-ai/C2LLM-0.5B
EMBEDDINGS_DEVICE=cpu  # or cuda, mps
EMBEDDINGS_BATCH_SIZE=32
```

## Alternatives Considered

### Alternative 1: OpenAI-Only Approach
**Pros:**
- Highest quality embeddings
- No local model management
- Simple implementation

**Cons:**
- Requires API key (friction)
- Network dependency (violates local-first)
- Ongoing costs at scale
- Privacy concerns (sending code to cloud)
- Offline mode unavailable

**Rejected:** Violates core "local-first" and "offline capability" requirements.

### Alternative 2: General-Purpose Local Model (all-MiniLM-L6-v2)
**Pros:**
- Small model (80MB)
- Fast inference
- Good for general text

**Cons:**
- Not code-aware
- Poor performance on code snippets
- Doesn't understand syntax/semantics
- Lower search relevance

**Rejected:** Fails "code-aware" requirement - general models don't understand code structure.

### Alternative 3: Hybrid Approach (Local + Cloud)
**Pros:**
- Best of both worlds
- Cloud for quality, local for privacy

**Cons:**
- Complex logic
- Inconsistent embeddings (different models)
- Harder to maintain
- User confusion

**Rejected**: Adds complexity without clear benefit. Let users choose one strategy.

### Alternative 4: Custom Model Training
**Pros:**
- Optimized for specific use case
- Full control

**Cons:**
- High development cost
- Ongoing maintenance
- Requires training data and infrastructure
- Time to implement

**Rejected:** Excessive effort for initial version. C2LLM is already code-optimized.

## Consequences

### Positive
- **Privacy**: Local model keeps code on user's machine
- **Cost**: No API fees for embedding generation
- **Offline**: Works without internet connection
- **Code-aware**: C2LLM specifically trained on code corpora
- **Flexibility**: Users can upgrade to cloud providers if needed
- **Performance**: Local inference eliminates network latency
- **Quality**: C2LLM ranks #1 under 1B params on MTEB-Code benchmark

### Negative
- **Initial download**: Need to download ~100MB model
- **Hardware dependency**: CPU performance affects speed (GPU option available)
- **Model management**: Need to handle model updates and storage
- **Dimension size**: 768 dims vs OpenAI's 1536 (may affect precision)
- **Support burden**: Need to maintain multiple provider implementations

### Mitigations
- Cache model locally after first download
- Provide GPU acceleration (CUDA/MPS) for faster inference
- Batch embedding generation for efficiency
- Document hardware recommendations
- Provide clear migration path to cloud providers if needed
- Comprehensive provider comparison in documentation

## Provider Comparison

| Provider | Model | Dimension | Cost | Latency | Privacy | Code-Aware |
|----------|-------|-----------|------|---------|---------|------------|
| **C2LLM** (default) | codefuse-ai/C2LLM-0.5B | 768 | Free | ~50ms (CPU) | Full | Yes |
| OpenAI | text-embedding-3-small | 1536 | $0.02/1M tokens | ~200ms | Cloud | Partial |
| OpenAI | text-embedding-3-large | 3072 | $0.13/1M tokens | ~300ms | Cloud | Partial |
| Cohere | embed-english-v3.0 | 1024 | $0.10/1M tokens | ~200ms | Cloud | Partial |
| CodeBERT | microsoft/codebert-base | 768 | Free | ~80ms (CPU) | Full | Yes |

## Implementation Notes

### Default Provider: C2LLM-0.5B
- **Why**: Best code-aware model under 1B parameters
- **Size**: ~100MB (reasonable download)
- **Performance**: Ranks #1 on MTEB-Code leaderboard (<1B category)
- **License**: Apache 2.0 (permissive)
- **Inference**: Works on CPU, supports CUDA/MPS acceleration

### Embedding Normalization
All providers must L2-normalize embeddings for consistent cosine similarity:
```python
def normalize(embedding: List[float]) -> List[float]:
    """L2-normalize embedding vector."""
    arr = np.array(embedding)
    norm = np.linalg.norm(arr)
    return (arr / norm).tolist()
```

### Batch Processing
Providers should implement efficient batch processing:
```python
async def embed_batch(self, texts: List[str]) -> List[List[float]]:
    """Process multiple texts in batches for efficiency."""
    # Default batch size: 32 for local, 100 for cloud
```

### Dimension Handling
Different providers produce different dimensions:
- C2LLM: 768
- OpenAI small: 1536
- OpenAI large: 3072
- Cohere: 1024

The vector store must handle variable dimensions or require re-indexing when changing providers.

## Migration Path

Users can switch providers by:
1. Changing `EMBEDDINGS_PROVIDER` in `.env`
2. Clearing existing vector store: `VECTORSTORE_PATH=./data/new_store`
3. Re-indexing codebase with new embeddings

The system will detect dimension mismatch and warn user to re-index.

## References
- [ARCHITECTURE.md](/home/nicola/dev/Semantic-mcp-search/ARCHITECTURE.md) - Section 3.4: Pluggable Embedding Service
- [Factory Pattern Implementation](/home/nicola/dev/Semantic-mcp-search/src/semantic_search/embeddings/factory.py)
- [EmbeddingGenerator Interface](/home/nicola/dev/Semantic-mcp-search/src/semantic_search/embeddings/base.py)
- [C2LLM Model Card](https://huggingface.co/codefuse-ai/C2LLM-0.5B)
- [MTEB-Code Leaderboard](https://huggingface.co/spaces/mteb/leaderboard)
