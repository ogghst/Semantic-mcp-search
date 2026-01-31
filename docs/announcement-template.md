# v0.1.0 Release Announcement Template

## Title: 🎉 Announcing Semantic Code Search v0.1.0: Find Code with Natural Language

I'm excited to announce the first release of **Semantic Code Search MCP Server** - a powerful tool that lets you search your codebase using natural language queries!

## What is Semantic Code Search?

Semantic Code Search is an MCP (Model Context Protocol) server that uses AI embeddings to understand the semantic meaning of your code. Instead of searching for exact text matches, you can ask questions like:

- "How does authentication work?"
- "Find all database connection code"
- "Show me error handling patterns"
- "Where is the API endpoint defined?"

The system returns relevant code snippets with file paths, line numbers, and similarity scores.

## Key Features

### 🔍 Intelligent Semantic Search
- Natural language queries powered by AI embeddings
- High-performance search with caching and query expansion
- Result ranking with configurable thresholds
- Support for filters (language, file type, path)

### 🧠 Smart Code Indexing
- Tree-sitter based AST-aware chunking
- Merkle tree incremental indexing (only re-index changed files!)
- Multi-language support (Python, JS, TS, JSX, TSX)
- Automatic deduplication

### 🔒 Privacy-First & Local
- Default C2LLM-0.5B model (100% offline, no API keys)
- Your code never leaves your machine
- Optional cloud embeddings (OpenAI) if preferred

### 🤖 MCP Integration
- Works seamlessly with Claude Desktop
- Full Model Context Protocol implementation
- Easy configuration and setup

### ⚡ High Performance
- Query latency: <100ms (cached), <500ms (uncached)
- Incremental indexing: detects changes via Merkle trees
- LRU cache for repeated queries
- Batch processing for embeddings

## Quick Start

### Installation

```bash
pip install semantic-code-search
```

### Basic Usage

```python
from semantic_search import get_settings
from semantic_search.searcher import SearchPipeline
from semantic_search.storage.factory import create_vector_store
from semantic_search.embeddings.base import create_embedding_generator

# Initialize
settings = get_settings()
embedding_gen = create_embedding_generator(
    provider="c2llm",
    model_name="codefuse-ai/C2LLM-0.5B",
)
vector_store = await create_vector_store(backend="chromadb")

# Search
pipeline = SearchPipeline(embedding_gen, vector_store)
results = await pipeline.search(
    query="How does authentication work?",
    top_k=5,
)
```

### With Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "semantic-search": {
      "command": "semantic-search",
      "args": ["--codebase-path", "/path/to/your/code"]
    }
  }
}
```

Then ask Claude: "Search for how authentication is implemented"

## Examples

The project includes 5 comprehensive examples:

1. **basic_usage.py** - Simple search example
2. **indexing.py** - Advanced indexing features
3. **custom_embeddings.py** - Using different embedding providers
4. **advanced_search.py** - Filters, pagination, batch search
5. **mcp_client.py** - MCP integration and Claude Desktop setup

## Under the Hood

### Architecture
- **Embeddings**: Pluggable providers (C2LLM, HuggingFace, OpenAI)
- **Storage**: ChromaDB vector store (abstract interface for Qdrant, LanceDB)
- **Parsing**: Tree-sitter for multi-language AST chunking
- **Indexing**: Merkle tree for efficient change detection
- **Protocol**: Model Context Protocol (MCP) for AI agent integration

### Performance
- **Query Latency**: <100ms (cached), <500ms (uncached)
- **Indexing Speed**: ~100-200 files/second
- **Memory Usage**: ~500MB with C2LLM model
- **Cache Hit Rate**: 60-80% for typical workflows

## Roadmap

Planned for future releases:
- [ ] HTTP/REST API alternative to MCP
- [ ] Additional vector stores (LanceDB, Qdrant)
- [ ] Cross-encoder reranking
- [ ] Web UI
- [ ] VS Code extension
- [ ] Git integration (search by commit, branch)

## Documentation

- 📖 [GitHub Repository](https://github.com/yourusername/semantic-mcp-search)
- 📚 [Architecture Documentation](https://github.com/yourusername/semantic-mcp-search/blob/main/ARCHITECTURE.md)
- 💡 [Examples](https://github.com/yourusername/semantic-mcp-search/tree/main/examples)
- 📝 [CHANGELOG](https://github.com/yourusername/semantic-mcp-search/blob/main/CHANGELOG.md)

## Contributing

Contributions are welcome! Please feel free to submit issues, feature requests, or pull requests.

## License

MIT License - see [LICENSE](https://github.com/yourusername/semantic-mcp-search/blob/main/LICENSE) for details.

## Support

- Issues: [GitHub Issues](https://github.com/yourusername/semantic-mcp-search/issues)
- Discussions: [GitHub Discussions](https://github.com/yourusername/semantic-mcp-search/discussions)

---

**Try it out today and transform how you search your codebase!**

```bash
pip install semantic-code-search
semantic-search --codebase-path /path/to/your/code
```

---

## Hashtags for Social Media

#Python #SemanticSearch #MCP #CodeSearch #AI #DeveloperTools #OpenSource #MachineLearning #ClaudeDesktop

## Alternative Shorter Announcement

**🚀 Just released: Semantic Code Search v0.1.0!**

Find code using natural language instead of grep. Powered by AI embeddings, works offline, integrates with Claude Desktop.

```bash
pip install semantic-code-search
```

Ask questions like "How does authentication work?" and get relevant code snippets with line numbers.

Features:
- 🔍 Semantic search with natural language
- 🧠 AST-aware code chunking with Tree-sitter
- 🔒 Local-first with C2LLM embeddings
- 🤖 Full MCP server integration
- ⚡ <100ms query latency

GitHub: https://github.com/yourusername/semantic-mcp-search

#Python #CodeSearch #AI #MCP
