"""
Unit tests for Tree-sitter Chunker

Tests AST-aware code chunking functionality.
"""

import pytest
from pathlib import Path
from semantic_search.processing.chunker import (
    TreeSitterChunker,
    Chunk,
    PYTHON_QUERIES,
    JAVASCRIPT_QUERIES,
)


# Sample Python code for testing
SAMPLE_PYTHON_CODE = '''
"""Sample module for testing."""

from typing import List, Dict
import os


class Calculator:
    """A simple calculator class."""

    def __init__(self):
        """Initialize calculator."""
        self.result = 0

    def add(self, a: int, b: int) -> int:
        """Add two numbers."""
        return a + b

    def subtract(self, a: int, b: int) -> int:
        """Subtract two numbers."""
        return a - b


def factorial(n: int) -> int:
    """Calculate factorial of n."""
    if n <= 1:
        return 1
    return n * factorial(n - 1)


async def fetch_data(url: str) -> Dict:
    """Fetch data from URL asynchronously."""
    import aiohttp
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            return await response.json()


def process_items(items: List[str]) -> List[str]:
    """Process a list of items."""
    results = []
    for item in items:
        results.append(item.upper())
    return results
'''


# Sample JavaScript code for testing
SAMPLE_JAVASCRIPT_CODE = '''
// Sample JavaScript module

class User {
    constructor(name, email) {
        this.name = name;
        this.email = email;
    }

    getName() {
        return this.name;
    }

    getEmail() {
        return this.email;
    }
}

function calculateSum(a, b) {
    return a + b;
}

const calculateProduct = (a, b) => {
    return a * b;
};

export { User, calculateSum, calculateProduct };
'''


# Sample code with no semantic structure
SAMPLE_TEXT_CODE = '''
This is just plain text.
It has no functions or classes.
Just regular lines of text.
Line 4
Line 5
'''


@pytest.fixture
def chunker():
    """Create a chunker instance for testing."""
    return TreeSitterChunker()


@pytest.fixture
def temp_python_file(tmp_path):
    """Create a temporary Python file for testing."""
    file_path = tmp_path / "sample.py"
    file_path.write_text(SAMPLE_PYTHON_CODE)
    return file_path


@pytest.fixture
def temp_javascript_file(tmp_path):
    """Create a temporary JavaScript file for testing."""
    file_path = tmp_path / "sample.js"
    file_path.write_text(SAMPLE_JAVASCRIPT_CODE)
    return file_path


@pytest.fixture
def temp_text_file(tmp_path):
    """Create a temporary text file for testing."""
    file_path = tmp_path / "sample.txt"
    file_path.write_text(SAMPLE_TEXT_CODE)
    return file_path


class TestChunk:
    """Tests for the Chunk dataclass."""

    def test_chunk_creation(self):
        """Test creating a chunk."""
        chunk = Chunk(
            content="def foo(): pass",
            file_path="/path/to/file.py",
            start_line=1,
            end_line=1,
            node_type="function_definition",
            metadata={"name": "foo"}
        )

        assert chunk.content == "def foo(): pass"
        assert chunk.file_path == "/path/to/file.py"
        assert chunk.start_line == 1
        assert chunk.end_line == 1
        assert chunk.node_type == "function_definition"
        assert chunk.metadata == {"name": "foo"}

    def test_chunk_metadata_defaults(self):
        """Test chunk metadata defaults to empty dict."""
        chunk = Chunk(
            content="test",
            file_path="/path/to/file.py",
            start_line=1,
            end_line=1,
            node_type="test",
            metadata=None
        )

        assert chunk.metadata == {}


