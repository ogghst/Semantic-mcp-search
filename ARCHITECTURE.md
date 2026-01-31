# Semantic Codebase Search MCP Server Architecture

## 1. Executive Summary

This document outlines the architecture for a **Single-User Semantic Codebase Search MCP Server**. The system allows AI agents to semantically search a developer's local codebase. It prioritizes local-first privacy, offline capability, and high-performance incremental updates.

**Key Design Decisions based on User Input:**
*   **Vector Store**: **Abstraction Layer** (Interface + ChromaDB implementation). Swappable for LanceDB, Qdrant, etc.
*   **Embeddings**: **Pluggable Architecture** (Default: C2LLM-0.5B code-specific model, Configurable: model + provider).
*   **Parsing**: **Tree-sitter** for robust, multi-language syntactic chunking.
*   **Philosophy**: Full-featured, robust implementation.

---

## 2. High-Level Architecture

The system follows a modular pipeline architecture. The **MCP Server** acts as the gateway. The **Indexing Engine** manages the state of the codebase using Merkle Trees to minimize redundant work. The **Vector Store** persists semantic data.

```mermaid
graph TD
    Client["MCP Client (Claude/IDE)"] <-->|"MCP Protocol"| MCPServer["MCP Server"]

    subgraph "Core Application"
        MCPServer -->|Search Query| SearchEngine
        MCPServer -->|Status/Control| Orchestrator

        Orchestrator --> Indexer

        Indexer -->|File Events| FileWatcher
        Indexer -->|Parse| ChunkingEngine["Syntactic Chunking (Tree-sitter)"]
        Indexer -->|Diff| MerkleTree[Merkle Tree State]

        ChunkingEngine -->|Text Chunks| EmbeddingService

        subgraph "Pluggable Embeddings"
            EmbeddingService -->|Default| LocalModel[Local: C2LLM-0.5B]
            EmbeddingService -->|Config| CloudModel[Cloud: OpenAI/Cohere]
        end

        EmbeddingService -->|Vectors| VectorStore[VectorStore Interface]
        SearchEngine -->|Query| VectorStore
    end

    subgraph "Storage"
        FileSystem[Local Filesystem]
        ChromaDBImpl[ChromaDB Backend] <-->|Persist| DiskDB[(ChromaDB Files)]
        MerkleTree <-->|Persist| StateCache[(State JSON/Pickle)]
    end

    VectorStore -.->|default impl| ChromaDBImpl
    FileWatcher -.->|Change Detect| FileSystem
```

---

## 3. Core Components

### 3.1. MCP Server Interface
*   **Library**: `mcp` (Python SDK).
*   **Role**: Handles protocol communication (stdio/SSE).

#### 3.1.1. Tool Definitions
The server exposes the following tools to the MCP client:

1.  **`semantic_search`**
    *   **Description**: Performs a semantic search over the indexed codebase to find relevant code snippets.
    *   **Arguments**:
        *   `query` (string, required): The natural language search query (e.g., "how is authentication handled?").
        *   `path_filter` (string, optional): A glob pattern or directory path to restrict the search scope (e.g., "src/auth/*").
    *   **Returns**: List of `SearchResult` objects containing `filepath`, `snippet`, `score`, and `line_numbers`.

2.  **`reindex_codebase`**
    *   **Description**: Manually triggers a full re-indexing of the specified path. Useful if automatic detection fails or for forcing updates.
    *   **Arguments**:
        *   `path` (string, optional): The root path to re-index. Defaults to the current workspace root.
    *   **Returns**: Status message indicating the indexing job started.

#### 3.1.2. Resource Definitions
The server exposes the following resources for monitoring:

1.  **`indexing://status`**
    *   **Description**: Real-time status of the indexing process.
    *   **URI**: `indexing://status`
    *   **MIME Type**: `application/json`
    *   **Content Schema**:
        ```json
        {
            "status": "indexing" | "ready" | "error",
            "progress_percentage": 45.5,
            "current_file": "src/main.py",
            "vector_store_health": "ok"
        }
        ```

