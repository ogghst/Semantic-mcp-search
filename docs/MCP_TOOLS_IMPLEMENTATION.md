# MCP Tools Implementation Guide

## Overview

This document describes the implementation of MCP tools for the Semantic Codebase Search server. The tools provide semantic search, codebase reindexing, and indexing status monitoring capabilities.

## Architecture

### Tool Handlers

The MCP tools are implemented in `/src/semantic_search/server/tools.py` with the following components:

1. **Data Models** - Pydantic models for validation
2. **Tool Definitions** - MCP tool/resource schemas
3. **Tool Handlers** - Async functions that handle tool invocations
4. **State Management** - Global state for tracking indexing operations

### Components

```
tools.py
├── Data Models
│   ├── SearchResult           - Search result with filepath, snippet, score
│   ├── IndexingStatus         - Status of indexing operation
│   └── StatusResource         - Real-time indexing status resource
│
├── Input Validation
│   ├── SemanticSearchParams   - Search query + filters
│   └── ReindexParams          - Reindex parameters
│
├── Tool Definitions (MCP Schema)
│   ├── get_semantic_search()  - Returns tool schema
│   ├── get_reindex_codebase() - Returns tool schema
│   └── get_indexing_status()  - Returns resource schema
│
└── Tool Handlers
    ├── initialize_tools()     - Initialize with dependencies
    ├── handle_semantic_search() - Process search queries
    ├── handle_reindex_codebase() - Trigger indexing
    └── handle_indexing_status() - Return status
```

## Tool: semantic_search

### Purpose

Performs semantic search over the indexed codebase using natural language queries.

### Input Schema

```python
{
    "query": str,              # Required: Natural language query (1-1000 chars)
    "top_k": int,              # Optional: Max results (1-100, default: 10)
    "filters": {               # Optional: Search filters
        "path_filter": str,    #   Filter by file path pattern
        "language": str,       #   Filter by programming language
        "min_score": float     #   Minimum similarity score (0-1)
    }
}
```

### Output Format

Returns a list of SearchResult objects as JSON:

```json
{
    "filepath": "src/auth/middleware.py",
    "snippet": "def authenticate(request):\n    # Verify JWT token\n    ...",
    "score": 0.92,
    "line_numbers": [42, 56],
    "metadata": {
        "language": "python",
        "token_count": 128,
        "id": "src/auth/middleware.py:42-56"
    }
}
```

### Implementation Flow

1. **Validate Input** - Parse and validate parameters using Pydantic
2. **Generate Embedding** - Convert query to vector using embedding service
3. **Search Vector Store** - Query for similar embeddings with optional filters
4. **Apply Filters** - Filter by path, language, and/or minimum score
5. **Format Results** - Convert to SearchResult objects with metadata
6. **Return** - Return as formatted JSON text content

### Example Usage

```python
# Basic search
result = await handle_semantic_search({
    "query": "how is authentication handled?"
})

# Search with filters
result = await handle_semantic_search({
    "query": "authentication",
    "top_k": 5,
    "filters": {
        "path_filter": "src/auth/*",
        "language": "python",
        "min_score": 0.8
    }
})
```

### Error Handling

- `ValueError` - Invalid input parameters
- `RuntimeError` - Dependencies not initialized
- `RuntimeError` - Search execution failure

## Tool: reindex_codebase

### Purpose

Triggers a full or incremental reindexing of the codebase.

### Input Schema

```python
{
    "force": bool,    # Optional: Force full reindex (default: False)
    "path": str       # Optional: Root path (default: ".")
}
```

### Output Format

Returns IndexingStatus as JSON:

```json
{
    "status": "indexing",
    "message": "Indexing started for /home/user/project",
    "progress_percentage": 0.0
}
```

### Implementation Flow

1. **Validate Input** - Check path exists and parameters are valid
2. **Check State** - Ensure no indexing is already in progress
3. **Update State** - Set status to "indexing", reset progress
4. **Trigger Background Task** - Run indexing pipeline asynchronously
5. **Return Status** - Return initial status immediately (non-blocking)

### Background Indexing

The indexing runs in the background using `asyncio.create_task()`:

```python
async def _run_indexing(path: str, force: bool) -> None:
    """Run indexing pipeline in the background."""
    # 1. Execute IndexingPipeline.index_repository()
    # 2. Update state based on results
    # 3. Handle errors and set error state if needed
```

### Example Usage

```python
# Incremental reindex (default)
result = await handle_reindex_codebase({
    "path": "/home/user/project"
})

# Force full reindex
result = await handle_reindex_codebase({
    "force": True,
    "path": "/home/user/project"
})
```

### Error Handling

- `ValueError` - Invalid or nonexistent path
- `RuntimeError` - Dependencies not initialized
- `RuntimeError` - Indexing already in progress

## Resource: indexing_status

### Purpose

Returns real-time indexing status via MCP resource endpoint.

### URI

```
indexing://status
```

### Output Format

