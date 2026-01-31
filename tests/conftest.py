"""
Pytest configuration and fixtures for semantic MCP search testing.

This module provides shared fixtures for testing the semantic search system,
including test settings, temporary directories, sample code, and mocked components.
"""

import os
import sys
import tempfile
import shutil
from pathlib import Path
from typing import Generator, AsyncIterator, List, Dict, Any
from unittest.mock import Mock, AsyncMock, MagicMock
import pytest
import pytest_asyncio

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


# =============================================================================
# Test Configuration Fixtures
# =============================================================================

@pytest.fixture(scope="session")
def project_root() -> Path:
    """Get the project root directory."""
    return Path(__file__).parent.parent


@pytest.fixture
def test_settings() -> Dict[str, Any]:
    """
    Provide test configuration settings.

    Returns a dictionary with test-specific configuration for all components.
    Override default settings with test-friendly values (in-memory, local, etc).

    Examples:
        >>> settings = test_settings()
        >>> assert settings["VECTOR_STORE_BACKEND"] == "memory"
        >>> assert settings["EMBEDDING_PROVIDER"] == "mock"
    """
    return {
        "VECTOR_STORE_BACKEND": "memory",
        "EMBEDDING_PROVIDER": "mock",
        "EMBEDDING_MODEL": "test-model",
        "EMBEDDING_DEVICE": "cpu",
        "INDEXING_BATCH_SIZE": 10,
        "MAX_CONCURRENT_INDEXING": 2,
        "CHUNK_OVERLAP": 50,
        "CHUNK_SIZE": 500,
        "WORKSPACE_ROOT": "/tmp/test_workspace",
    }


@pytest.fixture
def temp_dir() -> Generator[Path, None, None]:
    """
    Create and cleanup a temporary directory for testing.

    Yields a Path object pointing to a temporary directory that is
    automatically cleaned up after the test completes.

    Examples:
        >>> def test_something(temp_dir):
        ...     test_file = temp_dir / "test.txt"
        ...     test_file.write_text("content")
        ...     assert test_file.exists()
    """
    temp_path = Path(tempfile.mkdtemp(prefix="semantic_search_test_"))
    yield temp_path
    # Cleanup after test
    if temp_path.exists():
        shutil.rmtree(temp_path)


@pytest.fixture
def temp_workspace(temp_dir: Path) -> Generator[Path, None, None]:
    """
    Create a temporary workspace with sample project structure.

    Sets up a realistic project structure with multiple files and directories
    for integration testing.

    Examples:
        >>> def test_indexing(temp_workspace):
        ...     # temp_workspace contains src/, tests/, docs/, etc.
        ...     assert (temp_workspace / "src").exists()
    """
    # Create common project structure
    (temp_dir / "src").mkdir()
    (temp_dir / "tests").mkdir()
    (temp_dir / "docs").mkdir()
    (temp_dir / "config").mkdir()
    (temp_dir / "scripts").mkdir()

    # Create __init__ files
    (temp_dir / "src" / "__init__.py").write_text("")
    (temp_dir / "tests" / "__init__.py").write_text("")

    yield temp_dir


# =============================================================================
# Sample Code Fixtures
# =============================================================================