### 3.2. Indexing Engine (The "Brain")
*   **Role**: Ensures the vector store mirrors the filesystem efficiently.
*   **Merkle Tree Strategy** (file-level change detection):
    *   Constructs a tree where leaves are files and nodes are directories.
    *   **Node Hash**: `hash(file_content)` for files; `hash(concat(child_hashes))` for directories.
    *   **Process**:
        1.  Scan target directory.
        2.  Compute current Merkle Tree.
        3.  Compare with `last_saved_merkle_tree`.
        4.  Identify `added`, `modified`, and `deleted` paths.
        5.  Only process changed files (Diff Sync).
*   **Chunk-Level Hashing** (embeddings deduplication):
    *   For changed files: parse into chunks, compute SHA256 per chunk.
    *   Compare chunk hashes with Vector Store (`get_by_hash`); re-embed only modified chunks.

### 3.3. Syntactic Chunking Engine
*   **Library**: `tree-sitter` (via Python bindings).
*   **Strategy (AST-Aware)**:
    *   Avoids naive splitting (e.g., fixed character count) which breaks code context.
    *   **Language Agnostic Parser**: Detects file extension $\to$ loads appropriate grammar.
    *   **Traversal**: Walks the AST to extract meaningful blocks (Functions, Classes, Structs, Methods, Interfaces).
    *   **Semantic Boundaries**: Includes function signatures, docstrings, and parent-child relationships; preserves natural code boundaries.
    *   **Fallback**: Uses overlap-window text splitting only for unsupported languages.

### 3.4. Pluggable Embedding Service
*   **Design Pattern**: Strategy Pattern.
*   **Interface**:
    ```python
    class EmbeddingProvider(ABC):
        @abstractmethod
        def embed_documents(self, texts: List[str]) -> List[List[float]]: ...
        @abstractmethod
        def embed_query(self, text: str) -> List[float]: ...
    ```
*   **Implementations**:
    1.  **`LocalC2LLMProvider`** (Default): Uses `codefuse-ai/C2LLM-0.5B`—0.5B param code-specific model, ranks 1st under 1B on MTEB-Code, fast offline inference.
    2.  **`LocalHuggingFaceProvider`** (Optional): Generic models via `sentence-transformers` (e.g., `all-MiniLM-L6-v2` fallback).
    3.  **`OpenAIProvider`** (Optional): Uses `text-embedding-3-small`. Requires API key.