Returns StatusResource as JSON:

```json
{
    "status": "indexing",           // "indexing" | "ready" | "error"
    "progress_percentage": 45.5,    // 0-100
    "current_file": "src/main.py",  // Currently processing file
    "vector_store_health": "ok",    // "ok" | "degraded" | "error"
    "indexed_files_count": 150,     // Total indexed files
    "total_chunks_count": 1250      // Total indexed chunks
}
```

### Implementation Flow

1. **Check Dependencies** - Verify storage and pipeline initialized
2. **Get Vector Store Stats** - Query total chunk count
3. **Determine Health** - Check if degraded (no chunks) or error
4. **Build Status** - Create StatusResource with current state
5. **Return JSON** - Return as formatted JSON string

### Health States

- **ok** - Vector store has chunks and no errors
- **degraded** - Vector store is empty but no errors
- **error** - An error occurred during status retrieval

### Example Usage

```python
# Get current status
status_json = await handle_indexing_status()

# Parse JSON
import json
status = json.loads(status_json)
print(f"Status: {status['status']}")
print(f"Progress: {status['progress_percentage']}%")
print(f"Chunks: {status['total_chunks_count']}")
```

## State Management

### Global State

The tools maintain global state for tracking operations:

```python
_indexing_state: dict[str, Any] = {
    "status": "ready",           # Current operation status
    "progress": 0.0,             # Progress percentage
    "current_file": None,        # Currently processing file
    "error": None,               # Error message if any
    "indexed_files": 0           # Total indexed files count
}
```

### Initialization

Tools must be initialized with dependencies before use:

```python
from semantic_search.server.tools import initialize_tools

initialize_tools(
    pipeline=indexing_pipeline,
    embeddings=embedding_generator,
    storage=vector_store
)
```

### Thread Safety

- The global state is accessed by async functions
- Background indexing updates state safely
- No locking required for single-threaded async execution

## Integration with IndexingPipeline

### Dependencies

The tool handlers depend on three main components:

1. **IndexingPipeline** - Orchestrates file discovery, chunking, embedding
2. **EmbeddingGenerator** - Converts text to vector embeddings
3. **VectorStore** - Stores and retrieves embeddings with metadata

### Pipeline Integration

```python
# In handle_reindex_codebase()
stats = await _pipeline.index_repository(force_reindex=force)

# IndexingStats returned:
# - files_processed: Number of files indexed
# - chunks_created: Number of chunks created
# - embeddings_generated: Number of embeddings generated
# - duration_seconds: Time taken
# - errors: List of errors encountered
```

### Vector Store Integration

```python
# In handle_semantic_search()
results = await _storage.search(
    query_embedding=query_embedding,
    limit=params.top_k,
    filters=search_filters
)

# Returns List[SearchResult]:
# - id: Unique identifier
# - content: Code snippet
# - score: Similarity score
# - metadata: File path, line numbers, language, etc.
```

## Testing

### Test Structure

Tests are organized in `/tests/integration/test_mcp_tools.py`:

```
test_mcp_tools.py
├── Fixtures
│   ├── mock_embeddings()       - Mock embedding generator
│   ├── mock_storage()          - Mock vector store
│   ├── mock_pipeline()         - Mock indexing pipeline
│   └── initialized_tools()     - Initialize tools with mocks
│
├── Model Tests
│   ├── TestSearchResult        - SearchResult validation
│   ├── TestSemanticSearchParams - Input validation
│   ├── TestReindexParams       - Reindex parameters
│   └── TestStatusResource      - Status model validation
│
├── Tool Handler Tests
│   ├── TestSemanticSearchTool  - Search tool handler
│   ├── TestReindexCodebaseTool - Reindex tool handler
│   └── TestIndexingStatusResource - Status resource handler
│
├── Integration Tests
│   └── TestMCPToolsIntegration - End-to-end workflows
│
└── Edge Case Tests
    ├── TestEdgeCases           - Error scenarios
    └── TestPerformance         - Performance validation
```

### Running Tests

```bash
# Run all MCP tools tests
pytest tests/integration/test_mcp_tools.py -v

# Run specific test class
pytest tests/integration/test_mcp_tools.py::TestSemanticSearchTool -v

# Run with coverage
pytest tests/integration/test_mcp_tools.py --cov=src/semantic_search/server/tools

# Run performance tests only
pytest tests/integration/test_mcp_tools.py::TestPerformance -v
```

### Test Coverage

The test suite covers:

- **Input Validation** - All parameter validation scenarios
- **Success Paths** - Normal operation flows
- **Error Cases** - Invalid inputs, missing dependencies
- **Edge Cases** - Boundary values, special characters
- **Integration** - Full workflow testing
- **Performance** - Response time validation

## Best Practices

### 1. Always Validate Input

```python
# Validate using Pydantic models
params = SemanticSearchParams(**arguments)
```

### 2. Check Dependencies

```python
if _embeddings is None or _storage is None:
    raise RuntimeError("Tool handlers not initialized")
```

