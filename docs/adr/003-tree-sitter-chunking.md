# ADR-003: Tree-sitter AST-Aware Chunking

## Status
Accepted

## Context
The semantic search system needs to split code files into meaningful chunks for embedding and retrieval. The quality of chunking directly impacts search relevance.

### Chunking Approaches

**Naive Approaches:**
1. **Fixed-size character splitting**: Split every N characters with overlap
   - *Problem*: Breaks functions, classes, and statements mid-syntax
   - *Example*: Splits `def my_func(` from `ion_name(params):`

2. **Line-based splitting**: Split every N lines
   - *Problem*: Breaks logical blocks arbitrarily
   - *Example*: Separates function signature from body

3. **Regex-based splitting**: Split on patterns like `\n\n+`
   - *Problem*: Language-specific, fragile, misses context

### Requirements
1. **Syntactic awareness**: Respect code structure (functions, classes, blocks)
2. **Language agnostic**: Work across Python, JS, TypeScript, Go, Rust, etc.
3. **Context preservation**: Include parent context (class name, imports)
4. **Granularity**: Appropriate chunk size (not too small/large)
5. **Performance**: Fast enough for incremental indexing
6. **Maintainability**: Easy to add new language support

## Decision
Use **Tree-sitter** for **AST-aware syntactic chunking** with **language-specific query patterns**.

### Architecture

```python
import tree_sitter_languages as tsl

class ASTChunker:
    """AST-aware code chunker using Tree-sitter."""

    def __init__(self, language: str):
        self.language = self._get_language(language)
        self.parser = Parser(self.language)

    def chunk(self, code: str, filepath: str) -> List[CodeChunk]:
        """Split code into syntactic chunks."""
        tree = self.parser.parse(code.encode())

        # Use language-specific queries
        queries = self._get_queries(self.language)
        captures = queries.captures(tree.root_node)

        # Extract chunks with context
        chunks = []
        for node_id, node in captures:
            chunk = CodeChunk(
                text=node.text.decode(),
                start_line=node.start_point[0],
                end_line=node.end_point[0],
                context=self._get_context(node, tree),
                type=node.type
            )
            chunks.append(chunk)

        return chunks
```

### Language-Specific Queries

```python
# Python: Extract functions, classes, methods
QUERIES = {
    "python": """
        (function_definition
            name: (identifier) @func_name
            body: (block) @func_body) @function

        (class_definition
            name: (identifier) @class_name
            body: (block) @class_body) @class
    """,

    "javascript": """
        (function_declaration
            name: (identifier) @func_name
            body: (statement_block) @func_body) @function

        (class_declaration
            name: (identifier) @class_name
            body: (class_body) @class_body) @class
    """
}
```

### Chunk Enrichment

Each chunk includes:
```python
@dataclass
class CodeChunk:
    text: str                    # The code snippet
    start_line: int              # Start line number
    end_line: int                # End line number
    language: str                # Programming language
    node_type: str               # AST node type (function, class, etc.)
    parents: List[str]           # Parent context (class name, namespace)
    imports: List[str]           # Relevant imports
    filepath: str                # Source file path
    hash: str                    # Content hash for deduplication
```

## Alternatives Considered

### Alternative 1: Fixed-Size Character Splitting
**Pros:**
- Simple implementation
- Language-agnostic
- Fast

**Cons:**
- **Breaks syntax** (critical failure)
- Poor search relevance
- Loses semantic context
- Requires large overlap to compensate

**Rejected:** Unacceptable quality degradation for code search use case.

### Alternative 2: Line-Based Splitting with Heuristics
**Pros:**
- Simpler than AST parsing
- Faster than Tree-sitter

**Cons:**
- Still breaks logical blocks
- Language-specific heuristics fragile
- Misses nested structures
- Hard to maintain across languages

**Rejected:** Too error-prone. AST parsing is more reliable.

### Alternative 3: LLM-Based Chunking
**Pros:**
- Can understand semantic boundaries
- Handles edge cases well