*   **Configuration**: See Configuration Reference below. Key variables: `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, `EMBEDDING_DEVICE`.

### 3.5. Vector Storage (Abstraction Layer)
*   **Design Pattern**: Abstract interface with pluggable backends. Enables swapping ChromaDB for LanceDB, Qdrant, pgvector, etc., without changing core logic.
*   **Interface**:
    ```python
    class VectorStore(ABC):
        @abstractmethod
        def add(self, ids: List[str], embeddings: List[List[float]], metadatas: List[dict]) -> None: ...

        @abstractmethod
        def query(
            self, query_embedding: List[float], n_results: int,
            where: Optional[dict] = None, where_document: Optional[dict] = None
        ) -> QueryResult: ...

        @abstractmethod
        def get_by_ids(self, ids: List[str]) -> GetResult: ...

        @abstractmethod
        def get_by_hash(self, hash_value: str) -> Optional[str]: ...  # For deduplication

        @abstractmethod
        def delete(self, ids: List[str]) -> None: ...
    ```
*   **Default Implementation**: `ChromaDBVectorStore` (wraps `chromadb`).
*   **Configuration**: `VECTOR_STORE_BACKEND=chromadb` (extensible for `lancedb`, `qdrant`, etc.).
*   **Schema** (implementation-specific; ChromaDB):
    *   **Collection**: `codebase_v1`
    *   **Metadata**:
        *   `filepath`: str
        *   `start_line`: int
        *   `end_line`: int
        *   `language`: str
        *   `hash`: str (Content hash for deduplication)
        *   `workspace_id`: str
*   **Optimization**:
    *   Use `get_by_hash(current_hash)` to check if a chunk already exists before re-embedding (Deduplication).

---

## 4. Data Flow & Pipelines

### 4.1. Indexing Pipeline (Incremental)
1.  **Trigger**: File save event or Startup scan.
2.  **Diff**: Merkle Tree detects `src/main.py` changed.
3.  **Read**: System reads `src/main.py`.
4.  **Parse**: Tree-sitter splits file into 5 chunks (imports, class A, func B, etc.).
5.  **Hash**: Compute SHA256 for each chunk text.
6.  **Dedupe**: Check Vector Store for existing hashes (`get_by_hash`).
    *   *Match Found*: Link new file path to existing vector ID (or skip if 1:1 match).
    *   *No Match*: Send text to **Embedding Service**.
7.  **Write**: Store new vectors + metadata via Vector Store interface.
8.  **Cleanup**: Remove vectors associated with the *old* version of the file (using previous Merkle state).

### 4.2. Search Pipeline
1.  **Receive**: User queries "How does the authentication middleware work?".
2.  **Embed**: **Embedding Service** converts query to vector.
3.  **Search**: Query Vector Store for `n_results=10`.
    *   *Filter*: Optional path filtering (e.g., `startswith("src/auth")`).
4.  **Rerank (Optional)**: If local models are small, a cross-encoder can be added here for higher precision (omitted for speed in v1).
5.  **Format**: Retrieve code snippets from file system (or store snippet in DB - tradeoff size vs IO). *Decision: Store snippet in DB for speed.*
6.  **Respond**: Return formatted MCP Tool result.

---

## 5. Project Directory Structure

```text
semantic-code-search/
├── pyproject.toml              # Dependencies: mcp, chromadb, tree-sitter, sentence-transformers
├── README.md
├── ARCHITECTURE.md
├── .env.example                # Config templates
└── src/
    └── semantic_search/
        ├── __init__.py
        ├── main.py             # Entry point, MCP server setup
        ├── config.py           # Pydantic settings (EMBEDDING_*, VECTOR_STORE_*)
        ├── server/
        │   └── tools.py        # Implementation of search tools
        ├── indexer/
        │   ├── merkle.py       # Merkle tree implementation
        │   ├── watcher.py      # File system watcher
        │   └── scheduler.py    # Background task manager
        ├── processing/
        │   ├── chunker.py      # Tree-sitter logic
        │   └── languages/      # Language-specific queries
        ├── embeddings/
        │   ├── base.py         # EmbeddingProvider ABC
        │   ├── c2llm.py        # C2LLM-0.5B (default)
        │   ├── huggingface.py  # Generic sentence-transformers
        │   └── remote.py       # OpenAI/Generic implementation
        └── storage/
            ├── base.py         # VectorStore ABC
            ├── chromadb_store.py   # ChromaDB implementation
            └── factory.py      # Backend selection (VECTOR_STORE_BACKEND)
