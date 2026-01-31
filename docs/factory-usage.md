# Factory Patterns Usage Examples

This document demonstrates how to use the factory patterns for creating vector stores and embedding providers.

## VectorStoreFactory Usage

### Basic Usage

```python
from pathlib import Path
from semantic_search.config import VectorStoreSettings
from semantic_search.storage import VectorStoreFactory

# Configure vector store
settings = VectorStoreSettings(
    type="chroma",  # or "faiss", "milvus", "qdrant", "memory"
    path="./data/vectorstore",
    collection_name="semantic_search"
)

# Create vector store instance
store = VectorStoreFactory.create(settings)

# Use the store
await store.add(
    id="doc1",
    embedding=[0.1, 0.2, 0.3, ...],
    metadata={"filepath": "src/main.py", "language": "python"},
    content="def hello(): pass"
)

results = await store.search(
    query_embedding=[0.1, 0.2, 0.3, ...],
    limit=10,
    filters={"language": "python"}
)
```

### Configuration via Environment Variables

```bash
# .env file
VECTORSTORE_TYPE=chroma
VECTORSTORE_PATH=./data/vectorstore
VECTORSTORE_COLLECTION=semantic_search
```

```python
from semantic_search.config import get_settings
from semantic_search.storage import VectorStoreFactory

# Load from environment
settings = get_settings().vectorstore
store = VectorStoreFactory.create(settings)
```

### Different Backends

```python
# ChromaDB (default, local persistent)
chroma_settings = VectorStoreSettings(type="chroma", path="./data/chroma")
chroma_store = VectorStoreFactory.create(chroma_settings)

# FAISS (in-memory, fast)
faiss_settings = VectorStoreSettings(type="faiss", path="./data/faiss")
faiss_store = VectorStoreFactory.create(faiss_settings)

# In-memory (for testing)
memory_settings = VectorStoreSettings(type="memory")
memory_store = VectorStoreFactory.create(memory_settings)
```

## EmbeddingProviderFactory Usage

### Basic Usage

```python
from semantic_search.config import EmbeddingsSettings
from semantic_search.embeddings import EmbeddingProviderFactory

# Configure embedding provider
settings = EmbeddingsSettings(
    provider="c2llm",  # or "openai", "cohere", "huggingface"
    model="codefuse-ai/C2LLM-0.5B",
    device="cpu",
    batch_size=32
)

# Create provider instance
provider = EmbeddingProviderFactory.create(settings)

# Generate embeddings
embedding = await provider.embed("def hello(): pass")
print(f"Dimension: {len(embedding)}")  # 768 for C2LLM

# Batch processing
embeddings = await provider.embed_batch([
    "def foo(): pass",
    "class Bar: pass",
    "import os"
])
```

### Configuration via Environment Variables

```bash
# .env file
EMBEDDINGS_PROVIDER=c2llm
EMBEDDINGS_MODEL=codefuse-ai/C2LLM-0.5B
EMBEDDINGS_DEVICE=cpu
EMBEDDINGS_BATCH_SIZE=32
```

```python
from semantic_search.config import get_settings
from semantic_search.embeddings import EmbeddingProviderFactory

# Load from environment
settings = get_settings().embeddings
provider = EmbeddingProviderFactory.create(settings)
```

### Different Providers

```python
# C2LLM (default, local code-aware)
c2llm_settings = EmbeddingsSettings(
    provider="c2llm",
    model="microsoft/codebert-base"
)
c2llm_provider = EmbeddingProviderFactory.create(c2llm_settings)

# OpenAI (cloud, high quality)
openai_settings = EmbeddingsSettings(
    provider="openai",
    model="text-embedding-3-small",
    api_key="sk-..."
)
openai_provider = EmbeddingProviderFactory.create(openai_settings)

# Cohere (cloud, multilingual)
cohere_settings = EmbeddingsSettings(
    provider="cohere",
    model="embed-english-v3.0",
    api_key="..."
)
cohere_provider = EmbeddingProviderFactory.create(cohere_settings)
```

## Complete Example: Indexing and Searching

```python
import asyncio
from semantic_search.config import get_settings
from semantic_search.storage import VectorStoreFactory
from semantic_search.embeddings import EmbeddingProviderFactory
from semantic_search.processing import ASTChunker

async def main():
    # Load configuration
    settings = get_settings()

    # Create components via factories
    store = VectorStoreFactory.create(settings.vectorstore)
    provider = EmbeddingProviderFactory.create(settings.embeddings)
    chunker = ASTChunker(language="python")

    # Read and chunk code
    code = Path("src/main.py").read_text()
    chunks = chunker.chunk(code, "src/main.py")

    # Generate embeddings and index
    for chunk in chunks:
        embedding = await provider.embed(chunk.text)
        await store.add(
            id=f"{chunk.filepath}:{chunk.start_line}-{chunk.end_line}",
            embedding=embedding,
            metadata={
                "filepath": chunk.filepath,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
                "language": chunk.language,
                "node_type": chunk.node_type
            },
            content=chunk.text
        )

    # Search
    query = "authentication middleware"
    query_embedding = await provider.embed_query(query)
    results = await store.search(
        query_embedding=query_embedding,
        limit=5,
        filters={"language": "python"}
    )

    for result in results:
        print(f"[{result.score:.2f}] {result.metadata['filepath']}")
        print(f"  {result.content[:100]}...")

asyncio.run(main())
```

