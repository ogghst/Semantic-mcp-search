# MCP Tools Quick Reference

## Tool: semantic_search

### Signature
```python
async def handle_semantic_search(arguments: dict[str, Any]) -> list[TextContent]
```

### Input
```json
{
    "query": "search query text",
    "top_k": 10,
    "filters": {
        "path_filter": "src/*",
        "language": "python",
        "min_score": 0.8
    }
}
```

### Output
```json
{
    "filepath": "src/auth.py",
    "snippet": "def authenticate(): ...",
    "score": 0.92,
    "line_numbers": [1, 10],
    "metadata": {"language": "python", "token_count": 50}
}
```

---

## Tool: reindex_codebase

### Signature
```python
async def handle_reindex_codebase(arguments: dict[str, Any]) -> list[TextContent]
```

### Input
```json
{
    "force": false,
    "path": "/home/user/project"
}
```

### Output
```json
{
    "status": "indexing",
    "message": "Indexing started for /home/user/project",
    "progress_percentage": 0.0
}
```

---

## Resource: indexing_status

### Signature
```python
async def handle_indexing_status() -> str
```

### URI
```
indexing://status
```

### Output
```json
{
    "status": "ready",
    "progress_percentage": 100.0,
    "current_file": null,
    "vector_store_health": "ok",
    "indexed_files_count": 150,
    "total_chunks_count": 1250
}
```

---

## Initialization

```python
from semantic_search.server.tools import initialize_tools

initialize_tools(
    pipeline=indexing_pipeline,
    embeddings=embedding_generator,
    storage=vector_store
)
```

---

## Validation Rules

### Query
- Length: 1-1000 characters
- Required: Yes

### Top K
- Range: 1-100
- Default: 10

### Min Score
- Range: 0.0-1.0
- Optional: Yes

### Path
- Must exist: Yes
- Default: "."

### Force
- Type: boolean
- Default: false

---

## Error Codes

| Error | Cause | Solution |
|-------|-------|----------|
| ValueError | Invalid input parameters | Check parameter types and ranges |
| RuntimeError | Tools not initialized | Call initialize_tools() first |
| RuntimeError | Indexing in progress | Wait for current operation to complete |

---

## Common Patterns

### Basic Search
```python
result = await handle_semantic_search({
    "query": "authentication"
})
```

### Filtered Search
```python
result = await handle_semantic_search({
    "query": "authentication",
    "top_k": 5,
    "filters": {
        "path_filter": "src/auth/*",
        "language": "python"
    }
})
```

### High Quality Results
```python
result = await handle_semantic_search({
    "query": "authentication",
    "filters": {"min_score": 0.85}
})
```

### Force Reindex
```python
status = await handle_reindex_codebase({
    "force": True,
    "path": "."
})
```

### Check Status
```python
status_json = await handle_indexing_status()
status = json.loads(status_json)
print(f"Status: {status['status']}")
```

---

## State Values

### Status
- `indexing` - Currently indexing
- `ready` - Idle and ready
- `error` - Error occurred

### Health
- `ok` - Normal operation
- `degraded` - Empty but no errors
- `error` - Error state

---

## Testing

```bash
# Run all tests
pytest tests/integration/test_mcp_tools.py -v

# Run specific test
pytest tests/integration/test_mcp_tools.py::TestSemanticSearchTool -v

# With coverage
pytest tests/integration/test_mcp_tools.py --cov=src/semantic_search/server/tools
```

---

## Files

| File | Purpose |
|------|---------|
| `src/semantic_search/server/tools.py` | Implementation |
| `tests/integration/test_mcp_tools.py` | Integration tests |
| `docs/MCP_TOOLS_IMPLEMENTATION.md` | Full documentation |
| `docs/MCP_TOOLS_SUMMARY.md` | Implementation summary |

---

## Key Features

✓ Async/await throughout
✓ Pydantic validation
✓ Comprehensive error handling
✓ Background indexing
✓ Real-time status
✓ Filter support
✓ 750+ lines of tests
✓ Full documentation

---

## Gotchas

1. **Always initialize** tools before using
2. **Check status** before reindexing
3. **Path must exist** for reindex
4. **Concurrent indexing** is blocked
5. **Filters are optional** but powerful

---

## Performance

- Search: < 100ms (with local embeddings)
- Status: < 10ms
- Indexing: Background (non-blocking)
- Reindex: Depends on codebase size

---

## See Also

- Implementation Guide: `docs/MCP_TOOLS_IMPLEMENTATION.md`
- Summary: `docs/MCP_TOOLS_SUMMARY.md`
- Architecture: `ARCHITECTURE.md`
- Tests: `tests/integration/test_mcp_tools.py`