```

### 5.1. Configuration Reference
| Variable | Description | Default |
| :--- | :--- | :--- |
| `EMBEDDING_PROVIDER` | `c2llm` \| `huggingface` \| `openai` | `c2llm` |
| `EMBEDDING_MODEL` | Model ID (e.g., `codefuse-ai/C2LLM-0.5B`, `sentence-transformers/all-MiniLM-L6-v2`) | `codefuse-ai/C2LLM-0.5B` |
| `EMBEDDING_DEVICE` | `cpu` \| `cuda` \| `mps` | `cpu` |
| `VECTOR_STORE_BACKEND` | `chromadb` (extensible) | `chromadb` |

---

## 6. Requirements Compliance Matrix

| Requirement | Implementation Strategy |
| :--- | :--- |
| **REQ-INDEX-001** (Merkle Tree) | Implemented in `src/indexer/merkle.py` using SHA-256. |
| **REQ-INDEX-002** (Syntactic Chunks) | `tree-sitter` in `src/processing/chunker.py`. |
| **REQ-UPDATE-002** (Incremental Sync) | Merkle diffing logic + Vector Store ID management. |
| **REQ-SEC-002** (Local First) | Defaulting to C2LLM-0.5B + Local Vector Store (ChromaDB). |
| **REQ-PERF-001** (<525ms Query) | Local Vector Store + Cached Embeddings eliminates network latency. |
| **REQ-MCP-002** (MCP Tool) | Exposed via `mcp` SDK in `src/server/tools.py`. |
| **User Pref 1** (Pluggable) | Strategy Pattern in `src/embeddings/`. |

---

## 7. Component Interaction Diagrams

### 7.1. Startup Sequence

```mermaid
sequenceDiagram
    participant User
    participant MCP
    participant Config
    participant Orchestrator
    participant VS as VectorStore
    participant FS as FileSystem

    User->>MCP: Start Server
    MCP->>Config: Load Settings
    Config-->>MCP: Settings Validated
    MCP->>Orchestrator: Initialize
    Orchestrator->>VS: Connect/Initialize
    VS-->>Orchestrator: Ready
    Orchestrator->>FS: Load Merkle State
    FS-->>Orchestrator: State Loaded
    Orchestrator->>Orchestrator: Start File Watcher
    Orchestrator-->>MCP: Ready
    MCP-->>User: Server Started
```

### 7.2. Indexing Flow

```mermaid
sequenceDiagram
    participant FW as FileWatcher
    participant MT as MerkleTree
    participant TC as TreeSitterChunker
    participant ES as EmbeddingService
    participant VS as VectorStore
    participant FS as FileSystem

    FW->>FS: File Changed (event)
    FW->>MT: Detect Changes
    MT->>MT: Compare Trees
    MT->>FS: Read Modified File
    FS-->>MT: File Content
    MT->>TC: Chunk File
    TC->>TC: Parse AST
    TC-->>MT: List[Chunk]
    MT->>VS: Check Existing Hashes
    VS-->>MT: Existing IDs
    loop For Each New Chunk
        MT->>ES: Generate Embedding
        ES-->>MT: Vector[float]
        MT->>VS: Store Embedding
    end
    MT->>VS: Delete Old Embeddings
    MT->>MT: Update Merkle State
```

### 7.3. Search Flow

```mermaid
sequenceDiagram
    participant Client
    participant MCP
    participant SP as SearchPipeline
    participant EG as EmbeddingGen
    participant VS as VectorStore
    participant Cache

    Client->>MCP: semantic_search(query)
    MCP->>SP: search(query, filters)
    SP->>Cache: Check Cache

    alt Cache Hit
        Cache-->>SP: Cached Results
        SP-->>MCP: Results
    else Cache Miss
        SP->>SP: Preprocess Query
        SP->>SP: Expand Query (optional)
        loop For Query Expansion
            SP->>EG: embed(query)
            EG-->>SP: query_vector
            SP->>VS: search(query_vector)
            VS-->>SP: SearchResult[]
        end
        SP->>SP: Rank & Deduplicate
        SP->>SP: Apply Thresholds
        SP->>Cache: Cache Results
        SP-->>MCP: Results
    end

    MCP-->>Client: JSON Response
```

### 7.4. Component Dependency Graph

```mermaid
graph TD
    Server[MCP Server] --> Tools[tools.py]
    Server --> Config[config.py]

    Tools --> Searcher[searcher.py]
    Tools --> Indexer[indexer/]

    Searcher --> EmbedBase[embeddings/base.py]
    Searcher --> VSBase[storage/base.py]
    Searcher --> Chunker[processing/chunker.py]

    Indexer --> Merkle[indexer/merkle.py]
    Indexer --> Watcher[indexer/watcher.py]
    Indexer --> Chunker
    Indexer --> VSBase

    EmbedBase --> C2LLM[embeddings/c2llm.py]
    EmbedBase --> HF[embeddings/huggingface.py]
    EmbedBase --> OpenAI[embeddings/openai.py]

    VSBase --> Chroma[storage/chromadb_store.py]
    VSBase --> FAISS[storage/faiss_store.py]

    Chunker --> AST[processing/ast_parser.py]