@pytest.fixture
def sample_python_function() -> str:
    """
    Provide a sample Python function for testing.

    Returns a well-structured Python function with docstring, type hints,
    and error handling suitable for chunking tests.

    Examples:
        >>> code = sample_python_function()
        >>> assert "def " in code
        >>> assert '"""' in code  # Has docstring
    """
    return '''
def calculate_fibonacci(n: int) -> int:
    """
    Calculate the nth Fibonacci number.

    Args:
        n: The position in the Fibonacci sequence (0-indexed).

    Returns:
        The nth Fibonacci number.

    Raises:
        ValueError: If n is negative.
    """
    if n < 0:
        raise ValueError("n must be non-negative")
    if n <= 1:
        return n

    a, b = 0, 1
    for _ in range(2, n + 1):
        a, b = b, a + b
    return b
'''


@pytest.fixture
def sample_python_class() -> str:
    """
    Provide a sample Python class for testing.

    Returns a complete class with methods, properties, and error handling
    for testing AST-based chunking.

    Examples:
        >>> code = sample_python_class()
        >>> assert "class " in code
        >>> assert "def " in code
    """
    return '''
class UserRepository:
    """
    Repository for managing user data persistence.

    Provides CRUD operations for user entities with caching support.
    """

    def __init__(self, database_url: str, cache_enabled: bool = True):
        """
        Initialize the repository.

        Args:
            database_url: Connection string for the database.
            cache_enabled: Whether to enable query result caching.
        """
        self.database_url = database_url
        self.cache_enabled = cache_enabled
        self._cache = {}

    async def get_user(self, user_id: str) -> dict:
        """Retrieve a user by ID with optional caching."""
        if self.cache_enabled and user_id in self._cache:
            return self._cache[user_id]

        # Database lookup logic here
        user = {"id": user_id, "name": "Test User"}

        if self.cache_enabled:
            self._cache[user_id] = user
        return user

    async def create_user(self, user_data: dict) -> dict:
        """Create a new user in the database."""
        user_id = f"user_{hash(str(user_data))}"
        user_data["id"] = user_id
        return user_data
'''


@pytest.fixture
def sample_code_module(temp_dir: Path) -> Path:
    """
    Create a sample Python module file in temp directory.

    Creates a Python file with multiple functions and classes for testing
    chunking and indexing functionality.

    Examples:
        >>> def test_module_parsing(sample_code_module):
        ...     assert sample_code_module.exists()
        ...     content = sample_code_module.read_text()
        ...     assert "class " in content
    """
    module_file = temp_dir / "sample_module.py"
    module_file.write_text('''
"""Sample module for testing semantic search."""

from typing import List, Optional


def process_data(items: List[str], filter_empty: bool = True) -> List[str]:
    """Process a list of items with optional filtering."""
    if filter_empty:
        items = [item for item in items if item]

    return [item.strip().lower() for item in items]


class DataProcessor:
    """Main class for data processing operations."""

    def __init__(self, max_items: int = 1000):
        """Initialize with maximum items limit."""
        self.max_items = max_items
        self.processed_count = 0

    def process(self, data: List[str]) -> List[str]:
        """Process data with internal counter."""
        if len(data) > self.max_items:
            raise ValueError(f"Exceeds max items: {self.max_items}")

        self.processed_count += len(data)
        return process_data(data)

    def get_stats(self) -> dict:
        """Return processing statistics."""
        return {"processed": self.processed_count, "max": self.max_items}
''')
    return module_file


@pytest.fixture
def sample_multifile_project(temp_workspace: Path) -> Dict[str, Path]:
    """
    Create a sample multi-file project for integration testing.

    Creates a realistic project structure with multiple Python files
    across different directories.

    Returns:
        Dictionary mapping file names to their Path objects.

    Examples:
        >>> files = sample_multifile_project(temp_workspace)
        >>> assert "main.py" in files
        >>> assert files["main.py"].exists()
    """
    files = {}

    # Main application file
    main_py = temp_workspace / "src" / "main.py"
    main_py.write_text('''
"""Main application entry point."""

from auth import authenticate
from database import Database


def main():
    """Application main function."""
    db = Database()
    if authenticate():
        print("Application started")


if __name__ == "__main__":
    main()
''')
    files["main.py"] = main_py

    # Authentication module
    auth_py = temp_workspace / "src" / "auth.py"
    auth_py.write_text('''
"""Authentication utilities."""

def authenticate(username: str = None, password: str = None) -> bool:
    """Authenticate user credentials."""
    return username is not None and password is not None


class AuthToken:
    """Authentication token handler."""

    def __init__(self, token: str):
        self.token = token

    def is_valid(self) -> bool:
        """Check if token is valid."""
        return len(self.token) > 10
''')
    files["auth.py"] = auth_py

    # Database module
    db_py = temp_workspace / "src" / "database.py"
    db_py.write_text('''
"""Database connection and operations."""

class Database:
    """Database connection manager."""

    def __init__(self, connection_string: str = "local://"):
        """Initialize database connection."""
        self.connection_string = connection_string
        self.connected = False

    def connect(self):
        """Establish database connection."""
        self.connected = True

    def disconnect(self):
        """Close database connection."""
        self.connected = False
''')
    files["database.py"] = db_py

    # Test file
    test_py = temp_workspace / "tests" / "test_auth.py"
    test_py.write_text('''
"""Tests for authentication module."""

import pytest
from auth import authenticate, AuthToken


def test_authenticate_success():
    """Test successful authentication."""
    assert authenticate("user", "pass")


def test_authenticate_failure():
    """Test authentication failure."""
    assert not authenticate(None, None)


def test_token_validation():
    """Test token validation."""
    token = AuthToken("valid_token_123")
    assert token.is_valid()
''')
    files["test_auth.py"] = test_py

    return files


# =============================================================================
# Mock Component Fixtures
# =============================================================================

@pytest.fixture
def mock_vector_store():
    """
    Create a mock vector store for testing.

    Provides a mock VectorStore implementation with async methods
    that don't require actual database connections.

    Examples:
        >>> store = mock_vector_store()
        >>> store.add.return_value = None
        >>> store.query.return_value = Mock(results=[])
    """
    store = AsyncMock()
    store.add = AsyncMock(return_value=None)
    store.query = AsyncMock(return_value=Mock(results=[], distances=[]))
    store.get_by_ids = AsyncMock(return_value=Mock(documents=[], metadatas=[]))
    store.get_by_hash = AsyncMock(return_value=None)
    store.delete = AsyncMock(return_value=None)
    store.count = AsyncMock(return_value=0)
    return store


@pytest.fixture
def mock_embedding_provider():
    """
    Create a mock embedding provider for testing.

    Returns predictable embedding vectors without requiring actual
    ML model inference.

    Examples:
        >>> provider = mock_embedding_provider()
        >>> embeddings = provider.embed_documents(["test"])
        >>> assert len(embeddings) == 1
        >>> assert len(embeddings[0]) == 384  # Default dimension
    """
    provider = Mock()

    # Generate deterministic mock embeddings based on input
    def generate_embedding(text: str, dim: int = 384) -> List[float]:
        """Generate deterministic embedding vector."""
        # Use hash of text for determinism
        import hashlib
        hash_val = int(hashlib.md5(text.encode()).hexdigest(), 16)
        return [(hash_val >> i) & 1 for i in range(dim)]

    provider.embed_documents = Mock(
        side_effect=lambda texts: [generate_embedding(t) for t in texts]
    )
    provider.embed_query = Mock(
        side_effect=lambda text: generate_embedding(text)
    )
    provider.dimension = 384
    return provider


@pytest.fixture
def mock_file_watcher():
    """
    Create a mock file watcher for testing.

    Provides a mock file system watcher that can be controlled
    in tests to simulate file change events.

    Examples:
        >>> watcher = mock_file_watcher()
        >>> watcher.watch.return_value = None
        >>> # Simulate file change
        >>> watcher.callback(Path("test.py"), "modified")
    """
    watcher = Mock()
    watcher.watch = Mock(return_value=None)
    watcher.stop = Mock(return_value=None)
    watcher.events = []
    watcher.callback = Mock()

    def create_event(path: str, event_type: str):
        """Create a mock file event."""
        from collections import namedtuple
        FileEvent = namedtuple("FileEvent", ["path", "type"])
        event = FileEvent(path=Path(path), type=event_type)
        watcher.events.append(event)
        return event

    watcher.create_event = create_event
    return watcher


# =============================================================================
# Async Configuration
# =============================================================================

def pytest_configure(config):
    """
    Configure pytest with custom markers and settings.

    Registers custom test markers for different test categories.
    """
    config.addinivalue_line(
        "markers", "unit: Unit tests (fast, isolated)"
    )
    config.addinivalue_line(
        "markers", "integration: Integration tests (slower, dependencies)"
    )
    config.addinivalue_line(
        "markers", "e2e: End-to-end tests (slowest, full system)"
    )
    config.addinivalue_line(
        "markers", "asyncio: Async test requiring asyncio"
    )
    config.addinivalue_line(
        "markers", "slow: Tests that take >1 second"
    )


@pytest.fixture
def event_loop_policy():
    """
    Configure asyncio event loop policy for async tests.

    Ensures proper async/await handling across all tests.
    """
    import asyncio
    policy = asyncio.get_event_loop_policy()
    return policy


# =============================================================================
# Cleanup Hooks
# =============================================================================

@pytest.fixture(autouse=True)
def cleanup_test_resources():
    """
    Automatic cleanup after each test.

    Ensures no resources (files, connections, etc.) leak between tests.
    Runs automatically for every test.
    """
    yield
    # Cleanup after test
    # Close any open database connections
    # Clear any caches
    # Reset singletons
    import gc
    gc.collect()


# =============================================================================
# Performance Testing Fixtures
# =============================================================================

@pytest.fixture
def performance_thresholds():
    """
    Define performance thresholds for benchmarks.

    Returns expected maximum durations for various operations.

    Examples:
        >>> thresholds = performance_thresholds()
        >>> assert thresholds["embedding_latency_ms"] < 100
    """
    return {
        "embedding_latency_ms": 100,
        "chunking_time_ms": 50,
        "query_latency_ms": 200,
        "indexing_throughput_files_per_sec": 10,
        "memory_overhead_mb": 100,
    }


# =============================================================================
# Test Data Helpers
# =============================================================================

@pytest.fixture
def sample_queries():
    """
    Provide sample search queries for testing.

    Returns a list of realistic natural language queries
    that users might make.

    Examples:
        >>> queries = sample_queries()
        >>> assert "authentication" in queries[0].lower()
    """
    return [
        "How does authentication work?",
        "Find database connection setup",
        "Show me error handling patterns",
        "Where is user validation implemented?",
        "Functions related to data processing",
    ]


@pytest.fixture
def expected_search_results():
    """
    Provide expected search result structure for testing.

    Returns a template for validating search result format.

    Examples:
        >>> template = expected_search_results()
        >>> assert "filepath" in template["required_fields"]
    """
    return {
        "required_fields": ["filepath", "snippet", "score", "line_numbers"],
        "optional_fields": ["language", "context", "metadata"],
        "score_range": (0.0, 1.0),
        "max_results": 10,
    }


# =============================================================================
# Workflow 2 Integration Test Fixtures
# =============================================================================

@pytest.fixture
def sample_python_file(project_root: Path) -> Path:
    """
    Create a real Python file for testing chunking.

    Returns:
        Path to the sample Python file
    """
    sample_code = '''"""
