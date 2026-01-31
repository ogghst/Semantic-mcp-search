# Quick Start Guide: Writing Tests

This guide helps you quickly write tests for the Semantic MCP Search project.

## Template: Writing a New Test File

### 1. Unit Test Template

```python
"""
Unit tests for [MODULE_NAME].

Test Pattern: AAA (Arrange-Act-Assert)
"""

import pytest
from pathlib import Path


# Import the module you're testing
# from semantic_search.[module] import [Class/Function]


class Test[FeatureName]:
    """Test suite for [Feature]."""

    @pytest.fixture
    def setup_data(self):
        """Provide test data for this test class."""
        return {"key": "value"}

    def test_basic_functionality(self, setup_data):
        """
        Test that [feature] works correctly.

        Given: [preconditions]
        When: [action]
        Then: [expected outcome]
        """
        # Arrange
        data = setup_data

        # Act
        result = your_function(data)

        # Assert
        assert result is not None

    @pytest.mark.parametrize("input,expected", [
        ("test1", "result1"),
        ("test2", "result2"),
    ])
    def test_multiple_cases(self, input, expected):
        """Test multiple input/output cases."""
        assert your_function(input) == expected

    def test_error_handling(self):
        """Test that errors are handled correctly."""
        with pytest.raises(ValueError, match="expected message"):
            your_function(invalid_input)
```

### 2. Async Test Template

```python
"""
Async tests for [MODULE_NAME].
"""

import pytest


class TestAsyncFeature:
    """Test suite for async operations."""

    @pytest.mark.asyncio
    async def test_async_function(self):
        """Test async function works correctly."""
        # Act
        result = await your_async_function()

        # Assert
        assert result is not None

    @pytest.mark.asyncio
    async def test_async_with_fixture(self, mock_vector_store):
        """Test async function with mock fixture."""
        # Setup mock
        mock_vector_store.query.return_value = {"results": []}

        # Act
        result = await async_function(mock_vector_store)

        # Assert
        mock_vector_store.query.assert_called_once()
```

### 3. Integration Test Template

```python
"""
Integration tests for [FEATURE].

Tests multiple components working together.
"""

import pytest


@pytest.mark.integration
class TestFeatureIntegration:
    """Integration test suite."""

    def test_end_to_end_flow(self, temp_workspace, mock_embedding_provider):
        """
        Test complete workflow from start to finish.

        Given: A temporary workspace with code
        When: The full pipeline runs
        Then: Expected results are produced
        """
        # Arrange: Set up workspace and mocks
        embedding_provider = mock_embedding_provider

        # Act: Run the full flow
        result = run_pipeline(temp_workspace)

        # Assert: Verify the outcome
        assert result["success"] is True
        assert len(result["indexed_files"]) > 0
```

## Common Testing Patterns

### Pattern 1: Mocking External Dependencies

```python
def test_with_mock(self, mock_vector_store):
    """Test using a mock fixture."""
    # Setup mock behavior
    mock_vector_store.query.return_value = {
        "results": ["doc1", "doc2"],
        "distances": [0.1, 0.2]
    }

    # Test your code
    results = search_function("query")

    # Verify mock was called correctly
    mock_vector_store.query.assert_called_once()
    assert len(results) == 2
```

### Pattern 2: Testing File Operations

```python
def test_file_processing(self, temp_dir):
    """Test processing files using temp directory."""
    # Create test file
    test_file = temp_dir / "test.py"
    test_file.write_text("def foo(): pass")

    # Process file
    result = process_file(test_file)

    # Assertions
    assert result.success is True
    # temp_dir is automatically cleaned up
```

### Pattern 3: Performance Testing

```python
@pytest.mark.slow
def test_performance(self, large_data, performance_thresholds):
    """Test that code meets performance requirements."""
    import time

    start = time.time()
    result = process_large_data(large_data)
    duration = time.time() - start

    assert duration < performance_thresholds["processing_time_sec"]
```

### Pattern 4: Exception Testing

```python
def test_raises_exception(self):
    """Test that correct exception is raised."""
    with pytest.raises(ValueError, match="Invalid input"):
        your_function("invalid")

def test_raises_no_exception(self):
    """Test that no exception is raised."""
    try:
        your_function("valid")
    except Exception as e:
        pytest.fail(f"Unexpected exception: {e}")
```

## Using Fixtures

### Built-in Fixtures (from conftest.py)

```python
# Test settings
def test_with_settings(test_settings):
    """Access test configuration."""
    assert test_settings["VECTOR_STORE_BACKEND"] == "memory"

# Temporary directory (auto-cleanup)
def test_with_temp_dir(temp_dir):
    """Get temporary directory for files."""
    test_file = temp_dir / "test.txt"
    test_file.write_text("content")
    assert test_file.exists()

# Sample code
def test_with_sample_code(sample_python_function):
    """Use sample Python code."""
    assert "def " in sample_python_function

# Mock vector store
def test_with_mock_store(mock_vector_store):
    """Use mocked vector store."""
    mock_vector_store.query.return_value = []
    # Test code...

# Mock embedding provider
def test_with_mock_embeddings(mock_embedding_provider):
    """Use mocked embedding provider."""
    embeddings = mock_embedding_provider.embed_documents(["test"])
    assert len(embeddings) == 1
```

