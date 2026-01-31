# SearchPipeline API Reference

## Quick Start

```python
from semantic_search.searcher import SearchPipeline
from semantic_search.embeddings.factory import create_embedding_generator
from semantic_search.storage.factory import create_vector_store

# Create components
embedding_gen = create_embedding_generator(provider="openai")
vector_store = create_vector_store(backend="chroma", path="./data")

# Initialize pipeline
pipeline = SearchPipeline(
    embedding_generator=embedding_gen,
    vector_store=vector_store,
    min_score=0.7,
    cache_size=128,
    cache_ttl=300,
)

# Search
results = await pipeline.search("authentication flow", top_k=10)
```

## SearchPipeline

### Constructor

```python
SearchPipeline(
    embedding_generator: EmbeddingGenerator,  # Required
    vector_store: VectorStore,                # Required
    cache_size: int = 128,                    # Optional
    cache_ttl: int = 300,                     # Optional (seconds)
    min_score: float = 0.7,                   # Optional (0-1)
    enable_hybrid: bool = False,              # Optional
)
```

### Methods

#### search()

Perform semantic search.

```python
await pipeline.search(
    query: str,                              # Search query
    top_k: int = 10,                         # Max results
    filters: Optional[Dict[str, Any]] = None, # Metadata filters
    use_cache: bool = True,                  # Use result cache
    expand_query: bool = True,               # Expand with synonyms
) -> List[SearchResult]
```

**Example:**
```python
# Basic search
results = await pipeline.search("user authentication", top_k=5)

# With filters
results = await pipeline.search(
    "auth",
    top_k=10,
    filters={"language": "python", "file_path": "/src/**"}
)

# Without cache
results = await pipeline.search(
    "test",
    top_k=5,
    use_cache=False
)
```

**Returns:**
```python
List[SearchResult]  # Sorted by score (descending)
```

**Raises:**
- `ValueError`: If query is empty

#### batch_search()

Search multiple queries in parallel.

```python
await pipeline.batch_search(
    queries: List[str],
    top_k: int = 10,
    filters: Optional[Dict[str, Any]] = None,
) -> Dict[str, List[SearchResult]]
```

**Example:**
```python
queries = ["authentication", "authorization", "login"]
results = await pipeline.batch_search(queries, top_k=5)

for query, results in results.items():
    print(f"{query}: {len(results)} results")
```

#### clear_cache()

Clear the result cache.

```python
await pipeline.clear_cache()
```

#### get_cache_stats()

Get cache performance statistics.

```python
pipeline.get_cache_stats() -> Dict[str, Any]
```

**Returns:**
```python
{
    "query_count": int,      # Total queries
    "cache_hits": int,       # Cache hits
    "hit_rate": float,       # Hit rate (0-1)
    "cache_size": int,       # Current cache size
}
```

#### health_check()

Check health of pipeline components.

```python
await pipeline.health_check() -> Dict[str, Any]
```

**Returns:**
```python
{
    "status": "healthy" | "unhealthy",
    "components": {
        "vector_store": {
            "status": "healthy",
            "document_count": int
        },
        "embedding_generator": {
            "status": "healthy",
            "dimension": int
        },
        "cache": {
            "query_count": int,
            "cache_hits": int,
            "hit_rate": float
        }
    }
}
```

## SearchResult

### Dataclass

```python
@dataclass
class SearchResult:
    chunk: Chunk              # Matched code chunk
    score: float              # Similarity score (0-1)
    highlights: List[str]     # Highlighted snippets
```

### Properties

```python
result.chunk.content       # Matched code
result.chunk.file_path     # File location
result.chunk.start_line    # Start line number
result.chunk.end_line      # End line number
result.chunk.metadata      # Chunk metadata
result.score               # Similarity score
result.highlights          # List of highlights
```

### Methods

#### to_dict()

Convert to dictionary.

```python
result.to_dict() -> Dict[str, Any]
```

**Returns:**
```python
{
    "content": str,
    "file_path": str,
    "start_line": int,
    "end_line": int,
    "score": float,
    "highlights": List[str],
    "metadata": Dict[str, Any]
}
```

## LRUCache

### Constructor

```python
LRUCache(
    maxsize: int = 128,   # Max entries
    ttl: int = 300        # Time-to-live (seconds)
)
```

### Methods

```python
await cache.get(key: str) -> Optional[List[SearchResult]]
await cache.set(key: str, value: List[SearchResult]) -> None
await cache.clear() -> None
```

## QueryExpander

### Methods

```python
QueryExpander.expand(query: str) -> List[str]
```

**Example:**
```python
queries = QueryExpander.expand("authenticate function")
# Returns:
# [
#   "authenticate function",
#   "authenticate func",
#   "authenticate method",
#   "authenticate procedure",
#   "authenticate routine"
# ]
```

### Synonyms

The expander includes programming-specific synonyms:

| Term | Synonyms |
|------|----------|
| function | func, method, procedure, routine |
| class | type, struct, interface |
| variable | var, let, const, field |
| argument | arg, param, parameter |
| error | exception, failure, issue, bug |
| async | await, asyncio, coroutine |
| http | request, response, api, endpoint |
| database | db, storage, persistence |
| test | spec, case, verify, validate |
| auth | authentication, login, credential |

## Usage Patterns

### Pattern 1: Simple Search

```python
results = await pipeline.search("user login", top_k=5)

for result in results:
    print(f"{result.chunk.file_path}:{result.chunk.start_line}")
    print(f"Score: {result.score:.2f}")
    print(f"Code:\n{result.chunk.content}\n")
```

### Pattern 2: Filtered Search

```python
# Python only
results = await pipeline.search(
    "authentication",
    top_k=10,
    filters={"language": "python"}
)

# Specific directory
results = await pipeline.search(
    "config",
    top_k=10,
    filters={"file_path": {"$regex": "^/src/config/"}}
)

# Multiple filters
results = await pipeline.search(
    "test",
    top_k=10,
    filters={
        "language": "python",
        "node_type": "function_definition"
    }
)
```

### Pattern 3: High Precision

```python
# Increase score threshold
pipeline_strict = SearchPipeline(
    embedding_generator=embedding_gen,
    vector_store=vector_store,
    min_score=0.9,  # Only high-quality matches
)

results = await pipeline_strict.search("auth", top_k=10)
```

### Pattern 4: High Recall

```python
# Lower threshold, more results
pipeline_recall = SearchPipeline(
    embedding_generator=embedding_gen,
    vector_store=vector_store,
    min_score=0.5,  # More permissive
)

results = await pipeline_recall.search("auth", top_k=20)
```

### Pattern 5: No Query Expansion

```python
# Disable synonym expansion
results = await pipeline.search(
    "authenticate",
    top_k=10,
    expand_query=False
)
```

### Pattern 6: Batch Queries

```python
# Search multiple terms efficiently
queries = [
    "user authentication",
    "session management",
    "password hashing"
]

all_results = await pipeline.batch_search(queries, top_k=5)

for query, results in all_results.items():
    print(f"\n{query}:")
    for r in results[:3]:  # Top 3 per query
        print(f"  - {r.chunk.file_path}:{r.chunk.start_line} ({r.score:.2f})")
```

### Pattern 7: Cache-Aware Search

```python
# Get cache stats before
stats = pipeline.get_cache_stats()
print(f"Hit rate: {stats['hit_rate']:.1%}")

# Perform searches (some will hit cache)
await pipeline.search("auth", top_k=10)
await pipeline.search("auth", top_k=10)  # Cache hit

# Check stats again
stats = pipeline.get_cache_stats()
print(f"Hit rate: {stats['hit_rate']:.1%}")
```

### Pattern 8: Health Monitoring

```python
# Check pipeline health
health = await pipeline.health_check()

if health["status"] != "healthy":
    print("Pipeline issues detected:")
    for component, status in health["components"].items():
        if status["status"] != "healthy":
            print(f"  - {component}: {status.get('error', 'unknown')}")
```

## Performance Tips

### 1. Use Caching

```python
# Enable cache (default)
results = await pipeline.search(query, top_k=10, use_cache=True)
```

### 2. Batch Queries

```python
# More efficient than individual searches
results = await pipeline.batch_search(queries, top_k=10)
```

### 3. Set Appropriate Thresholds

```python
# Higher threshold = faster, fewer results
pipeline = SearchPipeline(
    embedding_generator=gen,
    vector_store=store,
    min_score=0.8,
)
```

### 4. Limit Results

```python
# Only fetch what you need
results = await pipeline.search(query, top_k=5)  # Not 50
```

### 5. Use Filters

```python
# Reduce search space
results = await pipeline.search(
    query,
    top_k=10,
    filters={"language": "python"}  # Faster than searching all
)
```

## Error Handling

```python
try:
    results = await pipeline.search("query", top_k=10)
except ValueError as e:
    # Invalid query (empty, etc.)
    print(f"Invalid query: {e}")
except Exception as e:
    # Other errors (vector store, embedding, etc.)
    print(f"Search failed: {e}")
```

## Configuration Examples

### Development

```python
pipeline = SearchPipeline(
    embedding_generator=gen,
    vector_store=store,
    cache_size=50,
    cache_ttl=60,      # 1 minute
    min_score=0.6,     # Permissive
)
```

### Production

```python
pipeline = SearchPipeline(
    embedding_generator=gen,
    vector_store=store,
    cache_size=256,    # Larger cache
    cache_ttl=600,     # 10 minutes
    min_score=0.75,    # Stricter
)
```

### Testing

```python
pipeline = SearchPipeline(
    embedding_generator=gen,
    vector_store=store,
    cache_size=10,
    cache_ttl=10,      # Short TTL
    min_score=0.5,     # Very permissive
)
```