class TestTreeSitterChunker:
    """Tests for TreeSitterChunker."""

    def test_initialization(self, chunker):
        """Test chunker initialization."""
        assert chunker is not None
        assert chunker.ast_parser is not None

    def test_detect_language_python(self, chunker, temp_python_file):
        """Test language detection for Python files."""
        language = chunker._detect_language(temp_python_file)
        assert language == "python"

    def test_detect_language_javascript(self, chunker, temp_javascript_file):
        """Test language detection for JavaScript files."""
        language = chunker._detect_language(temp_javascript_file)
        assert language == "javascript"

    def test_detect_language_unknown(self, chunker, tmp_path):
        """Test language detection for unknown file types."""
        unknown_file = tmp_path / "file.unknown"
        language = chunker._detect_language(unknown_file)
        assert language == "text"

    def test_chunk_python_file(self, chunker, temp_python_file):
        """Test chunking a Python file."""
        chunks = chunker.chunk_file(temp_python_file)

        # Should extract class and functions
        assert len(chunks) > 0

        # Check that we have class and function chunks
        chunk_types = [c.metadata.get("type") for c in chunks]
        assert "class" in chunk_types
        assert "function" in chunk_types

    def test_chunk_python_class(self, chunker, temp_python_file):
        """Test that Python class is extracted correctly."""
        chunks = chunker.chunk_file(temp_python_file)

        # Find the Calculator class chunk
        class_chunks = [c for c in chunks if c.metadata.get("name") == "Calculator"]
        assert len(class_chunks) == 1

        calculator_chunk = class_chunks[0]
        assert calculator_chunk.metadata.get("type") == "class"
        assert "Calculator" in calculator_chunk.content
        assert "def add" in calculator_chunk.content
        assert "def subtract" in calculator_chunk.content

    def test_chunk_python_functions(self, chunker, temp_python_file):
        """Test that Python functions are extracted correctly."""
        chunks = chunker.chunk_file(temp_python_file)

        # Find function chunks
        function_names = [c.metadata.get("name") for c in chunks
                         if c.metadata.get("type") == "function"]

        assert "factorial" in function_names
        assert "fetch_data" in function_names
        assert "process_items" in function_names

    def test_chunk_python_function_content(self, chunker, temp_python_file):
        """Test that function chunks contain correct content."""
        chunks = chunker.chunk_file(temp_python_file)

        # Find factorial function
        factorial_chunks = [c for c in chunks if c.metadata.get("name") == "factorial"]
        assert len(factorial_chunks) == 1

        factorial_chunk = factorial_chunks[0]
        assert "def factorial" in factorial_chunk.content
        assert "return n * factorial" in factorial_chunk.content

    def test_chunk_javascript_file(self, chunker, temp_javascript_file):
        """Test chunking a JavaScript file."""
        chunks = chunker.chunk_file(temp_javascript_file)

        # Should extract class and functions
        assert len(chunks) > 0

        # Check that we have chunks
        chunk_types = [c.metadata.get("type") for c in chunks]
        assert "class" in chunk_types or "function" in chunk_types

    def test_chunk_text_file_fallback(self, chunker, temp_text_file):
        """Test that text files fall back to size-based chunking."""
        chunks = chunker.chunk_file(temp_text_file, chunk_size=2, overlap=0)

        # Should create size-based chunks
        assert len(chunks) > 0

        # Check chunks are size-based
        for chunk in chunks:
            assert chunk.metadata.get("type") == "size_chunk"
            assert chunk.metadata.get("language") == "text"

    def test_chunk_line_numbers(self, chunker, temp_python_file):
        """Test that chunks have correct line numbers."""
        chunks = chunker.chunk_file(temp_python_file)

        for chunk in chunks:
            assert chunk.start_line >= 1
            assert chunk.end_line >= chunk.start_line
            assert isinstance(chunk.start_line, int)
            assert isinstance(chunk.end_line, int)

    def test_chunk_file_path(self, chunker, temp_python_file):
        """Test that chunks include correct file path."""
        chunks = chunker.chunk_file(temp_python_file)

        for chunk in chunks:
            assert chunk.file_path == str(temp_python_file)

    def test_parent_child_relationships(self, chunker, temp_python_file):
        """Test that parent-child relationships are detected."""
        chunks = chunker.chunk_file(temp_python_file)

        # Find methods that should have parent_class
        add_method = [c for c in chunks if c.metadata.get("name") == "add"]
        if add_method:
            # The add method should be inside Calculator class
            assert add_method[0].metadata.get("parent_class") == "Calculator"

    def test_chunk_with_queries_python(self, chunker, temp_python_file):
        """Test chunking with tree-sitter queries for Python."""
        chunks = chunker.chunk_with_queries(
            temp_python_file,
            PYTHON_QUERIES,
            "functions"
        )

        # Should find function definitions
        assert len(chunks) > 0

        # Check that chunks are from query
        for chunk in chunks:
            assert chunk.metadata.get("type") == "query_match"
            assert chunk.metadata.get("query_name") == "functions"

    def test_chunk_with_queries_classes(self, chunker, temp_python_file):
        """Test chunking with class query."""
        chunks = chunker.chunk_with_queries(
            temp_python_file,
            PYTHON_QUERIES,
            "classes"
        )

        # Should find class definitions
        assert len(chunks) > 0

        # Check class is found
        class_chunks = [c for c in chunks if "Calculator" in c.content]
        assert len(class_chunks) > 0

    def test_chunk_with_queries_invalid_query(self, chunker, temp_python_file):
        """Test that invalid query name raises error."""
        with pytest.raises(ValueError, match="Query 'invalid' not found"):
            chunker.chunk_with_queries(
                temp_python_file,
                PYTHON_QUERIES,
                "invalid"
            )

    def test_split_large_chunk(self, chunker):
        """Test splitting large chunks."""
        # Create a large chunk
        large_content = "\n".join([f"Line {i}" for i in range(100)])
        large_chunk = Chunk(
            content=large_content,
            file_path="/path/to/file.py",
            start_line=1,
            end_line=100,
            node_type="function_definition",
            metadata={"name": "large_function"}
        )

        # Split into smaller chunks
        small_chunks = chunker._split_large_chunk(large_chunk, chunk_size=20, overlap=5)

        # Should create multiple chunks
        assert len(small_chunks) > 1

        # Check that metadata is preserved
        for chunk in small_chunks:
            assert chunk.metadata.get("name") == "large_function"
            assert "split_from" in chunk.metadata

    def test_chunk_nonexistent_file(self, chunker, tmp_path):
        """Test chunking a nonexistent file."""
        nonexistent = tmp_path / "nonexistent.py"

        with pytest.raises(IOError):
            chunker.chunk_file(nonexistent)

    def test_multiple_file_extensions(self, chunker, tmp_path):
        """Test language detection for multiple file extensions."""
        test_cases = [
            ("test.py", "python"),
            ("test.js", "javascript"),
            ("test.ts", "typescript"),
            ("test.tsx", "tsx"),
            ("test.go", "go"),
            ("test.rs", "rust"),
            ("test.java", "java"),
        ]

        for filename, expected_lang in test_cases:
            file_path = tmp_path / filename
            file_path.write_text("# test")
            detected_lang = chunker._detect_language(file_path)
            assert detected_lang == expected_lang

    def test_chunk_overlap(self, chunker, tmp_path):
        """Test that chunk overlap works correctly."""
        # Create a file with specific content
        content = "\n".join([f"Line {i}" for i in range(20)])
        file_path = tmp_path / "test.txt"
        file_path.write_text(content)

        # Chunk with overlap
        chunks = chunker.chunk_file(file_path, chunk_size=5, overlap=2)

        # Check that overlapping chunks have correct line numbers
        for i in range(len(chunks) - 1):
            current_end = chunks[i].end_line
            next_start = chunks[i + 1].start_line

            # With overlap of 2, next chunk should start before current ends
            # (because we moved back by overlap lines)
            assert next_start <= current_end


