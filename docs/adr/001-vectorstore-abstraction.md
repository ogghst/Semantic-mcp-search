# ADR-001: VectorStore Abstraction Layer

## Status
Accepted

## Context
The semantic search MCP server needs a persistent vector storage backend for storing and querying code embeddings. Several vector databases are available, each with different trade-offs:

- **ChromaDB**: Local-first, embedded, easy setup, good for single-user scenarios
- **FAISS**: In-memory, extremely fast, requires manual persistence
- **Qdrant**: Hybrid local/cloud, production-ready, resource-efficient
- **Milvus**: Distributed, cloud-native, highly scalable
- **pgvector**: Postgres extension, good for existing PG users

The system needs to:
1. Support multiple backends without changing core indexing logic
2. Allow users to choose based on their use case (local vs cloud, scale, performance)
3. Enable easy testing with in-memory stores
4. Provide consistent API regardless of backend
5. Support future backend additions without breaking changes

## Decision
Implement an **Abstract VectorStore Interface** with a **Factory Pattern** for backend selection.

### Architecture

```python
from abc import ABC, abstractmethod

class VectorStore(ABC):
    """Abstract interface for vector storage backends."""

    @abstractmethod
    async def add(self, id: str, embedding: List[float],
                  metadata: Dict[str, Any], content: str) -> None:
        """Add an embedding to the store."""

    @abstractmethod
    async def search(self, query_embedding: List[float],
                     limit: int, filters: Optional[Dict]) -> List[SearchResult]:
        """Search for similar embeddings."""

    @abstractmethod
    async def delete(self, id: str) -> None:
        """Delete an embedding by ID."""

    # ... other methods
```

### Factory Pattern

```python
class VectorStoreFactory:
    """Factory for creating vector store instances."""

    @staticmethod
    def create(settings: VectorStoreSettings) -> VectorStore:
        store_type = settings.type.lower()

        if store_type == "chroma":
            return ChromaDBStore(...)
        elif store_type == "faiss":
            return FAISSStore(...)
        elif store_type == "milvus":
            return MilvusStore(...)
        # ...
```

### Configuration

```bash
# .env
VECTORSTORE_TYPE=chroma  # or faiss, milvus, qdrant
VECTORSTORE_PATH=./data/vectorstore
VECTORSTORE_COLLECTION=semantic_search
```

## Alternatives Considered

### Alternative 1: Direct ChromaDB Implementation
**Pros:**
- Simpler initial implementation
- Fewer abstractions

**Cons:**
- Locked into ChromaDB
- Cannot swap backends without code changes
- Difficult to test with in-memory stores
- Migration path unclear if ChromaDB doesn't scale

**Rejected:** Too rigid for a system that should adapt to user needs.

### Alternative 2: Adapter Pattern with Third-Party Libraries
**Pros:**
- Leverages existing libraries (LangChain, LlamaIndex)

**Cons:**
- Heavy dependencies
- Abstraction leaks (vendor-specific features)
- Less control over performance
- Additional dependency maintenance burden

**Rejected:** Adds unnecessary dependencies for simple use case.

### Alternative 3: Microservice Architecture
**Pros:**
- Language agnostic
- Independent scaling

**Cons:**
- Overkill for single-user local system
- Network latency
- Deployment complexity
- Violates "local-first" principle

**Rejected:** Excessive complexity for target use case.

## Consequences

### Positive
- **Flexibility**: Users can choose backend based on needs (ChromaDB for local, Qdrant for production)
- **Testability**: Easy to mock or use in-memory stores for tests
- **Extensibility**: New backends can be added without changing core logic
- **Migration**: Clear path for backend migration if needed
- **Consistency**: Uniform API across all backends

### Negative
- **Implementation overhead**: Multiple backend implementations to maintain
- **Testing burden**: Need to test each backend implementation
- **Feature disparity**: Advanced features (e.g., filtering) may vary across backends
- **Abstraction leak**: Some backends may not support all operations efficiently

### Mitigations
- Start with ChromaDB as reference implementation
- Add backends on-demand based on user needs
- Document backend capabilities clearly
- Provide feature-detection methods in interface
- Comprehensive integration tests for each backend

## Implementation Notes

### Default Backend: ChromaDB
- Local-first, embedded database
- Built-in persistence
- Metadata filtering
- Easy setup (no separate service)
- Good for single-user scenarios

### Future Backends (On-Demand)
- **FAISS**: For pure in-memory performance
- **Qdrant**: For production deployments
- **pgvector**: For users with existing Postgres
- **Milvus**: For distributed scenarios

### Metadata Schema
All backends must support:
```python
{
    "filepath": str,      # Source file path
    "start_line": int,    # Start line number
    "end_line": int,      # End line number
    "language": str,      # Programming language
    "hash": str,          # Content hash for deduplication
    "workspace_id": str,  # Workspace identifier
}
```

## References
- [ARCHITECTURE.md](/home/nicola/dev/Semantic-mcp-search/ARCHITECTURE.md) - Section 3.5: Vector Storage
- [Factory Pattern Implementation](/home/nicola/dev/Semantic-mcp-search/src/semantic_search/storage/factory.py)
- [VectorStore Interface](/home/nicola/dev/Semantic-mcp-search/src/semantic_search/storage/base.py)