**Cons:**
- **Very slow** (unsuitable for incremental indexing)
- Expensive (API costs)
- Overkill for syntactic task
- Network dependency
- Non-deterministic

**Rejected:** Performance prohibitive for real-time indexing.

### Alternative 4: Regex/Astroid (Python-Only)
**Pros:**
- Python-specific optimizations

**Cons:**
- Not language-agnostic
- Requires different parser per language
- Maintenance burden (N languages × N parsers)

**Rejected:** Tree-sitter provides uniform interface for 40+ languages.

## Consequences

### Positive
- **Syntactic accuracy**: Chunks respect code structure
- **Context preservation**: Includes parent class, imports, decorators
- **Language agnostic**: Works for 40+ languages out of the box
- **Performance**: Fast incremental parsing (changes only)
- **Maintainability**: Add languages by adding query files
- **Search relevance**: High-quality chunks improve semantic search
- **Incremental friendly**: Can parse individual functions/blocks

### Negative
- **Tree-sitter dependency**: Additional library requirement
- **Query maintenance**: Need to maintain queries for each language
- **Edge cases**: Some languages have complex syntax (e.g., Rust macros)
- **Learning curve**: Team needs to understand Tree-sitter queries
- **Binary size**: Language grammars add to distribution size

### Mitigations
- Provide fallback to naive chunking for unsupported languages
- Contribute language queries to Tree-sitter community
- Bundle common languages (Python, JS, TS, Go, Rust)
- Make languages optional dependencies
- Comprehensive testing across languages
- Clear documentation for adding new languages

## Implementation Details

### Supported Languages (Priority Order)
1. **Python** (Primary)
2. **JavaScript / TypeScript** (Web)
3. **Go** (Backend)
4. **Rust** (Systems)
5. **Java** (Enterprise)
6. **C#** (Microsoft)
7. **C/C++** (Legacy)

### Chunk Size Strategy
- **Whole functions**: Include entire function definition + body
- **Whole classes**: Include class definition + methods
- **Top-level code**: Split into logical blocks (imports, constants, main)
- **Max size**: 2000 tokens (enforced via sub-chunking for large blocks)

### Context Inclusion
For each chunk, include:
```python
# Example: method chunk in class
def my_method(self, param):
    """Method docstring"""
    return param * 2

# Enriched with context:
"""
# Imports
from typing import List

# Class: MyClass
class MyClass:
    '''Base class'''
    def my_method(self, param):
        '''Method docstring'''
        return param * 2
"""
```

### Language Detection
```python
def detect_language(filepath: str) -> str:
    """Detect language from file extension."""
    ext_to_lang = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".go": "go",
        ".rs": "rust",
        ".java": "java",
        # ...
    }
    ext = Path(filepath).suffix.lower()
    return ext_to_lang.get(ext, "unknown")
```

### Fallback Strategy
If Tree-sitter language not available:
```python
def chunk_fallback(code: str, filepath: str) -> List[CodeChunk]:
    """Fallback to line-based chunking with overlap."""
    # Split on blank lines (logical blocks)
    # Add 20% overlap
    # Include line numbers
    # Warn user about quality degradation
```

## Performance Considerations

### Parsing Speed
- Tree-sitter: ~10-50ms per file (depends on size)
- Incremental parsing: Only re-parse changed files
- Caching: Parse trees cached in memory

### Memory Usage
- Parse trees: ~2-5x file size in memory
- Large files: Stream processing if >1MB
- GC: Trees released after chunking

## References
- [ARCHITECTURE.md](/home/nicola/dev/Semantic-mcp-search/ARCHITECTURE.md) - Section 3.3: Syntactic Chunking Engine
- [Tree-sitter Documentation](https://tree-sitter.github.io/tree-sitter/)
- [Tree-sitter Languages](https://github.com/tree-sitter/tree-sitter/blob/master/lib/binding_web/tree-sitter-web.d.ts)
- [Implementation](/home/nicola/dev/Semantic-mcp-search/src/semantic_search/processing/chunker.py)