## Testing with Factories

```python
import pytest
from semantic_search.config import VectorStoreSettings, EmbeddingsSettings
from semantic_search.storage import VectorStoreFactory
from semantic_search.embeddings import EmbeddingProviderFactory

@pytest.fixture
def memory_store():
    """Create in-memory store for testing."""
    settings = VectorStoreSettings(type="memory")
    return VectorStoreFactory.create(settings)

@pytest.fixture
def mock_provider(mocker):
    """Create mock embedding provider."""
    mocker.patch(
        'semantic_search.embeddings.c2llm.C2LLMEmbedding.embed',
        return_value=[0.1, 0.2, 0.3]
    )
    settings = EmbeddingsSettings(provider="c2llm")
    return EmbeddingProviderFactory.create(settings)

async def test_search(memory_store, mock_provider):
    """Test search with in-memory store."""
    embedding = await mock_provider.embed("test code")

    await memory_store.add(
        id="test1",
        embedding=embedding,
        metadata={"filepath": "test.py"},
        content="def test(): pass"
    )

    results = await memory_store.search(
        query_embedding=embedding,
        limit=10
    )

    assert len(results) == 1
    assert results[0].id == "test1"
```

## Migration Between Backends

```python
async def migrate_vector_store(
    old_settings: VectorStoreSettings,
    new_settings: VectorStoreSettings
):
    """Migrate data from one backend to another."""
    old_store = VectorStoreFactory.create(old_settings)
    new_store = VectorStoreFactory.create(new_settings)

    # Get all data from old store
    # (implementation depends on backend capabilities)
    all_data = await old_store.get_all()

    # Add to new store
    for item in all_data:
        await new_store.add(
            id=item.id,
            embedding=item.embedding,
            metadata=item.metadata,
            content=item.content
        )

    # Persist new store
    await new_store.persist()

    print(f"Migrated {len(all_data)} vectors")
```

## Best Practices

1. **Use environment variables for configuration**: Keeps code flexible and secure
2. **Cache factory instances**: Reuse store and provider instances
3. **Batch embeddings**: Use `embed_batch()` for better performance
4. **Handle dimension changes**: Re-index when changing embedding models
5. **Test with memory backend**: Use in-memory stores for unit tests
6. **Monitor performance**: Track embedding generation and search latency
7. **Handle errors gracefully**: Implement retry logic for cloud providers

## Error Handling

```python
from semantic_search.storage import VectorStoreFactory
from semantic_search.embeddings import EmbeddingProviderFactory
from semantic_search.config import VectorStoreSettings, EmbeddingsSettings

def create_components_with_fallback():
    """Create components with fallback on errors."""
    try:
        # Try cloud provider first
        settings = EmbeddingsSettings(
            provider="openai",
            api_key=os.getenv("OPENAI_API_KEY")
        )
        provider = EmbeddingProviderFactory.create(settings)
    except (ValueError, ImportError) as e:
        print(f"Cloud provider failed: {e}")
        print("Falling back to local C2LLM")
        settings = EmbeddingsSettings(provider="c2llm")
        provider = EmbeddingProviderFactory.create(settings)

    try:
        store_settings = VectorStoreSettings(type="milvus")
        store = VectorStoreFactory.create(store_settings)
    except (ValueError, ImportError) as e:
        print(f"Vector store failed: {e}")
        print("Falling back to ChromaDB")
        store_settings = VectorStoreSettings(type="chroma")
        store = VectorStoreFactory.create(store_settings)

    return provider, store
```

## References

- [VectorStoreFactory Code](/home/nicola/dev/Semantic-mcp-search/src/semantic_search/storage/factory.py)
- [EmbeddingProviderFactory Code](/home/nicola/dev/Semantic-mcp-search/src/semantic_search/embeddings/factory.py)
- [ADR-001: VectorStore Abstraction](/home/nicola/dev/Semantic-mcp-search/docs/adr/001-vectorstore-abstraction.md)
- [ADR-002: Embedding Provider Strategy](/home/nicola/dev/Semantic-mcp-search/docs/adr/002-embedding-strategy.md)