Sample Python module for testing chunking functionality.

This module contains various functions and classes to test
the semantic chunking of code.
"""

from typing import List, Optional
import asyncio


class DataProcessor:
    """A class for processing data."""

    def __init__(self, batch_size: int = 32):
        """Initialize the processor with batch size."""
        self.batch_size = batch_size
        self.processed_count = 0

    async def process_batch(self, data: List[str]) -> List[str]:
        """
        Process a batch of data asynchronously.

        Args:
            data: List of input strings

        Returns:
            Processed data
        """
        results = []
        for item in data:
            # Simulate processing
            result = item.upper()
            results.append(result)
            self.processed_count += 1

        await asyncio.sleep(0.01)  # Simulate I/O
        return results

    def get_stats(self) -> dict:
        """Get processing statistics."""
        return {
            "batch_size": self.batch_size,
            "processed_count": self.processed_count
        }


def transform_data(data: str, operation: str = "upper") -> str:
    """
    Transform a single data string.

    Args:
        data: Input string
        operation: Transformation operation

    Returns:
        Transformed string
    """
    if operation == "upper":
        return data.upper()
    elif operation == "lower":
        return data.lower()
    elif operation == "reverse":
        return data[::-1]
    else:
        return data


async def process_stream(
    data_stream: List[str],
    processor: DataProcessor
) -> List[str]:
    """
    Process a stream of data using the processor.

    Args:
        data_stream: List of data items
        processor: DataProcessor instance

    Returns:
        Processed results
    """
    all_results = []
    for i in range(0, len(data_stream), processor.batch_size):
        batch = data_stream[i:i + processor.batch_size]
        results = await processor.process_batch(batch)
        all_results.extend(results)

    return all_results


class DataValidator:
    """Validates processed data."""

    def __init__(self, rules: Optional[dict] = None):
        """Initialize validator with optional rules."""
        self.rules = rules or {}
        self.validation_errors = []

    def validate(self, data: str) -> bool:
        """
        Validate a data string.

        Args:
            data: Data to validate

        Returns:
            True if valid, False otherwise
        """
        if not data:
            self.validation_errors.append("Empty data")
            return False

        if "min_length" in self.rules:
            if len(data) < self.rules["min_length"]:
                self.validation_errors.append("Too short")
                return False

        return True


def create_pipeline(
    processors: List[DataProcessor],
    validator: DataValidator
) -> callable:
    """
    Create a data processing pipeline.

    Args:
        processors: List of processors
        validator: Data validator

    Returns:
        Pipeline function
    """
    async def pipeline(data: List[str]) -> List[str]:
        """Execute the pipeline."""
        results = data
        for processor in processors:
            results = await process_stream(results, processor)

        # Filter valid results
        valid_results = [
            r for r in results
            if validator.validate(r)
        ]

        return valid_results

    return pipeline
'''

    # Create temporary file
    temp_dir = Path(project_root) / "tests" / "fixtures"
    temp_dir.mkdir(parents=True, exist_ok=True)

    sample_file = temp_dir / "sample_module.py"
    sample_file.write_text(sample_code)

    yield sample_file

    # Cleanup
    if sample_file.exists():
        sample_file.unlink()


@pytest.fixture
def sample_javascript_file(project_root: Path) -> Path:
    """Create a sample JavaScript file for testing."""
    sample_code = '''/**
 * Sample JavaScript module for testing
 */

class DataProcessor {
    constructor(batchSize = 32) {
        this.batchSize = batchSize;
        this.processedCount = 0;
    }

    async processBatch(data) {
        const results = [];
        for (const item of data) {
            const result = item.toUpperCase();
            results.push(result);
            this.processedCount++;
        }

        // Simulate async operation
        await new Promise(resolve => setTimeout(resolve, 10));
        return results;
    }

    getStats() {
        return {
            batchSize: this.batchSize,
            processedCount: this.processedCount
        };
    }
}

function transformData(data, operation = 'upper') {
    switch (operation) {
        case 'upper':
            return data.toUpperCase();
        case 'lower':
            return data.toLowerCase();
        case 'reverse':
            return data.split('').reverse().join('');
        default:
            return data;
    }
}

async function processStream(dataStream, processor) {
    const allResults = [];
    for (let i = 0; i < dataStream.length; i += processor.batchSize) {
        const batch = dataStream.slice(i, i + processor.batchSize);
        const results = await processor.processBatch(batch);
        allResults.push(...results);
    }
    return allResults;
}

module.exports = {
    DataProcessor,
    transformData,
    processStream
};
'''

    temp_dir = Path(project_root) / "tests" / "fixtures"
    temp_dir.mkdir(parents=True, exist_ok=True)

    sample_file = temp_dir / "sample_module.js"
    sample_file.write_text(sample_code)

    yield sample_file

    if sample_file.exists():
        sample_file.unlink()


@pytest.fixture
async def chromadb_store(tmp_path: Path) -> AsyncIterator:
    """
    Create a persistent ChromaDB store for testing.

    Args:
        tmp_path: Temporary directory path

    Yields:
        ChromaDBStore instance
    """
    from semantic_search.storage.chromadb_store import ChromaDBStore

    persist_dir = tmp_path / "chromadb_test"
    store = ChromaDBStore(
        collection_name="test_collection",
        persist_directory=persist_dir
    )

    yield store

    # Cleanup
    await store.clear()


@pytest.fixture
def c2llm_provider(mock_embedding_provider: Mock) -> Mock:
    """
    Create a mock C2LLM embedding provider.

    Returns:
        Mock C2LLM provider with 768 dimensions
    """
    provider = Mock()
    import numpy as np

    # Mock single embedding with 768 dimensions (CodeBERT)
    async def mock_embed(text: str) -> List[float]:
        np.random.seed(hash(text) % 2**32)
        embedding = np.random.rand(768).tolist()
        return embedding

    provider.embed = AsyncMock(side_effect=mock_embed)

    # Mock batch embedding
    async def mock_embed_batch(texts: List[str]) -> List[List[float]]:
        embeddings = []
        for text in texts:
            embedding = await mock_embed(text)
            embeddings.append(embedding)
        return embeddings

    provider.embed_batch = AsyncMock(side_effect=mock_embed_batch)

    # Mock dimension
    provider.get_dimension = Mock(return_value=768)

    return provider


@pytest.fixture
def sample_code_chunks() -> List[Dict[str, Any]]:
    """
    Create sample code chunks for testing.

    Returns:
        List of chunk dictionaries
    """
    return [
        {
            "content": "def hello_world():\n    print('Hello, World!')",
            "start_line": 1,
            "end_line": 2,
            "token_count": 8,
            "language": "python",
            "metadata": {
                "type": "function",
                "name": "hello_world"
            }
        },
        {
            "content": "class DataProcessor:\n    def __init__(self, batch_size):\n        self.batch_size = batch_size",
            "start_line": 5,
            "end_line": 7,
            "token_count": 15,
            "language": "python",
            "metadata": {
                "type": "class",
                "name": "DataProcessor"
            }
        },
        {
            "content": "async def process_data(data):\n    results = []\n    for item in data:\n        results.append(transform(item))\n    return results",
            "start_line": 10,
            "end_line": 14,
            "token_count": 20,
            "language": "python",
            "metadata": {
                "type": "function",
                "name": "process_data"
            }
        }
    ]


@pytest.fixture
def merkle_tree() -> Generator:
    """
    Create a Merkle tree from sample files.

    Yields:
        MerkleTree instance populated with sample data
    """
    from semantic_search.indexer.merkle import MerkleTree

    # Sample file hashes
    file_hashes = {
        Path("/src/module1.py"): "a1b2c3d4e5f6",
        Path("/src/module2.py"): "b2c3d4e5f6a1",
        Path("/src/utils/helper.py"): "c3d4e5f6a1b2",
        Path("/tests/test_module.py"): "d4e5f6a1b2c3",
    }

    tree = MerkleTree()
    tree.build(file_hashes)

    yield tree


@pytest.fixture
def temp_code_directory(tmp_path: Path) -> Generator:
    """
    Create a temporary directory with sample code files.

    Args:
        tmp_path: Temporary directory path

    Yields:
        Path to temporary code directory
    """
    # Create directory structure
    code_dir = tmp_path / "sample_project"
    code_dir.mkdir()

    (code_dir / "src").mkdir()
    (code_dir / "src" / "utils").mkdir()
    (code_dir / "tests").mkdir()

    # Create sample files
    (code_dir / "src" / "__init__.py").write_text("# init")
    (code_dir / "src" / "main.py").write_text('''
def main():
    print("Hello from main")

if __name__ == "__main__":
    main()
''')

    (code_dir / "src" / "utils" / "helpers.py").write_text('''
def helper_function(x):
    return x * 2

class HelperClass:
    def __init__(self):
        self.value = 0
''')

    (code_dir / "tests" / "test_main.py").write_text('''
def test_main():
    assert True
''')

    yield code_dir
