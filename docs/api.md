# API Reference

Complete API reference for the Semantic Codebase Search MCP Server.

## Table of Contents

- [MCP Tools](#mcp-tools)
  - [semantic_search](#semantic_search)
  - [reindex_codebase](#reindex_codebase)
- [MCP Resources](#mcp-resources)
  - [indexing://status](#indexingstatus)
- [Python API](#python-api)
  - [SearchPipeline](#searchpipeline)
  - [VectorStore](#vectorstore)
  - [TreeSitterChunker](#treesitterchunker)
  - [Configuration](#configuration)
- [Data Models](#data-models)

---

## MCP Tools

### semantic_search

Performs semantic search over the indexed codebase to find relevant code snippets using natural language queries.

**Tool Name**: `semantic_search`

**Description**: Search your codebase by semantic meaning rather than keywords. Understands natural language queries and returns relevant code snippets ranked by similarity.

#### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `query` | string | Yes | Natural language search query (1-1000 characters) |
| `filters` | object | No | Optional filters for refining search results |

**Filters Schema**:

```typescript
{
  "path_filter"?: string,  // Glob pattern or directory path (e.g., "src/auth/*")
  "language"?: string      // Programming language filter (e.g., "python", "javascript")
}
```

#### Returns

Array of `SearchResult` objects:

```typescript
[
  {
    "filepath": string,      // Path to the file containing the code
    "snippet": string,       // The relevant code snippet
    "score": number,         // Similarity score (0-1, higher is better)
    "line_numbers": [        // Start and end line numbers (inclusive)
      number,
      number
    ]
  }
]
```

#### Examples

**Basic Search**:
```json
{
  "query": "how is authentication handled?"
}
```

**Filtered Search**:
```json
{
  "query": "JWT token validation",
  "filters": {
    "path_filter": "src/auth/*",
    "language": "python"
  }
}
```

**Response**:
```json
[
  {
    "filepath": "src/auth/middleware.py",
    "snippet": "def authenticate(request):\n    token = request.headers.get('Authorization')\n    if token:\n        return verify_jwt(token)",
    "score": 0.92,
    "line_numbers": [42, 45]
  }
]
```

---

### reindex_codebase

Manually triggers a full re-indexing of the specified path. Useful if automatic detection fails or for forcing updates.

**Tool Name**: `reindex_codebase`

**Description**: Rebuild the semantic search index for your codebase. This will re-parse all files and regenerate embeddings.

#### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `path` | string | No | Root path to re-index (defaults to current workspace "./") |

#### Returns

`IndexingStatus` object:

```typescript
{
  "status": string,           // "indexing" | "ready" | "error"
  "message": string,          // Human-readable status message
  "progress_percentage": number | null  // Progress (0-100)
}
```

#### Examples

**Reindex Current Directory**:
```json
{}
```

**Reindex Specific Path**:
```json
{
  "path": "/home/user/project/src"
}
```

**Response**:
```json
{
  "status": "indexing",
  "message": "Indexing started for /home/user/project",
  "progress_percentage": 0.0
}
```

---

## MCP Resources

### indexing://status

Real-time status of the indexing process.

**Resource URI**: `indexing://status`

**MIME Type**: `application/json`

#### Returns

`StatusResource` object:

```typescript
{
  "status": string,              // "indexing" | "ready" | "error"
  "progress_percentage": number,  // Progress (0-100)
  "current_file": string | null, // Currently processing file
  "vector_store_health": string, // "ok" | "error" | "degraded"
  "indexed_files_count": number, // Total indexed files
  "total_chunks_count": number   // Total indexed code chunks
}
```

#### Example Response

```json
{
  "status": "indexing",
  "progress_percentage": 45.5,
  "current_file": "src/main.py",
  "vector_store_health": "ok",
  "indexed_files_count": 150,
  "total_chunks_count": 1250
}
```

---

## Python API

### SearchPipeline

High-performance semantic search pipeline with caching, query expansion, and parallel processing.

**Module**: `semantic_search.searcher`

#### Constructor

```python
SearchPipeline(
    embedding_generator: EmbeddingGenerator,
    vector_store: VectorStore,
    cache_size: int = 128,
    cache_ttl: int = 300,
    min_score: float = 0.7,
    enable_hybrid: bool = False
)
```

**Parameters**:
- `embedding_generator`: Embedding generator instance
- `vector_store`: Vector store instance
- `cache_size`: Maximum cache entries (default: 128)
- `cache_ttl`: Cache time-to-live in seconds (default: 300)
- `min_score`: Minimum similarity score threshold (default: 0.7)
- `enable_hybrid`: Enable hybrid semantic + keyword search (default: False)

#### Methods

##### search()

```python
async def search(
    query: str,
    top_k: int = 10,
    filters: Optional[Dict[str, Any]] = None,
    use_cache: bool = True,
    expand_query: bool = True
) -> List[SearchResult]
```

Perform semantic search with optional caching and query expansion.

**Parameters**:
- `query`: Search query string
- `top_k`: Number of results to return (default: 10)
- `filters`: Optional metadata filters (e.g., `{"language": "python"}`)
- `use_cache`: Whether to use result caching (default: True)
- `expand_query`: Whether to expand query with synonyms (default: True)

**Returns**: List of `SearchResult` objects sorted by score (descending)

**Raises**: `ValueError` if query is empty or invalid

**Example**:
```python
pipeline = SearchPipeline(embedder, vector_store)
results = await pipeline.search(
    query="authentication middleware",
    top_k=5,
    filters={"language": "python"}
)
for result in results:
    print(f"{result.chunk.file_path}:{result.chunk.start_line}")
    print(f"Score: {result.score}")
    print(f"Code: {result.chunk.content}")
```

##### batch_search()

```python
async def batch_search(
    queries: List[str],
    top_k: int = 10,
    filters: Optional[Dict[str, Any]] = None
) -> Dict[str, List[SearchResult]]
```

Perform batch search for multiple queries in parallel.

**Example**:
```python
queries = ["auth", "login", "token"]
results = await pipeline.batch_search(queries, top_k=5)
```

##### clear_cache()

```python
async def clear_cache() -> None
```

Clear the result cache.

##### get_cache_stats()

```python
def get_cache_stats() -> Dict[str, Any]
```

Get cache performance statistics.

**Returns**:
```python
{
    "query_count": int,      # Total queries
    "cache_hits": int,       # Cache hits
    "hit_rate": float,       # Hit rate (0-1)
    "cache_size": int        # Current cache size
}
```

##### health_check()

```python
async def health_check() -> Dict[str, Any]
```

Check health of search pipeline components.

**Returns**:
```python
{
    "status": "healthy" | "unhealthy",
    "components": {
        "vector_store": {...},
        "embedding_generator": {...},
        "cache": {...}
    }
}
```

---

### VectorStore

Abstract base class for vector storage backends.

**Module**: `semantic_search.storage.base`

#### Methods

##### add()

```python
async def add(
    id: str,
    embedding: List[float],
    metadata: Dict[str, Any],
    content: str
) -> None
```

Add a single embedding to the store.

##### add_batch()

```python
async def add_batch(
    ids: List[str],
    embeddings: List[List[float]],
    metadatas: List[Dict[str, Any]],
    contents: List[str]
) -> None
```

Add multiple embeddings in batch.

##### search()

```python
async def search(
    query_embedding: List[float],
    limit: int = 10,
    filters: Optional[Dict[str, Any]] = None
) -> List[SearchResult]
```

Search for similar embeddings.

**Parameters**:
- `query_embedding`: Query embedding vector
- `limit`: Maximum number of results (default: 10)
- `filters`: Optional metadata filters

**Returns**: List of `SearchResult` objects

##### get()

```python
async def get(id: str) -> Optional[SearchResult]
```

Get an embedding by ID.

##### delete()

```python
async def delete(id: str) -> None
```

Delete an embedding by ID.

##### delete_by_metadata()

```python
async def delete_by_metadata(metadata: Dict[str, Any]) -> None
```

Delete embeddings matching metadata criteria.

##### count()

```python
async def count() -> int
```

Get total number of embeddings in the store.

##### persist()

```python
async def persist() -> None
```

Persist the store to disk.

##### clear()

```python
async def clear() -> None
```

Clear all embeddings from the store.

---

### TreeSitterChunker

Intelligent code chunking using Tree-sitter AST parsing.

**Module**: `semantic_search.processing.chunker`

#### Constructor

```python
TreeSitterChunker(language_dir: Optional[Path] = None)
```

**Parameters**:
- `language_dir`: Directory containing tree-sitter language libraries (optional)

#### Methods

##### chunk_file()

```python
def chunk_file(
    file_path: Path,
    chunk_size: int = 500,
    overlap: int = 50
) -> List[Chunk]
```

Chunk a source file into semantic units.

**Parameters**:
- `file_path`: Path to the source file
- `chunk_size`: Target chunk size in tokens for fallback chunking (default: 500)
- `overlap`: Token overlap between chunks (default: 50)

**Returns**: List of `Chunk` objects

**Example**:
```python
chunker = TreeSitterChunker()
chunks = chunker.chunk_file(Path("src/main.py"))
for chunk in chunks:
    print(f"{chunk.node_type}: {chunk.start_line}-{chunk.end_line}")
```

##### chunk_with_queries()

```python
def chunk_with_queries(
    file_path: Path,
    queries: Dict[str, str],
    query_name: str
) -> List[Chunk]
```

Chunk code using tree-sitter queries for precise pattern matching.

**Parameters**:
- `file_path`: Path to source file
- `queries`: Dictionary of query patterns
- `query_name`: Name of query to use

**Returns**: List of `Chunk` objects matching the query

**Example**:
```python
chunks = chunker.chunk_with_queries(
    Path("main.py"),
    PYTHON_QUERIES,
    "functions"
)
```

---

### Configuration

Configuration management using Pydantic BaseSettings.

**Module**: `semantic_search.config`

#### Settings Classes

##### MCPServerSettings

```python
class MCPServerSettings(BaseSettings):
    host: str = "localhost"
    port: int = 8000
    transport: str = "stdio"  # "stdio" | "http"
    timeout: int = 30
    max_connections: int = 100
```

**Environment Prefix**: `MCP_`

##### VectorStoreSettings

```python
class VectorStoreSettings(BaseSettings):
    type: str = "chroma"  # "chroma" | "faiss" | "milvus" | "qdrant" | "memory"
    path: str = "./data/vectorstore"
    collection_name: str = "semantic_search"
    distance_metric: str = "cosine"
    persist_directory: Optional[str] = None
```

**Environment Prefix**: `VECTORSTORE_`

##### EmbeddingsSettings

```python
class EmbeddingsSettings(BaseSettings):
    provider: str = "openai"  # "openai" | "local" | "sentence-transformers" | "huggingface" | "c2llm"
    model: str = "text-embedding-ada-002"
    batch_size: int = 100
    dimension: int = 1536
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    timeout: int = 30
```

**Environment Prefix**: `EMBEDDINGS_`

##### IndexingSettings

```python
class IndexingSettings(BaseSettings):
    chunk_size: int = 1000
    chunk_overlap: int = 200
    max_file_size: int = 10485760  # 10MB
    supported_extensions: List[str] = [
        ".py", ".js", ".ts", ".md", ".txt", ".json", ".yaml", ".yml"
    ]
    recursive: bool = True
    follow_symlinks: bool = False
    skip_hidden: bool = True
```

**Environment Prefix**: `INDEXING_`

##### PerformanceSettings

```python
class PerformanceSettings(BaseSettings):
    worker_count: int = 4
    batch_size: int = 50
    cache_size: int = 1000
    max_concurrent_requests: int = 10
    request_timeout: int = 60
    enable_caching: bool = True
    search_limit: int = 10
    search_threshold: float = 0.7
```

**Environment Prefix**: `PERFORMANCE_`

##### PathsSettings

```python
class PathsSettings(BaseSettings):
    codebase_path: str = "./codebase"
    ignore_patterns: List[str] = [
        "**/node_modules/**",
        "**/.git/**",
        "**/venv/**",
        "**/__pycache__/**",
        # ... more patterns
    ]
    temp_dir: str = "./temp"
    logs_dir: str = "./logs"
```

**Environment Prefix**: `PATHS_`

#### Usage

```python
from semantic_search.config import get_settings

# Get cached settings instance
settings = get_settings()

# Access configuration
print(settings.mcp_server.port)
print(settings.embeddings.model)

# Validate all settings
settings.validate_all()
```

---

## Data Models

### SearchResult

Enhanced search result with highlights and metadata.

```python
@dataclass
class SearchResult:
    chunk: Chunk
    score: float
    highlights: List[str]
```

**Methods**:
- `to_dict()`: Convert to dictionary representation

### Chunk

A chunk of code with metadata.

```python
@dataclass
class Chunk:
    content: str
    file_path: str
    start_line: int
    end_line: int
    node_type: str
    metadata: Dict[str, Any]
```

**Metadata Fields**:
- `type`: Chunk type (function, class, size_chunk, etc.)
- `name`: Function/class name
- `language`: Programming language
- `parameters`: Function parameters (for functions)
- `bases`: Base classes (for classes)
- `methods`: Class methods (for classes)

### VectorStore SearchResult

```python
@dataclass
class SearchResult:
    id: str
    content: str
    score: float
    metadata: Dict[str, Any]
```

**Methods**:
- `to_dict()`: Convert to dictionary

---

## Type Aliases

```python
from typing import List, Dict, Any, Optional

# Common types used throughout the API
Embedding = List[float]
Metadata = Dict[str, Any]
Filters = Optional[Dict[str, Any]]
```

---

## Error Handling

### Common Exceptions

| Exception | Description |
|-----------|-------------|
| `ValueError` | Invalid input parameters |
| `IOError` | File read/write errors |
| `ValidationError` | Pydantic validation errors |
| `ImportError` | Missing dependencies |

### Example Error Handling

```python
from semantic_search.searcher import SearchPipeline
from semantic_search.config import Settings, get_settings

try:
    settings = get_settings()
    pipeline = SearchPipeline(embedder, vector_store)
    results = await pipeline.search("invalid query")
except ValueError as e:
    print(f"Invalid query: {e}")
except IOError as e:
    print(f"File error: {e}")
```

---

## Advanced Usage

### Custom Embedding Provider

```python
from semantic_search.embeddings.base import EmbeddingGenerator

class CustomEmbedder(EmbeddingGenerator):
    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        # Your custom embedding logic
        pass

    def get_dimension(self) -> int:
        return 768  # Your model dimension
```

### Custom Vector Store

```python
from semantic_search.storage.base import VectorStore

class CustomVectorStore(VectorStore):
    async def add(self, id, embedding, metadata, content):
        # Your storage logic
        pass

    # Implement other abstract methods...
```

### Custom Chunking Strategy

```python
from semantic_search.processing.chunker import TreeSitterChunker

chunker = TreeSitterChunker()

# Chunk by semantic boundaries
chunks = chunker.chunk_file(Path("main.py"))

# Chunk using custom queries
custom_queries = {
    "test_functions": """
        (function_definition
            name: (identifier) @name
            body: (block) @body) @func
    """
}
chunks = chunker.chunk_with_queries(Path("test.py"), custom_queries, "test_functions")
```

---

## Performance Considerations

### Caching

The `SearchPipeline` includes LRU caching by default:
- Cache size: 128 entries (configurable)
- TTL: 300 seconds (configurable)
- Automatic cache eviction based on LRU policy

Monitor cache performance:
```python
stats = pipeline.get_cache_stats()
print(f"Hit rate: {stats['hit_rate']:.2%}")
```

### Batch Processing

Use batch operations for better performance:
```python
# Batch embedding generation
embeddings = await embedder.embed_batch(texts)

# Batch search
results = await pipeline.batch_search(queries)
```

### Query Optimization

- Use specific filters to reduce search space
- Enable query expansion for better recall
- Adjust `min_score` threshold for precision/recall tradeoff

---

## Best Practices

1. **Always validate settings** before use:
   ```python
   settings = get_settings()
   settings.validate_all()
   ```

2. **Use filters** to improve search relevance:
   ```python
   results = await pipeline.search(
       query="auth",
       filters={"language": "python", "path_filter": "src/*"}
   )
   ```

3. **Monitor cache performance** and tune parameters:
   ```python
   stats = pipeline.get_cache_stats()
   if stats['hit_rate'] < 0.5:
       pipeline.cache_size *= 2
   ```

4. **Handle errors gracefully** in production:
   ```python
   try:
       results = await pipeline.search(query)
   except ValueError:
       return []
   except Exception as e:
       logger.error(f"Search failed: {e}")
       raise
   ```

---

## See Also

- [User Guide](./user-guide.md) - Installation and usage examples
- [OpenAPI Spec](./openapi.yaml) - HTTP API specification (if HTTP transport enabled)
- [Architecture](../ARCHITECTURE.md) - System architecture and design
