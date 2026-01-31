# Test Quick Reference

## Essential Commands

```bash
# Run tests
pytest                                    # All tests
pytest -v                                 # Verbose
pytest -s                                 # Show output
pytest -x                                 # Stop on first failure
pytest --lf                               # Last failed only

# Coverage
pytest --cov=src                          # Terminal coverage
pytest --cov=src --cov-report=html        # HTML report
pytest --cov=src --cov-report=term-missing # Show missing lines

# By marker
pytest -m unit                            # Unit tests only
pytest -m "not slow"                      # Skip slow tests
pytest -m chunking                        # Chunking tests only

# Specific tests
pytest tests/unit/test_chunker.py         # Specific file
pytest tests/unit/test_chunker.py::TestPythonChunking  # Specific class
pytest tests/unit/test_chunker.py::TestPythonChunking::test_extract_function  # Specific method

# Debugging
pytest --pdb                              # Drop into debugger on error
pytest --showlocals                       # Show local variables
pytest -vv                                # Extra verbose
pytest --tb=short                         # Shorter tracebacks

# Performance
pytest -n auto                            # Parallel execution (requires pytest-xdist)
pytest --durations=10                     # Show 10 slowest tests
```

## Essential Fixtures

```python
# Setup
def test_with_temp_dir(temp_dir):
    # Auto-cleanup temporary directory
    test_file = temp_dir / "test.txt"
    test_file.write_text("content")

# Sample code
def test_with_samples(sample_python_function):
    # Simple function with docstring
    assert "def " in sample_python_function

def test_with_class(sample_python_class):
    # Complete class with methods
    assert "class " in sample_python_class

def test_with_module(sample_code_module):
    # Full module file (Path object)
    content = sample_code_module.read_text()

def test_with_project(sample_multifile_project):
    # Multi-file project with {main.py, auth.py, database.py}
    main_py = sample_multifile_project["main.py"]

# Mocks
def test_with_mocks(mock_vector_store, mock_embedding_provider):
    # Pre-configured async mocks
    mock_vector_store.query.return_value = {"results": []}
    embeddings = mock_embedding_provider.embed_documents(["test"])

# Configuration
def test_with_config(test_settings, performance_thresholds):
    # Test configuration
    assert test_settings["VECTOR_STORE_BACKEND"] == "memory"
    max_time = performance_thresholds["chunking_time_ms"]
```

## Test Template

```python
"""
Tests for [FEATURE].
"""

import pytest


class TestFeature:
    """Test suite for [Feature]."""

    def test_basic_functionality(self):
        """
        Test that feature works.

        Given: [preconditions]
        When: [action]
        Then: [expected outcome]
        """
        # Arrange
        input_data = "test"

        # Act
        result = your_function(input_data)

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
        """Test error handling."""
        with pytest.raises(ValueError, match="expected message"):
            your_function(invalid_input)

    @pytest.mark.asyncio
    async def test_async_function(self):
        """Test async function."""
        result = await your_async_function()
        assert result is not None
```

## Markers

```python
@pytest.mark.unit          # Unit test (fast, isolated)
@pytest.mark.integration   # Integration test
@pytest.mark.e2e          # End-to-end test
@pytest.mark.asyncio      # Async test
@pytest.mark.slow         # Takes >1 second
@pytest.mark.chunking     # Chunking functionality
@pytest.mark.embedding    # Embedding tests
@pytest.mark.vector_store # Vector store tests
@pytest.mark.indexing     # Indexing tests
@pytest.mark.search       # Search tests
@pytest.mark.mcp          # MCP server tests
@pytest.mark.performance  # Performance test
```

## Common Patterns

### Mock Return Value
```python
def test_with_mock(self, mock_vector_store):
    mock_vector_store.query.return_value = {
        "results": ["doc1", "doc2"],
        "distances": [0.1, 0.2]
    }
    result = search_function("query")
    assert len(result) == 2
```

### Assert Mock Called
```python
def test_mock_called(self, mock_vector_store):
    function_using_mock(mock_vector_store)
    mock_vector_store.query.assert_called_once()
    mock_vector_store.query.assert_called_with("expected_query")
```

### Test Exception
```python
def test_raises_exception(self):
    with pytest.raises(ValueError, match="Invalid input"):
        function_with_error("invalid")
```

### Test No Exception
```python
def test_no_exception(self):
    try:
        your_function("valid")
    except Exception as e:
        pytest.fail(f"Unexpected exception: {e}")
```

### Performance Test
```python
@pytest.mark.slow
def test_performance(self, large_data):
    import time
    start = time.time()
    result = process(large_data)
    duration = time.time() - start
    assert duration < 1.0  # Max 1 second
```

## Custom Fixture

```python
@pytest.fixture
def my_custom_data():
    """Provide custom test data."""
    data = {"key": "value"}
    yield data
    # Cleanup (optional)
    data.clear()
```

## Coverage Targets

- **Statements**: >80%
- **Branches**: >75%
- **Functions**: >80%
- **Lines**: >80%

## File Locations

```
tests/
├── conftest.py                    # All fixtures
├── README.md                      # Full guide
├── TESTING_GUIDE.md               # Quick start
├── fixtures/sample_code.py        # Sample code
├── unit/test_*.py                 # Unit tests
└── integration/test_*.py          # Integration tests
```

## Getting Help

- `pytest --help` - All pytest options
- `/tests/README.md` - Full documentation
- `/tests/TESTING_GUIDE.md` - Writing tests guide
- `/tests/unit/test_chunker.py` - Real examples
- https://docs.pytest.org/ - Official docs
