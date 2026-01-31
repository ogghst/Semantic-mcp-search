"""
Tree-Sitter Chunker

Intelligent code chunking using Tree-sitter AST parsing.
Breaks down source files into semantic units (functions, classes, etc.).
"""

from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field

try:
    import tree_sitter
    from tree_sitter import Language, Parser, Node
except ImportError:
    raise ImportError(
        "tree-sitter is required. Install with: pip install tree-sitter tree-sitter-languages"
    )

from .ast_parser import ASTParser


@dataclass
class Chunk:
    """A chunk of code with metadata."""
    content: str
    file_path: str
    start_line: int
    end_line: int
    node_type: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """Initialize metadata dict if None."""
        if self.metadata is None:
            self.metadata = {}


class TreeSitterChunker:
    """
    Code chunker using Tree-sitter for semantic parsing.

    Breaks source files into chunks based on AST structure,
    respecting function/class boundaries and maintaining context.
    """

    # Language mappings for tree-sitter
    LANGUAGE_MAP = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".tsx": "tsx",
        ".jsx": "jsx",
        ".go": "go",
        ".rs": "rust",
        ".java": "java",
        ".c": "c",
        ".cpp": "cpp",
        ".h": "c",
        ".hpp": "cpp",
        ".cs": "c_sharp",
        ".php": "php",
        ".rb": "ruby",
        ".swift": "swift",
        ".kt": "kotlin",
        ".scala": "scala",
    }

    def __init__(self, language_dir: Optional[Path] = None):
        """
        Initialize the chunker.

        Args:
            language_dir: Directory containing tree-sitter language libraries
        """
        self.language_dir = language_dir
        self.ast_parser = ASTParser(language_dir=language_dir)

    def chunk_file(
        self,
        file_path: Path,
        chunk_size: int = 500,
        overlap: int = 50
    ) -> List[Chunk]:
        """
        Chunk a source file into semantic units.

        Args:
            file_path: Path to the source file
            chunk_size: Target chunk size in tokens (for fallback chunking)
            overlap: Token overlap between chunks

        Returns:
            List of Chunk objects with metadata
        """
        # Read file content
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception as e:
            raise IOError(f"Failed to read file {file_path}: {e}")

        # Detect language
        language = self._detect_language(file_path)

        # Parse AST
        try:
            source_bytes = bytes(content, "utf8")
            root_node = self.ast_parser.parse(content, language)
        except Exception as e:
            # Fallback to simple chunking if parsing fails
            return self._chunk_by_size(
                content,
                file_path,
                language,
                chunk_size,
                overlap
            )

        # Extract semantic chunks
        chunks = self._extract_chunks(
            root_node,
            source_bytes,
            str(file_path),
            language,
            chunk_size,
            overlap
        )

        # If no semantic chunks found, use size-based chunking
        if not chunks:
            chunks = self._chunk_by_size(
                content,
                file_path,
                language,
                chunk_size,
                overlap
            )

        return chunks

    def _detect_language(self, file_path: Path) -> str:
        """
        Detect programming language from file extension.

        Args:
            file_path: Path to the file

        Returns:
            Language name
        """
        suffix = file_path.suffix.lower()
        return self.LANGUAGE_MAP.get(suffix, "text")

    def _extract_chunks(
        self,
        root_node: Node,
        source_bytes: bytes,
        file_path: str,
        language: str,
        chunk_size: int,
        overlap: int
    ) -> List[Chunk]:
        """
        Extract semantic chunks from AST.

        Args:
            root_node: tree-sitter root Node
            source_bytes: Source code as bytes
            file_path: Path to source file
            language: Programming language
            chunk_size: Target chunk size
            overlap: Token overlap

        Returns:
            List of Chunk objects
        """
        chunks = []

        # Extract function definitions
        functions = self.ast_parser.extract_functions(
            root_node,
            source_bytes
        )

        # Extract class definitions
        classes = self.ast_parser.extract_classes(
            root_node,
            source_bytes
        )

        # Convert functions to chunks
        for func in functions:
            content = source_bytes[func["start_byte"]:func["end_byte"]].decode("utf8")
            chunks.append(Chunk(
                content=content,
                file_path=file_path,
                start_line=func["start_line"],
                end_line=func["end_line"],
                node_type=func["node_type"],
                metadata={
                    "type": "function",
                    "name": func["name"],
                    "parameters": func.get("parameters", []),
                }
            ))

        # Convert classes to chunks
        for cls in classes:
            content = source_bytes[cls["start_byte"]:cls["end_byte"]].decode("utf8")
            chunks.append(Chunk(
                content=content,
                file_path=file_path,
                start_line=cls["start_line"],
                end_line=cls["end_line"],
                node_type=cls["node_type"],
                metadata={
                    "type": "class",
                    "name": cls["name"],
                    "bases": cls.get("bases", []),
                    "methods": cls.get("methods", []),
                }
            ))

        # Handle parent-child relationships for context
        chunks = self._add_parent_context(chunks, root_node, source_bytes)

        return chunks

    def _add_parent_context(
        self,
        chunks: List[Chunk],
        root_node: Node,
        source_bytes: bytes
    ) -> List[Chunk]:
        """
        Add parent context to chunks for better understanding.

        For methods, adds class context.
        For nested functions, adds parent function context.

        Args:
            chunks: List of chunks
            root_node: Root AST node
            source_bytes: Source code as bytes

        Returns:
            Updated chunks with parent context
        """
        # Sort chunks by start line
        chunks.sort(key=lambda c: c.start_line)

        # Find parent-child relationships
        for i, chunk in enumerate(chunks):
            # For each chunk, find if it's nested inside another
            for other in chunks:
                if chunk == other:
                    continue

                # Check if chunk is nested inside other
                if (other.start_line < chunk.start_line and
                    other.end_line > chunk.end_line):
                    # Chunk is nested inside other
                    if chunk.metadata.get("type") == "function" and other.metadata.get("type") == "class":
                        chunk.metadata["parent_class"] = other.metadata["name"]
                    elif chunk.metadata.get("type") == "function" and other.metadata.get("type") == "function":
                        chunk.metadata["parent_function"] = other.metadata["name"]

        return chunks

    def _chunk_by_size(
        self,
        content: str,
        file_path: str,
        language: str,
        chunk_size: int,
        overlap: int
    ) -> List[Chunk]:
        """
        Chunk by size when no semantic boundaries found.

        Args:
            content: File content
            file_path: Path to source file
            language: Programming language
            chunk_size: Target lines per chunk
            overlap: Line overlap

        Returns:
            List of Chunk objects
        """
        lines = content.split("\n")
        chunks = []
        current_line = 0

        while current_line < len(lines):
            end = min(current_line + chunk_size, len(lines))
            chunk_lines = lines[current_line:end]
            chunk_content = "\n".join(chunk_lines)

            chunks.append(Chunk(
                content=chunk_content,
                file_path=file_path,
                start_line=current_line + 1,
                end_line=end,
                node_type="chunk",
                metadata={
                    "type": "size_chunk",
                    "language": language,
                }
            ))

            # Move forward with overlap
            current_line = end - overlap

        return chunks

    def _split_large_chunk(
        self,
        chunk: Chunk,
        chunk_size: int,
        overlap: int
    ) -> List[Chunk]:
        """
        Split a large chunk into smaller pieces while preserving context.

        Args:
            chunk: Large chunk to split
            chunk_size: Target chunk size
            overlap: Token overlap

        Returns:
            List of smaller chunks
        """
        lines = chunk.content.split("\n")
        chunks = []
        current_line = 0

        while current_line < len(lines):
            end = min(current_line + chunk_size, len(lines))
            chunk_content = "\n".join(lines[current_line:end])

            # Preserve metadata from parent chunk
            metadata = chunk.metadata.copy()
            metadata["split_from"] = {
                "original_start": chunk.start_line,
                "original_end": chunk.end_line,
            }

            chunks.append(Chunk(
                content=chunk_content,
                file_path=chunk.file_path,
                start_line=chunk.start_line + current_line,
                end_line=chunk.start_line + end,
                node_type=f"{chunk.node_type}_split",
                metadata=metadata
            ))

            # Move forward with overlap
            current_line = end - overlap

        return chunks

    def chunk_with_queries(
        self,
        file_path: Path,
        queries: Dict[str, str],
        query_name: str
    ) -> List[Chunk]:
        """
        Chunk code using tree-sitter queries for precise pattern matching.

        Args:
            file_path: Path to source file
            queries: Dictionary of query patterns
            query_name: Name of query to use

        Returns:
            List of Chunk objects matching the query
        """
        # Read file content
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception as e:
            raise IOError(f"Failed to read file {file_path}: {e}")

        # Detect language
        language = self._detect_language(file_path)

        # Parse AST
        try:
            source_bytes = bytes(content, "utf8")
            root_node = self.ast_parser.parse(content, language)
            parser = self.ast_parser._get_parser(language)
            ts_language = parser.language
        except Exception as e:
            raise ValueError(f"Failed to parse file: {e}")

        # Get query pattern
        if query_name not in queries:
            raise ValueError(f"Query '{query_name}' not found in queries")

        query_pattern = queries[query_name]

        # Create query
        try:
            query = ts_language.query(query_pattern)
        except Exception as e:
            raise ValueError(f"Invalid query pattern: {e}")

        # Execute query
        captures = query.captures(root_node, source_bytes)

        # Convert captures to chunks
        chunks = []
        for node, tag in captures:
            chunk_content = source_bytes[node.start_byte:node.end_byte].decode("utf8")
            chunks.append(Chunk(
                content=chunk_content,
                file_path=str(file_path),
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                node_type=tag,
                metadata={
                    "type": "query_match",
                    "query_name": query_name,
                }
            ))

        return chunks


# Predefined queries for common patterns
PYTHON_QUERIES = {
    "classes": """
        (class_definition
            name: (identifier) @class_name
            body: (block) @class_body) @class_def
    """,
    "functions": """
        (function_definition
            name: (identifier) @func_name
            parameters: (parameters) @params
            body: (block) @func_body) @func_def
    """,
    "async_functions": """
        (async_function_definition
            name: (identifier) @func_name
            parameters: (parameters) @params
            body: (block) @func_body) @async_func_def
    """,
    "decorators": """
        (decorated_definition
            (decorator) @decorator) @decorated_def
    """,
    "imports": """
        (import_statement) @import
        (import_from_statement) @import_from
        (future_import_statement) @future_import
    """,
}

JAVASCRIPT_QUERIES = {
    "functions": """
        (function_declaration
            name: (identifier) @func_name
            body: (statement_block) @func_body) @func_def
    """,
    "arrow_functions": """
        (arrow_function
            body: (statement_block) @arrow_body) @arrow_func
    """,
    "classes": """
        (class_declaration
            name: (identifier) @class_name
            body: (class_body) @class_body) @class_def
    """,
    "imports": """
        (import_statement) @import
        (require) @require
    """,
}
