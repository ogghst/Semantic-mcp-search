# Semantic Code Search Examples

This directory contains comprehensive examples demonstrating how to use the Semantic Code Search MCP Server.

## Available Examples

### 1. basic_usage.py
**Simple semantic search example**

Demonstrates:
- Setting up the search system
- Indexing a codebase
- Performing semantic searches
- Displaying results with scores and highlights
- Using filters (language, file type)
- Cache statistics

**Run:**
```bash
python examples/basic_usage.py
```

**Best for:** First-time users, understanding basic functionality

---

### 2. indexing.py
**Advanced indexing features**

Demonstrates:
- Custom file patterns and exclusions
- Incremental indexing with change detection (Merkle trees)
- Progress tracking
- Batch processing multiple directories
- Index validation

**Run:**
```bash
python examples/indexing.py
```

**Best for:** Understanding indexing, optimizing performance

---

### 3. custom_embeddings.py
**Using different embedding providers**

Demonstrates:
- **C2LLM** (default): Local, code-specific, offline
- **HuggingFace**: Generic sentence transformers
- **OpenAI**: Cloud-based, high quality (requires API key)
- Custom embedding providers
- Benchmarking different providers

**Run:**
```bash
# Basic (uses default C2LLM)
python examples/custom_embeddings.py

# With OpenAI (requires API key)
export OPENAI_API_KEY="sk-..."
python examples/custom_embeddings.py
```

**Best for:** Choosing the right embedding provider for your needs

---

### 4. advanced_search.py
**Advanced search features**

Demonstrates:
- Filtering by language, file type, path
- Pagination for large result sets
- Batch search (parallel queries)
- Result caching strategies
- Custom ranking and filtering
- Query expansion with synonyms
- Search result highlighting

**Run:**
```bash
python examples/advanced_search.py
```

**Best for:** Power users, optimizing search results

---

### 5. mcp_client.py
**MCP integration and Claude Desktop setup**

Demonstrates:
- Available MCP tools and resources
- Calling semantic_search tool
- Calling reindex_codebase tool
- Claude Desktop configuration
- Programmatic MCP client usage
- Complete integration workflow

**Run:**
```bash
python examples/mcp_client.py
```

**Best for:** Integrating with Claude Desktop, building MCP clients

---

## Quick Start

### Install the package:
```bash
pip install semantic-code-search
```

### Run your first example:
```bash
cd /path/to/semantic-mcp-search
python examples/basic_usage.py
```

## Prerequisites

All examples require:
- Python 3.11+
- Package installed: `pip install semantic-code-search`

Some examples may require:
- OpenAI API key (for custom_embeddings.py)
- A codebase to index (defaults to current directory)

## Example Workflow

1. **Start with `basic_usage.py`** to understand the core concepts
2. **Try `indexing.py`** to learn about efficient codebase indexing
3. **Explore `custom_embeddings.py`** to choose the right embedding model
4. **Dive into `advanced_search.py`** for power user features
5. **Set up `mcp_client.py`** to integrate with Claude Desktop

## Common Patterns

### Pattern 1: Basic Search
```python
from semantic_search.searcher import SearchPipeline

pipeline = SearchPipeline(embedding_gen, vector_store)
results = await pipeline.search("database connection", top_k=5)
```

### Pattern 2: Filtered Search
```python
results = await pipeline.search(
    query="authentication",
    top_k=10,
    filters={"language": "python"},
)
```

### Pattern 3: Batch Search
```python
results_dict = await pipeline.batch_search(
    queries=["auth", "database", "api"],
    top_k=3,
)
```

### Pattern 4: Custom Embeddings
```python
from semantic_search.embeddings.base import create_embedding_generator

# Local (default, offline)
embedding_gen = create_embedding_generator(
    provider="c2llm",
    model_name="codefuse-ai/C2LLM-0.5B",
)

# Cloud (requires API key)
embedding_gen = create_embedding_generator(
    provider="openai",
    model_name="text-embedding-3-small",
)
```

## Troubleshooting

### Issue: "No module named 'semantic_search'"
**Solution:** Install the package:
```bash
pip install semantic-code-search
```

### Issue: "CUDA out of memory"
**Solution:** Use CPU instead:
```python
embedding_gen = create_embedding_generator(
    provider="c2llm",
    device="cpu",  # Force CPU
)
```

### Issue: "OPENAI_API_KEY not found"
**Solution:** Set the environment variable:
```bash
export OPENAI_API_KEY="sk-..."
```

### Issue: Slow indexing
**Solution:** Use incremental indexing and file patterns:
```python
stats = await pipeline.index_directory(
    root_path=codebase,
    patterns=["**/*.py"],  # Only Python files
    exclude_patterns=["**/test_*.py"],  # Skip tests
)
```

## Next Steps

After running the examples:
1. Index your own codebase
2. Experiment with different queries
3. Try different embedding providers
4. Set up Claude Desktop integration
5. Build custom search workflows

## Additional Resources

- **README.md**: Project overview and quick start
- **ARCHITECTURE.md**: Deep dive into system design
- **CHANGELOG.md**: Version history and changes
- **docs/release-checklist.md**: Release process documentation

## Contributing

Found a bug or want to add an example? Please:
1. Open an issue on GitHub
2. Or submit a pull request with your example

Make sure examples:
- Are runnable without additional setup
- Include clear comments
- Follow the project's code style
- Demonstrate a single concept clearly

## License

MIT License - see LICENSE file for details
