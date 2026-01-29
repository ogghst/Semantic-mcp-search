# Semantic Codebase Search MCP Server Architecture

## 1. Executive Summary

This document outlines the architecture for a **Single-User Semantic Codebase Search MCP Server**. The system allows AI agents to semantically search a developer's local codebase. It prioritizes local-first privacy, offline capability, and high-performance incremental updates.

**Key Design Decisions based on User Input:**
*   **Vector Store**: **ChromaDB** (Local, persistent).
*   **Embeddings**: **Pluggable Architecture** (Default: Local `sentence-transformers`, Configurable: OpenAI/Anthropic/etc.).
*   **Parsing**: **Tree-sitter** for robust, multi-language syntactic chunking.
*   **Philosophy**: Full-featured, robust implementation.

---

## 2. High-Level Architecture

The system follows a modular pipeline architecture. The **MCP Server** acts as the gateway. The **Indexing Engine** manages the state of the codebase using Merkle Trees to minimize redundant work. The **Vector Store** persists semantic data.

```mermaid
graph TD
    Client[MCP Client (Claude/IDE)] <-->|MCP Protocol| MCPServer[MCP Server]

    subgraph "Core Application"
        MCPServer -->|Search Query| SearchEngine
        MCPServer -->|Status/Control| Orchestrator

        Orchestrator --> Indexer

        Indexer -->|File Events| FileWatcher
        Indexer -->|Parse| ChunkingEngine[Syntactic Chunking (Tree-sitter)]
        Indexer -->|Diff| MerkleTree[Merkle Tree State]

        ChunkingEngine -->|Text Chunks| EmbeddingService

        subgraph "Pluggable Embeddings"
            EmbeddingService -->|Default| LocalModel[Local: sentence-transformers]
            EmbeddingService -->|Config| CloudModel[Cloud: OpenAI/Cohere]
        end

        EmbeddingService -->|Vectors| VectorStore[ChromaDB]
        SearchEngine -->|Query| VectorStore
    end

    subgraph "Storage"
        FileSystem[Local Filesystem]
        VectorStore <-->|Persist| DiskDB[(ChromaDB Files)]
        MerkleTree <-->|Persist| StateCache[(State JSON/Pickle)]
    end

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
*   **Merkle Tree Strategy**:
    *   Constructs a tree where leaves are files and nodes are directories.
    *   **Node Hash**: `hash(file_content)` for files; `hash(concat(child_hashes))` for directories.
    *   **Process**:
        1.  Scan target directory.
        2.  Compute current Merkle Tree.
        3.  Compare with `last_saved_merkle_tree`.
        4.  Identify `added`, `modified`, and `deleted` paths.
        5.  Only process changed files (Diff Sync).

### 3.3. Syntactic Chunking Engine
*   **Library**: `tree-sitter` (via Python bindings).
*   **Strategy**:
    *   Avoids naive splitting (e.g., fixed character count) which breaks code context.
    *   **Language Agnostic Parser**: Detects file extension $\to$ loads appropriate grammar.
    *   **Traversal**: Walks the AST to extract meaningful blocks (Functions, Classes, Structs).
    *   **Fallback**: Uses overlap-window text splitting for unsupported languages.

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
    1.  **`LocalHuggingFaceProvider`** (Default): Uses `sentence-transformers/all-MiniLM-L6-v2`. fast, offline, privacy-preserving.
    2.  **`OpenAIProvider`** (Optional): Uses `text-embedding-3-small`. Requires API key.
*   **Configuration**: Selected via environment variable or config file (e.g., `EMBEDDING_PROVIDER=local`).

### 3.5. Vector Storage
*   **Library**: `chromadb`.
*   **Schema**:
    *   **Collection**: `codebase_v1`
    *   **Metadata**:
        *   `filepath`: str
        *   `start_line`: int
        *   `end_line`: int
        *   `language`: str
        *   `hash`: str (Content hash for deduplication)
        *   `workspace_id`: str
*   **Optimization**:
    *   Use `get(where={"hash": current_hash})` to check if a chunk already exists before re-embedding (Deduplication).

---

## 4. Data Flow & Pipelines

### 4.1. Indexing Pipeline (Incremental)
1.  **Trigger**: File save event or Startup scan.
2.  **Diff**: Merkle Tree detects `src/main.py` changed.
3.  **Read**: System reads `src/main.py`.
4.  **Parse**: Tree-sitter splits file into 5 chunks (imports, class A, func B, etc.).
5.  **Hash**: Compute SHA256 for each chunk text.
6.  **Dedupe**: Check Vector Store for existing hashes.
    *   *Match Found*: Link new file path to existing vector ID (or skip if 1:1 match).
    *   *No Match*: Send text to **Embedding Service**.
7.  **Write**: Store new vectors + metadata in ChromaDB.
8.  **Cleanup**: Remove vectors associated with the *old* version of the file (using previous Merkle state).

### 4.2. Search Pipeline
1.  **Receive**: User queries "How does the authentication middleware work?".
2.  **Embed**: **Embedding Service** converts query to vector.
3.  **Search**: Query ChromaDB for `n_results=10`.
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
        ├── config.py           # Pydantic settings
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
        │   ├── base.py         # Abstract Base Class
        │   ├── local.py        # SentenceTransformers implementation
        │   └── remote.py       # OpenAI/Generic implementation
        └── storage/
            └── vector_db.py    # ChromaDB wrapper
```

---

## 6. Requirements Compliance Matrix

| Requirement | Implementation Strategy |
| :--- | :--- |
| **REQ-INDEX-001** (Merkle Tree) | Implemented in `src/indexer/merkle.py` using SHA-256. |
| **REQ-INDEX-002** (Syntactic Chunks) | `tree-sitter` in `src/processing/chunker.py`. |
| **REQ-UPDATE-002** (Incremental Sync) | Merkle diffing logic + ChromaDB ID management. |
| **REQ-SEC-002** (Local First) | Defaulting to `sentence-transformers` + Local ChromaDB. |
| **REQ-PERF-001** (<525ms Query) | Local ChromaDB + Cached Embeddings eliminates network latency. |
| **REQ-MCP-002** (MCP Tool) | Exposed via `mcp` SDK in `src/server/tools.py`. |
| **User Pref 1** (Pluggable) | Strategy Pattern in `src/embeddings/`. |