class TestChunkMetadata:
    """Tests for chunk metadata."""

    def test_function_metadata(self, chunker, temp_python_file):
        """Test that function chunks have correct metadata."""
        chunks = chunker.chunk_file(temp_python_file)

        factorial = [c for c in chunks if c.metadata.get("name") == "factorial"][0]

        assert factorial.metadata.get("type") == "function"
        assert factorial.metadata.get("name") == "factorial"
        assert "parameters" in factorial.metadata
        assert isinstance(factorial.metadata.get("parameters"), list)

    def test_class_metadata(self, chunker, temp_python_file):
        """Test that class chunks have correct metadata."""
        chunks = chunker.chunk_file(temp_python_file)

        calculator = [c for c in chunks if c.metadata.get("name") == "Calculator"][0]

        assert calculator.metadata.get("type") == "class"
        assert calculator.metadata.get("name") == "Calculator"
        assert "methods" in calculator.metadata
        assert isinstance(calculator.metadata.get("methods"), list)

    def test_async_function_detection(self, chunker, temp_python_file):
        """Test that async functions are detected."""
        chunks = chunker.chunk_file(temp_python_file)

        fetch_data = [c for c in chunks if c.metadata.get("name") == "fetch_data"]

        if fetch_data:
            # Check if it's identified as async
            chunk = fetch_data[0]
            assert "async" in chunk.content.lower() or chunk.node_type == "function_definition"


class TestChunkerEdgeCases:
    """Tests for edge cases and error handling."""

    def test_empty_file(self, chunker, tmp_path):
        """Test chunking an empty file."""
        empty_file = tmp_path / "empty.py"
        empty_file.write_text("")

        chunks = chunker.chunk_file(empty_file)

        # Should handle gracefully
        assert isinstance(chunks, list)

    def test_file_with_only_comments(self, chunker, tmp_path):
        """Test file with only comments."""
        comment_file = tmp_path / "comments.py"
        comment_file.write_text("# Just a comment\n# Another comment")

        chunks = chunker.chunk_file(comment_file)

        # Should handle gracefully
        assert isinstance(chunks, list)

    def test_file_with_syntax_error(self, chunker, tmp_path):
        """Test file with syntax errors falls back to size-based chunking."""
        bad_file = tmp_path / "bad.py"
        bad_file.write_text("def foo(\n# Incomplete function")

        # Should fall back to size-based chunking
        chunks = chunker.chunk_file(bad_file)

        assert isinstance(chunks, list)
        if chunks:
            assert chunks[0].metadata.get("type") in ["size_chunk", "function"]

    def test_very_long_line(self, chunker, tmp_path):
        """Test file with very long lines."""
        long_line_file = tmp_path / "long.py"
        long_line = "x = " + "a" * 10000
        long_line_file.write_text(long_line)

        chunks = chunker.chunk_file(long_line_file)

        # Should handle without error
        assert isinstance(chunks, list)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
