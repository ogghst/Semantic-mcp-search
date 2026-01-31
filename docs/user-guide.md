# User Guide

Complete guide to installing, configuring, and using the Semantic Codebase Search MCP Server.

## Table of Contents

- [Introduction](#introduction)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Usage](#usage)
- [Common Use Cases](#common-use-cases)
- [Troubleshooting](#troubleshooting)
- [Advanced Topics](#advanced-topics)

---

## Introduction

The Semantic Codebase Search MCP Server provides intelligent code search capabilities using vector embeddings and tree-sitter parsing. Unlike traditional text search, it understands the semantic meaning of your queries and finds relevant code even when keywords don't match.

### Key Features

- **Semantic Search**: Find code by meaning, not just keywords
- **Multi-Language Support**: Python, JavaScript, TypeScript, Go, Rust, and more
- **AST-Based Parsing**: Uses tree-sitter for accurate code structure understanding
- **Incremental Indexing**: Only reindexes changed files using Merkle trees
- **Pluggable Architecture**: Configure embedding providers and vector stores
- **Privacy First**: Local-first with optional cloud embeddings

### What Makes It Different

| Traditional Search | Semantic Search |
|-------------------|-----------------|
| Find exact keyword matches | Understands meaning |
| Misses synonyms and related concepts | Finds semantically similar code |
| Requires precise terms | Works with natural language |
| Limited to text matching | Understands code context |

**Example**:
- Query: "how to handle errors?"
- Traditional: Finds files with "error" in the name
- Semantic: Finds try/catch blocks, error handling functions, exception classes, etc.

---

## Installation

### Requirements

- Python 3.11 or higher
- 2GB RAM minimum (4GB+ recommended)
- 500MB disk space for vector store

### Option 1: Install from PyPI (Recommended when published)

```bash
pip install semantic-code-search
```

### Option 2: Install from Source

```bash
git clone https://github.com/yourusername/semantic-mcp-search.git
cd semantic-mcp-search
pip install -e .
```

### Option 3: Install with Extra Dependencies

```bash
# With OpenAI support
pip install -e ".[openai]"

# With all development tools
pip install -e ".[dev]"
```

### Verify Installation

```bash
python -c "import semantic_search; print(semantic_search.__version__)"
# Output: 0.1.0
```

---

## Quick Start

### 1. Create Configuration File

Create a `.env` file in your project root:

```bash
# MCP Server Settings
MCP_HOST=localhost
MCP_PORT=8000
MCP_TRANSPORT=stdio

# Vector Store
VECTORSTORE_TYPE=chroma
VECTORSTORE_PATH=./data/vectorstore

# Embeddings (choose one)
# Option 1: OpenAI (requires API key)
EMBEDDINGS_PROVIDER=openai
EMBEDDINGS_MODEL=text-embedding-3-small
EMBEDDINGS_API_KEY=sk-your-key-here

# Option 2: C2LLM (local, free)
EMBEDDINGS_PROVIDER=c2llm
EMBEDDINGS_MODEL=codefuse-ai/C2LLM-0.5B

# Option 3: Sentence Transformers (local, free)
EMBEDDINGS_PROVIDER=sentence-transformers
EMBEDDINGS_MODEL=all-MiniLM-L6-v2

# Codebase Path
PATHS_CODEBASE_PATH=./codebase
```

### 2. Start the MCP Server

```bash
# Using the CLI
semantic-search start

# Or using Python module
python -m semantic_search
```

The server will:
1. Load configuration
2. Initialize the vector store
3. Start watching for file changes
4. Begin indexing your codebase

### 3. Perform Your First Search

The server exposes MCP tools that you can call:

```json
{
  "tool": "semantic_search",
  "arguments": {
    "query": "how is authentication handled?"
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

## Configuration

### Configuration Methods

The server can be configured in three ways (in order of precedence):

1. **Environment Variables** (`.env` file or system environment)
2. **Configuration File** (`semantic_search.toml`)
3. **Default Values**

### Environment Variables

#### MCP Server

| Variable | Default | Description |
|----------|---------|-------------|
| `MCP_HOST` | localhost | Server host |
| `MCP_PORT` | 8000 | Server port |
| `MCP_TRANSPORT` | stdio | Transport type (stdio/http) |
| `MCP_TIMEOUT` | 30 | Request timeout (seconds) |
| `MCP_MAX_CONNECTIONS` | 100 | Max concurrent connections |

#### Vector Store

| Variable | Default | Description |
|----------|---------|-------------|
| `VECTORSTORE_TYPE` | chroma | Vector store type |
| `VECTORSTORE_PATH` | ./data/vectorstore | Storage path |
| `VECTORSTORE_COLLECTION_NAME` | semantic_search | Collection name |
| `VECTORSTORE_DISTANCE_METRIC` | cosine | Distance metric |

#### Embeddings

| Variable | Default | Description |
|----------|---------|-------------|
| `EMBEDDINGS_PROVIDER` | openai | Provider (openai/c2llm/sentence-transformers) |
| `EMBEDDINGS_MODEL` | text-embedding-ada-002 | Model name |
| `EMBEDDINGS_BATCH_SIZE` | 100 | Batch size |
| `EMBEDDINGS_API_KEY` | None | API key (if required) |
| `EMBEDDINGS_BASE_URL` | None | Custom API URL |

#### Indexing

| Variable | Default | Description |
|----------|---------|-------------|
| `INDEXING_CHUNK_SIZE` | 1000 | Chunk size (characters) |
| `INDEXING_CHUNK_OVERLAP` | 200 | Overlap (characters) |
| `INDEXING_MAX_FILE_SIZE` | 10485760 | Max file size (bytes, 10MB) |
| `INDEXING_SUPPORTED_EXTENSIONS` | .py,.js,.ts,.md,.txt | File types to index |

#### Paths

| Variable | Default | Description |
|----------|---------|-------------|
| `PATHS_CODEBASE_PATH` | ./codebase | Codebase directory |
| `PATHS_IGNORE_PATTERNS` | node_modules,.git,venv | Patterns to ignore |

### Configuration File Example

Create `semantic_search.toml`:

```toml
[mcp_server]
host = "localhost"
port = 8000
transport = "stdio"

[vectorstore]
type = "chroma"
path = "./data/vectorstore"
collection_name = "semantic_search"
distance_metric = "cosine"

[embeddings]
provider = "openai"
model = "text-embedding-3-small"
batch_size = 100
api_key = "sk-your-key-here"

[indexing]
chunk_size = 1000
chunk_overlap = 200
max_file_size = 10485760
supported_extensions = [".py", ".js", ".ts", ".md"]

[paths]
codebase_path = "./codebase"
ignore_patterns = [
    "**/node_modules/**",
    "**/.git/**",
    "**/venv/**"
]
```

---

## Usage

### Command Line Interface

#### Start Server

```bash
# Start with default config
semantic-search start

# Start with custom port
semantic-search start --port 9000

# Start with HTTP transport
semantic-search start --transport http

# Start in debug mode
semantic-search start --debug

# Start with specific config file
semantic-search start --config /path/to/config.toml
```

#### Index Codebase

```bash
# Index current directory
semantic-search index .

# Index specific path
semantic-search index ./src

# Force reindex
semantic-search index --force ./src

# Index with verbose output
semantic-search index --verbose ./src
```

#### Search via CLI

```bash
# Basic search
semantic-search search "authentication middleware"

# Search with language filter
semantic-search search "JWT validation" --language python

# Search with path filter
semantic-search search "database connection" --path "src/db/*"

# Get top 20 results
semantic-search search "error handling" --top-k 20
```

#### Check Status

```bash
# Get indexing status
semantic-search status

# Get detailed info
semantic-search status --verbose

# Monitor in real-time
semantic-search status --watch
```

### Python API

#### Basic Usage

```python
from semantic_search import SearchPipeline, get_settings
from semantic_search.storage import ChromaDBVectorStore
from semantic_search.embeddings import OpenAIEmbeddingGenerator

# Load configuration
settings = get_settings()

# Initialize components
embedder = OpenAIEmbeddingGenerator(
    api_key=settings.embeddings.api_key,
    model=settings.embeddings.model
)
vector_store = ChromaDBVectorStore(path=settings.vectorstore.path)

# Create search pipeline
pipeline = SearchPipeline(
    embedding_generator=embedder,
    vector_store=vector_store
)

# Perform search
results = await pipeline.search("authentication middleware")

# Print results
for result in results:
    print(f"{result.chunk.file_path}:{result.chunk.start_line}")
    print(f"Score: {result.score:.2f}")
    print(f"Code:\n{result.chunk.content}\n")
```

#### Advanced Usage

```python
from semantic_search.searcher import SearchPipeline
from semantic_search.processing.chunker import TreeSitterChunker

# Custom chunking
chunker = TreeSitterChunker()
chunks = chunker.chunk_file(Path("src/main.py"))

# Batch search
queries = ["auth", "login", "token"]
results = await pipeline.batch_search(queries, top_k=5)

# Get cache statistics
stats = pipeline.get_cache_stats()
print(f"Cache hit rate: {stats['hit_rate']:.2%}")

# Health check
health = await pipeline.health_check()
print(f"Status: {health['status']}")
```

### MCP Client Integration

The server implements the Model Context Protocol. Here's how to integrate with different clients:

#### Claude Desktop Integration

Add to your Claude Desktop MCP config:

```json
{
  "mcpServers": {
    "semantic-search": {
      "command": "semantic-search",
      "args": ["start"],
      "env": {
        "EMBEDDINGS_PROVIDER": "openai",
        "EMBEDDINGS_API_KEY": "sk-your-key",
        "PATHS_CODEBASE_PATH": "/path/to/your/code"
      }
    }
  }
}
```

#### Custom MCP Client

```python
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    server_params = StdioServerParameters(
        command="semantic-search",
        args=["start"]
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            # Initialize
            await session.initialize()

            # List tools
            tools = await session.list_tools()
            print(tools)

            # Call semantic search
            result = await session.call_tool(
                "semantic_search",
                arguments={"query": "authentication"}
            )
            print(result)
```

---

## Common Use Cases

### 1. Finding Similar Functions

**Scenario**: You want to find all validation functions similar to an existing one.

**Query**:
```json
{
  "query": "function that validates email addresses",
  "filters": {
    "language": "python"
  }
}
```

**Use Case**: Code review, finding duplication, understanding patterns.

### 2. Understanding Authentication Flow

**Scenario**: New to the codebase, want to understand how authentication works.

**Queries**:
1. `"how is authentication handled?"` - Get overview
2. `"JWT token verification"` - Get specific implementation
3. `"login endpoint"` - Find entry point

**Use Case**: Onboarding, code exploration.

### 3. Finding Error Handling Patterns

**Scenario**: Want to see how errors are handled across the codebase.

**Query**:
```json
{
  "query": "error handling and exception management",
  "filters": {
    "path_filter": "src/*"
  }
}
```

**Use Case**: Consistency, learning patterns.

### 4. Locating Database Operations

**Scenario**: Need to find all database query code.

**Query**:
```json
{
  "query": "database queries and CRUD operations",
  "filters": {
    "language": "python"
  }
}
```

**Use Case**: Refactoring, optimization, debugging.

### 5. Finding Test Files

**Scenario**: Want to understand testing patterns.

**Query**:
```json
{
  "query": "unit tests for authentication",
  "filters": {
    "path_filter": "tests/*"
  }
}
```

**Use Case**: Understanding test coverage, writing new tests.

---

## Troubleshooting

### Common Issues

#### Issue: "No results found"

**Possible Causes**:
1. Codebase not indexed yet
2. Query too specific
3. Filters too restrictive

**Solutions**:
```bash
# Check indexing status
semantic-search status

# Wait for indexing to complete
# Try broader query
semantic-search search "authentication" --top-k 20

# Remove filters
semantic-search search "authentication"
```

#### Issue: "ImportError: No module named 'tree_sitter'"

**Solution**:
```bash
pip install tree-sitter tree-sitter-languages
```

#### Issue: "API key invalid" (OpenAI)

**Solution**:
```bash
# Set API key in .env
echo "EMBEDDINGS_API_KEY=sk-your-key-here" >> .env

# Or export directly
export EMBEDDINGS_API_KEY=sk-your-key-here
```

#### Issue: Slow indexing

**Solutions**:
```bash
# Reduce batch size
export INDEXING_CHUNK_SIZE=500

# Increase worker count
export PERFORMANCE_WORKER_COUNT=8

# Use local embeddings (faster, no API calls)
export EMBEDDINGS_PROVIDER=c2llm
```

#### Issue: Out of memory

**Solutions**:
```bash
# Reduce cache size
export PERFORMANCE_CACHE_SIZE=500

# Reduce batch size
export EMBEDDINGS_BATCH_SIZE=50

# Clear vector store and reindex
rm -rf ./data/vectorstore
semantic-search index --force
```

### Debug Mode

Enable debug logging:

```bash
# Via environment
export LOG_LEVEL=DEBUG
semantic-search start

# Via CLI
semantic-search start --debug
```

### Health Check

```python
# Python API
health = await pipeline.health_check()
print(health)

# CLI
semantic-search status --verbose
```

### Getting Help

```bash
# General help
semantic-search --help

# Command-specific help
semantic-search search --help
semantic-search index --help

# Version info
semantic-search --version
```

---

## Advanced Topics

### Custom Embedding Provider

```python
from semantic_search.embeddings.base import EmbeddingGenerator

class CustomEmbedder(EmbeddingGenerator):
    def __init__(self, model_path: str):
        self.model = self._load_model(model_path)

    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        # Your custom embedding logic
        return [self._embed(text) for text in texts]

    def get_dimension(self) -> int:
        return 768

# Use in config
# EMBEDDINGS_PROVIDER=custom
# EMBEDDINGS_MODEL=/path/to/model
```

### Custom Vector Store Backend

```python
from semantic_search.storage.base import VectorStore, SearchResult

class CustomVectorStore(VectorStore):
    def __init__(self, connection_string: str):
        self.client = self._connect(connection_string)

    async def add(self, id, embedding, metadata, content):
        # Your storage logic
        pass

    async def search(self, query_embedding, limit=10, filters=None):
        # Your search logic
        return [SearchResult(...)]

    # Implement other methods...
```

### Performance Tuning

```python
# High-performance configuration
pipeline = SearchPipeline(
    embedding_generator=embedder,
    vector_store=vector_store,
    cache_size=256,        # Larger cache
    cache_ttl=600,         # Longer TTL
    min_score=0.6,         # Lower threshold for more results
    enable_hybrid=True     # Hybrid search
)

# Batch operations
embeddings = await embedder.embed_batch(large_text_list)
await vector_store.add_batch(ids, embeddings, metadatas, contents)
```

### Monitoring

```python
# Cache performance
stats = pipeline.get_cache_stats()
if stats['hit_rate'] < 0.5:
    # Increase cache size
    pipeline.cache_size *= 2

# Vector store statistics
count = await vector_store.count()
print(f"Indexed chunks: {count}")

# Health monitoring
health = await pipeline.health_check()
if health['status'] != 'healthy':
    # Handle unhealthy state
    pass
```

### Security Best Practices

1. **API Keys**: Never commit `.env` files
   ```bash
   echo ".env" >> .gitignore
   ```

2. **File Permissions**: Secure sensitive files
   ```bash
   chmod 600 .env
   ```

3. **Network Security**: Use HTTPS for remote embeddings
   ```bash
   export EMBEDDINGS_BASE_URL=https://api.example.com
   ```

4. **Input Validation**: Always validate user input
   ```python
   from semantic_search.server.tools import SemanticSearchParams

   # This will validate automatically
   params = SemanticSearchParams(**user_input)
   ```

---

## Next Steps

- **API Reference**: See [api.md](./api.md) for complete API documentation
- **Architecture**: Read [ARCHITECTURE.md](../ARCHITECTURE.md) for system design
- **OpenAPI Spec**: See [openapi.yaml](./openapi.yaml) for HTTP API details
- **Contributing**: See [CONTRIBUTING.md](../CONTRIBUTING.md) to contribute

---

## Examples Repository

Check out the [examples](../examples/) directory for:
- Complete working examples
- Integration samples
- Performance benchmarks
- Custom implementations

---

## Support

- **Issues**: https://github.com/yourusername/semantic-mcp-search/issues
- **Discussions**: https://github.com/yourusername/semantic-mcp-search/discussions
- **Documentation**: https://github.com/yourusername/semantic-mcp-search/wiki

---

## License

MIT License - see [LICENSE](../LICENSE) for details.