### Creating Custom Fixtures

```python
# Add to tests/conftest.py or at top of test file

@pytest.fixture
def my_test_data():
    """Provide test data."""
    return {"input": "test", "expected": "result"}

@pytest.fixture
def custom_object():
    """Provide a configured object."""
    obj = MyClass()
    obj.configure(setting="value")
    yield obj
    # Cleanup (optional)
    obj.cleanup()
```

## Running Your Tests

### Run specific test file
```bash
pytest tests/unit/test_my_feature.py
```

### Run specific test class
```bash
pytest tests/unit/test_my_feature.py::TestMyFeature
```

### Run specific test method
```bash
pytest tests/unit/test_my_feature.py::TestMyFeature::test_method_name
```

### Run with verbose output
```bash
pytest -v tests/unit/test_my_feature.py
```

### Run with debugging
```bash
pytest --pdb tests/unit/test_my_feature.py
```

### Run only tests matching a pattern
```bash
pytest -k "test_chunking"  # Runs all tests with "chunking" in name
```

## Test Markers

### Add markers to your tests
```python
@pytest.mark.unit
def test_something():
    """This is a unit test."""
    pass

@pytest.mark.slow
def test_slow_operation():
    """This is a slow test."""
    pass

@pytest.mark.chunking
def test_chunking_feature():
    """This is a chunking-specific test."""
    pass
```

### Run tests by marker
```bash
pytest -m unit          # Only unit tests
pytest -m "not slow"    # All tests except slow ones
pytest -m "slow and integration"  # Tests with both markers
```

## Best Practices Checklist

### ✅ DO
- Use descriptive test names: `test_chunk_python_function_returns_chunks`
- Follow AAA pattern (Arrange-Act-Assert)
- Use fixtures for shared setup
- Test both success and failure cases
- Keep tests independent (no dependencies between tests)
- Clean up resources (use fixtures with yield)
- Add docstrings explaining what and why
- Use parametrize for multiple test cases
- Mock external dependencies
- Test edge cases and boundaries

### ❌ DON'T
- Don't write tests that depend on execution order
- Don't use print statements in tests (use assertions)
- Don't hardcode file paths (use temp_dir fixture)
- Don't test third-party libraries
- Don't write overly complex tests
- Don't skip tests without reason and ticket reference
- Don't use mutable default arguments in fixtures
- Don't forget to mock external services/APIs

## Debugging Tests

### Show print output
```bash
pytest -s tests/unit/test_my_feature.py
```

### Drop into debugger on error
```python
def test_with_debugger(self):
    import pdb; pdb.set_trace()
    # Code will pause here
    result = my_function()
    assert result
```

### Show local variables
```bash
pytest --showlocals tests/unit/test_my_feature.py
```

### Run last failed tests
```bash
pytest --lf
```

### Run tests until first failure
```bash
pytest -x
```

## Coverage

### Check coverage for your test
```bash
pytest --cov=src.semantic_search.my_module tests/unit/test_my_feature.py
```

### Generate HTML coverage report
```bash
pytest --cov=src --cov-report=html
open htmlcov/index.html
```

### Check which lines are missing coverage
```bash
pytest --cov=src --cov-report=term-missing
```

## Examples: Real Tests from test_chunker.py

### Example 1: Simple unit test
```python
def test_chunker_initialization(self):
    """Test that chunker initializes with correct parameters."""
    # Arrange
    chunk_size = 1000
    overlap = 100

    # Act
    chunker = CodeChunker(chunk_size=chunk_size, overlap=overlap)

    # Assert
    assert chunker.chunk_size == chunk_size
    assert chunker.overlap == overlap
```

### Example 2: Parameterized test
```python
@pytest.mark.parametrize("code_content,language", [
    ("def foo(): pass", "python"),
    ("function bar() {}", "javascript"),
])
def test_chunk_simple_code(self, code_content, language):
    """Test chunking simple code snippets."""
    chunker = CodeChunker()
    chunks = chunker.chunk_code(code_content, language=language)
    assert len(chunks) > 0
```

### Example 3: Async test
```python
@pytest.mark.asyncio
async def test_async_operation(self, mock_vector_store):
    """Test async functionality."""
    mock_vector_store.query.return_value = {"results": []}
    result = await search_function("query", mock_vector_store)
    assert result is not None
```

## Getting Help

- Run `pytest --help` for all pytest options
- Check `tests/README.md` for detailed documentation
- Review `tests/unit/test_chunker.py` for examples
- Visit [Pytest Documentation](https://docs.pytest.org/)

## Quick Reference

```bash
# Basic commands
pytest                          # Run all tests
pytest -v                       # Verbose output
pytest -s                       # Show print output
pytest --cov=src                # With coverage
pytest -m "not slow"            # Skip slow tests
pytest -k "keyword"             # Run tests matching keyword
pytest --lf                     # Run last failed
pytest -x                       # Stop on first failure

# Useful options
--pdb                           # Drop into debugger on error
--showlocals                    # Show local variables
-vv                             # Extra verbose
--tb=short                      # Shorter traceback format
--durations=10                  # Show 10 slowest tests
```

Happy testing! 🧪