### 3. Use Async Properly

```python
# Generate embeddings asynchronously
query_embedding = await _embeddings.embed_query(params.query)

# Search vector store asynchronously
results = await _storage.search(...)
```

### 4. Handle Errors Gracefully

```python
try:
    # Operation
    result = await operation()
except Exception as e:
    logger.error(f"Operation failed: {str(e)}", exc_info=True)
    raise RuntimeError(f"Operation failed: {str(e)}") from e
```

### 5. Log Operations

```python
logger.info(f"Semantic search query: {params.query}")
logger.debug(f"Top K: {params.top_k}, Filters: {params.filters}")
logger.info(f"Found {len(results)} results")
```

## Security Considerations

### Input Validation

- All inputs validated using Pydantic models
- Path validation prevents directory traversal
- Query length limits prevent DoS attacks
- Score ranges validated (0-1)

### Error Messages

- Error messages don't expose sensitive paths
- Stack traces logged but not returned to client
- Validation errors are descriptive but safe

### Resource Limits

- `top_k` limited to 100 results max
- Query length limited to 1000 characters
- Path validation ensures valid filesystem access

## Performance Optimization

### Async Operations

- All I/O operations are async
- Embedding generation is non-blocking
- Vector store queries use async drivers

### Background Indexing

- Indexing runs in background using `asyncio.create_task()`
- Immediate response to client
- Progress tracked via state

### Efficient Search

- Vector store limits results with `limit` parameter
- Filters applied at database level
- Min-score filtering post-retrieval

## Future Enhancements

### Planned Features

1. **Query Expansion** - Expand queries with synonyms
2. **Result Caching** - Cache frequent queries
3. **Hybrid Search** - Combine semantic + keyword search
4. **Reranking** - Cross-encoder reranking for precision
5. **Streaming** - Stream results as they're found

### Extension Points

The implementation supports easy extension:

```python
# Add new filter types
class SemanticSearchParams(BaseModel):
    filters: dict[str, Any] = Field(default_factory=dict)

    @field_validator("filters")
    def validate_filters(cls, v):
        # Add custom filter validation
        if "new_filter" in v:
            # Validate new filter type
        return v
```

## Troubleshooting

### Common Issues

**Issue**: "Tool handlers not initialized"

**Solution**: Call `initialize_tools()` before using handlers:

```python
initialize_tools(pipeline, embeddings, storage)
```

**Issue**: "Indexing already in progress"

**Solution**: Wait for current indexing to complete or check status:

```python
status = await handle_indexing_status()
# Check if status is "ready" before reindexing
```

**Issue**: Search returns no results

**Solution**:
1. Check if codebase has been indexed
2. Verify vector store has chunks
3. Adjust filters (min_score too high?)
4. Check query relevance

### Debug Mode

Enable debug logging:

```python
import logging
logging.getLogger("semantic-code-search").setLevel(logging.DEBUG)
```

## API Reference

### Functions

#### `initialize_tools(pipeline, embeddings, storage)`

Initialize tool handlers with dependencies.

**Parameters:**
- `pipeline`: IndexingPipeline instance
- `embeddings`: EmbeddingGenerator instance
- `storage`: VectorStore instance

**Returns:** None

#### `handle_semantic_search(arguments)`

Handle semantic_search tool calls.

**Parameters:**
- `arguments`: Dict with query, top_k, filters

**Returns:**
- `List[TextContent]`: Search results as text content

#### `handle_reindex_codebase(arguments)`

Handle reindex_codebase tool calls.

**Parameters:**
- `arguments`: Dict with force, path

**Returns:**
- `List[TextContent]`: Indexing status as text content

#### `handle_indexing_status()`

Handle indexing_status resource reads.

**Parameters:** None

**Returns:**
- `str`: Status as JSON string

### Models

#### `SearchResult`

Single search result with:
- `filepath`: str - File path
- `snippet`: str - Code snippet
- `score`: float - Similarity (0-1)
- `line_numbers`: tuple[int, int] - Start/end lines
- `metadata`: dict - Additional metadata

#### `SemanticSearchParams`

Search parameters:
- `query`: str - Search query (required)
- `top_k`: int - Max results (default: 10)
- `filters`: dict - Optional filters

#### `ReindexParams`

Reindex parameters:
- `force`: bool - Force full reindex (default: False)
- `path`: str - Root path (default: ".")

#### `StatusResource`

Indexing status:
- `status`: str - "indexing" | "ready" | "error"
- `progress_percentage`: float - 0-100
- `current_file`: str | None - Current file
- `vector_store_health`: str - "ok" | "degraded" | "error"
- `indexed_files_count`: int - Total files
- `total_chunks_count`: int - Total chunks

## Conclusion

The MCP tools implementation provides a robust, well-tested interface for semantic code search. The integration with the IndexingPipeline, EmbeddingGenerator, and VectorStore ensures efficient operation while maintaining clean separation of concerns.