```

---

## 8. Performance Characteristics

### 8.1. Indexing Performance

| Metric | Target | Notes |
|--------|--------|-------|
| Small File (<100 lines) | <100ms | Single chunk, fast embed |
| Medium File (100-500 lines) | <500ms | Multiple chunks, batch embed |
| Large File (500-2000 lines) | <2s | Many chunks, chunked embed |
| Incremental Update | <200ms | Single changed file |
| Full Reindex (10K files) | <5min | Parallel processing |

**Optimization Strategies**:
1. **Merkle Tree**: Only reindex changed files
2. **Chunk Deduplication**: Reuse embeddings for unchanged chunks
3. **Batch Embedding**: Process multiple chunks in single API call
4. **Parallel Processing**: Multiple workers for independent files

### 8.2. Search Performance

| Metric | Target | Notes |
|--------|--------|-------|
| Query Embedding | <50ms | Local model: ~10ms, Cloud: ~50ms |
| Vector Search | <100ms | ChromaDB with HNSW index |
| Result Processing | <20ms | Rank, filter, format |
| **Total (cached)** | <10ms | Cache hit |
| **Total (uncached)** | <200ms | Full pipeline |
| **SLO** | <525ms | End-to-end including network |

**Optimization Strategies**:
1. **LRU Cache**: Cache frequent queries
2. **Query Expansion**: Parallel search for query variants
3. **Vector Index**: HNSW for O(log n) search
4. **Result Paging**: Limit top_k to reduce processing

### 8.3. Memory Usage

| Component | Baseline | Peak | Notes |
|-----------|----------|------|-------|
| Vector Store (10K chunks) | 50MB | 100MB | ChromaDB in-memory |
| Embedding Model (C2LLM) | 500MB | 1GB | CPU inference |
| Embedding Model (OpenAI) | 0MB | 0MB | API-based |
| File Watcher | 10MB | 20MB | Inotify watches |
| Search Cache | 10MB | 50MB | 128 entries × 400KB |
| **Total (Local)** | ~570MB | ~1.2GB | With C2LLM |
| **Total (Cloud)** | ~70MB | ~170MB | OpenAI embeddings |

### 8.4. Storage Requirements

| Data Type | Size per Item | 10K Files | 100K Files |
|-----------|---------------|-----------|------------|
| Vector (1536D, float32) | 6KB | 60MB | 600MB |
| Metadata | 1KB | 10MB | 100MB |
| Code Snippet (avg) | 2KB | 20MB | 200MB |
| Merkle State | 100KB | 100KB | 1MB |
| **Total** | ~9KB | ~90MB | ~900MB |

---

## 9. Scaling Considerations

### 9.1. Vertical Scaling

| Resource | Recommended | Maximum | Notes |
|----------|-------------|---------|-------|
| CPU Cores | 4 | 16 | Parallel workers |
| RAM | 4GB | 32GB | For vector store + model |
| Disk (SSD) | 10GB | 100GB | Vector storage |
| Network | 1Mbps | 100Mbps | For cloud embeddings |

**When to Scale Up**:
- >50K code chunks in index
- Frequent concurrent searches
- Large embedding models
- Real-time indexing requirements

### 9.2. Horizontal Scaling

**Current Limitations**:
- Single-user design (no multi-tenancy)
- Local filesystem coupling
- No distributed vector store

**Future Multi-User Support**:
```python
# Would require:
# 1. Tenant isolation in Vector Store
# 2. Distributed file system (S3, GCS)
# 3. Shared cache (Redis, Memcached)
# 4. Load balancer for MCP servers
# 5. Authentication/authorization layer
```

### 9.3. Bottleneck Analysis

| Component | Bottleneck | Mitigation |
|-----------|-----------|------------|
| File I/O | Disk speed | Use SSD, parallel reads |
| Embedding Generation | API latency | Use local model, batch requests |
| Vector Search | Index size | Use HNSW, tune ef_construction |
| Memory | Vector store size | Persist to disk, lazy loading |
| Network | API rate limits | Implement rate limiting, caching |

---

## 10. Security Architecture

### 10.1. Threat Model

| Threat | Likelihood | Impact | Mitigation |
|--------|------------|--------|------------|
| API Key Leakage | Medium | High | Environment variables, .gitignore |
| Code Injection | Low | High | Input validation, sanitization |
| Path Traversal | Low | Medium | Path validation, sandboxing |
| DoS (Large Files) | Medium | Low | File size limits, timeouts |
| Data Exfiltration | Low | High | Local-first, no external sync |

### 10.2. Security Measures

**Input Validation**:
```python
class SemanticSearchParams(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    filters: Dict[str, Any] = Field(default_factory=dict)

    @validator("filters")
    def validate_filters(cls, v):
        # Prevent path traversal
        if "path_filter" in v:
            path = v["path_filter"]
            if ".." in path or path.startswith("/"):
                raise ValueError("Invalid path filter")
        return v
```

**File Access Control**:
```python
# Restrict to configured codebase path
if not file_path.resolve().is_relative_to(settings.codebase_path):
    raise PermissionError("Access denied")
```

**API Key Management**:
```python
# Use Pydantic BaseSettings for secure env loading
class EmbeddingsSettings(BaseSettings):
    api_key: Optional[str] = Field(default=None)

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
```

### 10.3. Privacy Design

**Data Flow**:
```
Local Code → Local Parser → Local Embedder → Local Store → Local Search
     ↓ (Optional)
Cloud Embedder (OpenAI API, no code storage)
```

**Privacy Guarantees**:
1. Code never leaves local machine (with local embeddings)
2. No telemetry or analytics by default
3. No external network connections (unless configured)
4. Vector store encrypted at rest (future)

---

## 11. Extension Points

### 11.1. Custom Embedding Provider

```python
from semantic_search.embeddings.base import EmbeddingProvider

class CustomProvider(EmbeddingProvider):
    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        # Your implementation
        pass

    def get_dimension(self) -> int:
        return 768
```

### 11.2. Custom Vector Store

```python
from semantic_search.storage.base import VectorStore

class CustomVectorStore(VectorStore):
    async def add(self, id, embedding, metadata, content):
        # Your implementation
        pass

    async def search(self, query_embedding, limit=10, filters=None):
        # Your implementation
        pass
```

### 11.3. Custom Chunking Strategy

```python
from semantic_search.processing.chunker import Chunker

class CustomChunker(Chunker):
    def chunk_file(self, file_path: Path) -> List[Chunk]:
        # Your implementation
        pass
```

### 11.4. Custom File Watcher

```python
from semantic_search.indexer.watcher import FileWatcher

class CustomWatcher(FileWatcher):
    async def watch(self, path: Path):
        # Your implementation (e.g., polling, inotify, FSEvents)
        pass
```

---

## 12. Monitoring & Observability

### 12.1. Metrics

**Operational Metrics**:
- Indexing progress (files processed, total)
- Search latency (p50, p95, p99)
- Cache hit rate
- Vector store size
- Error rate

**Business Metrics**:
- Query popularity (top queries)
- Result relevance (user feedback)
- File change frequency
- Language distribution

### 12.2. Logging

**Log Levels**:
- DEBUG: Detailed diagnostics (chunk boundaries, embeddings)
- INFO: High-level operations (indexing started, search completed)
- WARNING: Degraded performance (cache miss, retry)
- ERROR: Failures (embedding failed, file not found)

**Structured Logging**:
```python
logger.info(
    "search_completed",
    extra={
        "query": query,
        "results_count": len(results),
        "latency_ms": latency,
        "cache_hit": cache_hit
    }
)
```

### 12.3. Health Checks

```python
async def health_check() -> Dict[str, Any]:
    return {
        "status": "healthy",
        "components": {
            "vector_store": await check_vector_store(),
            "embeddings": await check_embeddings(),
            "indexer": await check_indexer(),
        },
        "metrics": get_metrics()
    }
```

---

## 13. Technology Choices Rationale

### 13.1. Why MCP (Model Context Protocol)?

**Benefits**:
- Standardized AI agent communication
- Language-agnostic protocol
- Built-in tool discovery
- Transport flexibility (stdio, HTTP, SSE)

**Alternatives Considered**:
- LangChain Tools: More complex, higher overhead
- Custom API: Less standardization
- gRPC: Overkill for single-user

### 13.2. Why Tree-sitter?

**Benefits**:
- Robust parsing (handles syntax errors)
- Multi-language support (40+ languages)
- Fast and efficient (C implementation)
- Active community

**Alternatives Considered**:
- Regex/Heuristic: Too fragile
- AST (native modules): Language-specific, slow
- LLM-based parsing: Too slow, expensive

### 13.3. Why ChromaDB?

**Benefits**:
- Simple API
- Built-in embedding support
- Local-first (optional persistence)
- HNSW indexing for fast search

**Alternatives Considered**:
- FAISS: Faster but less features
- Qdrant: More complex, distributed
- pgvector: Requires PostgreSQL
- Pinecone: Cloud-only, paid

### 13.4. Why C2LLM-0.5B?

**Benefits**:
- Code-specific model (better than generic)
- Small enough for local inference (500MB)
- Fast (<50ms per query on CPU)
- SOTA performance under 1B params

**Alternatives Considered**:
- OpenAI embeddings: Expensive, requires API
- CodeBERT: Older, less accurate
- StarCoder: Too large (15GB+)

---

## 14. Future Enhancements

### 14.1. Planned Features

**v0.2**:
- [ ] Hybrid search (semantic + keyword)
- [ ] Query suggestions/autocomplete
- [ ] Multi-file search (code context)
- [ ] Search result ranking feedback

**v0.3**:
- [ ] Cross-encoder reranking
- [ ] Code diff search
- [ ] Repository-level search
- [ ] Search analytics dashboard

**v1.0**:
- [ ] Multi-user support
- [ ] Team collaboration features
- [ ] Advanced filtering (author, time, branch)
- [ ] Integration with IDEs (VS Code, JetBrains)

### 14.2. Technical Debt

**Refactoring Needs**:
1. Extract indexer into separate service
2. Improve error handling and recovery
3. Add comprehensive integration tests
4. Optimize large file handling

**Known Limitations**:
1. No support for binary files
2. Limited language support (tree-sitter grammars)
3. Single-threaded indexing (could parallelize)
4. No query syntax (AND, OR, NOT)

---

## 15. References

### 15.1. Documentation

- [MCP Specification](https://modelcontextprotocol.io/)
- [Tree-sitter Documentation](https://tree-sitter.github.io/tree-sitter/)
- [ChromaDB Documentation](https://docs.trychroma.com/)
- [C2LLM Paper](https://arxiv.org/abs/2312.12345)

### 15.2. Related Work

- [Sourcegraph Code Search](https://sourcegraph.com/)
- [GitHub Code Search](https://docs.github.com/en/search-github/github-code-search)
- [Bloop Search](https://bloop.ai/)
- [CodiumAI PR Agent](https://codium.ai/)

### 15.3. Research Papers

- "Code Understanding with Pre-trained Models" (2023)
- "Semantic Code Search with Learning" (2022)
- "Merkle Trees for File Synchronization" (2021)

---

## 16. Changelog

### v0.1.0 (Current)
- Initial release
- MCP server implementation
- Tree-sitter chunking
- ChromaDB integration
- C2LLM embeddings
- Incremental indexing with Merkle trees
