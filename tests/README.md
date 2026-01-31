# Test Infrastructure - Semantic MCP Search

This document describes the test infrastructure for the Semantic MCP Search project.

## Directory Structure

```
tests/
├── __init__.py                 # Package initialization
├── conftest.py                 # Pytest configuration and shared fixtures
├── fixtures/                   # Test fixtures and sample data
│   ├── __init__.py
│   └── sample_code.py          # Sample code for testing
├── unit/                       # Unit tests (fast, isolated)
│   ├── __init__.py
│   └── test_chunker.py         # Chunking unit tests (with test pattern docs)
└── integration/                # Integration tests (slower, dependencies)
    └── __init__.py
```

## Running Tests

### Run all tests
```bash
pytest
```

### Run with coverage
```bash
pytest --cov=src --cov-report=html
```

### Run specific test file
```bash
pytest tests/unit/test_chunker.py
```

### Run specific test
```bash
pytest tests/unit/test_chunker.py::TestPythonChunking::test_extract_function -v
```

### Run only unit tests
```bash
pytest -m unit
```

### Run tests in parallel (faster)
```bash
pytest -n auto
```

### Skip slow tests
```bash
pytest -m "not slow"
```

### Run with verbose output
```bash
pytest -v -s
```

## Test Configuration

### pytest.ini
Main pytest configuration file with:
- Test discovery patterns
- Coverage settings
- Asyncio configuration
- Custom markers

### .coveragerc
Coverage configuration with:
- Source code paths
- Branch coverage enabled
- HTML/XML report settings
- Exclude patterns

### conftest.py
Shared fixtures for all tests:
- `test_settings`: Test configuration
- `temp_dir`: Temporary directory (auto-cleanup)
- `temp_workspace`: Temporary project structure
- `sample_python_function/class`: Sample code snippets
- `sample_code_module`: Complete module file
- `sample_multifile_project`: Multi-file project
- `mock_vector_store`: Mock vector store
- `mock_embedding_provider`: Mock embeddings
- `mock_file_watcher`: Mock file watcher
- `performance_thresholds`: Performance benchmarks
- `sample_queries`: Test search queries
- `expected_search_results`: Result validation template

## Test Categories

### Markers
Tests are categorized using pytest markers:

- `@pytest.mark.unit`: Unit tests (fast, isolated)
- `@pytest.mark.integration`: Integration tests (slower)
- `@pytest.mark.e2e`: End-to-end tests (slowest)
- `@pytest.mark.asyncio`: Async tests
- `@pytest.mark.slow`: Tests taking >1 second
- `@pytest.mark.chunking`: Chunking tests
- `@pytest.mark.embedding`: Embedding tests
- `@pytest.mark.vector_store`: Vector store tests
- `@pytest.mark.indexing`: Indexing tests
- `@pytest.mark.search`: Search tests
- `@pytest.mark.mcp`: MCP server tests
- `@pytest.mark.performance`: Performance tests

### Usage Examples
```bash
# Run only unit tests
pytest -m unit

# Run all tests except slow ones
pytest -m "not slow"

# Run chunking tests
pytest -m chunking
```

## Test Patterns

### 1. AAA Pattern (Arrange-Act-Assert)
```python
def test_something(self):
    # Arrange: Set up test data
    chunker = CodeChunker()
    code = "def foo(): pass"

    # Act: Execute the function
    chunks = chunker.chunk_code(code, "python")

    # Assert: Verify results
    assert len(chunks) == 1
```

### 2. Given-When-Then (Behavioral)
```python
def test_something_else(self):
    # Given: Preconditions
    chunker = CodeChunker(chunk_size=100)

    # When: Action performed
    chunks = chunker.chunk_code(large_code, "python")

    # Then: Expected outcome
    assert all(len(c.content) <= 120 for c in chunks)
```

### 3. Table-Driven Tests
```python
@pytest.mark.parametrize("input,expected", [
    ("short", 1),
    ("medium length text", 2),
    ("very long text " * 100, 10),
])
def test_chunking_various_lengths(self, input, expected):
    chunker = CodeChunker()
    chunks = chunker.chunk_code(input, "python")
    assert len(chunks) == expected
```

## Fixtures Guide

### Using Fixtures
```python
def test_with_fixtures(self, sample_code_module, mock_vector_store):
    # sample_code_module: Path to a temporary Python file
    # mock_vector_store: Mocked vector store

    code = sample_code_module.read_text()
    chunks = chunker.chunk_file(sample_code_module)
    mock_vector_store.add.assert_called_once()
```

### Creating Custom Fixtures
Add to `tests/conftest.py`:
```python
@pytest.fixture
def my_custom_fixture():
    # Setup
    data = {"key": "value"}
    yield data
    # Teardown
    data.clear()
```

## Coverage Reports

### Generate HTML coverage report
```bash
pytest --cov=src --cov-report=html
open htmlcov/index.html
```

### Generate terminal coverage report
```bash
pytest --cov=src --cov-report=term-missing
```

### Generate XML coverage report (for CI/CD)
```bash
pytest --cov=src --cov-report=xml
```

## Continuous Integration

### GitHub Actions Example
```yaml
- name: Run tests
  run: |
    pytest --cov=src --cov-report=xml --cov-report=term

- name: Upload coverage
  uses: codecov/codecov-action@v3
  with:
    file: ./coverage.xml
```

## Best Practices

### 1. Test Isolation
- Each test should be independent
- Use fixtures for shared setup
- Clean up after tests

### 2. Descriptive Names
```python
# Good
def test_chunk_python_function_extract_function_body(self):

# Bad
def test_chunk_1(self):
```

### 3. Test Documentation
```python
def test_feature(self):
    """
    Test that feature X works correctly.

    Given: Preconditions
    When: Action
    Then: Expected outcome
    """
```

### 4. Performance Tests
```python
@pytest.mark.slow
def test_large_file_performance(self, large_file):
    import time
    start = time.time()
    result = process(large_file)
    duration = time.time() - start
    assert duration < 1.0  # Max 1 second
```

### 5. Error Testing
```python
def test_invalid_input_raises_error(self):
    chunker = CodeChunker()
    with pytest.raises(ValueError, match="Invalid input"):
        chunker.chunk_code("", "python")
```

## Test Data

### Sample Code Locations
- `tests/fixtures/sample_code.py`: Comprehensive sample code
- `conftest.py` fixtures: Small code snippets
- `sample_multifile_project`: Full project structure

### Creating Test Data
```python
@pytest.fixture
def custom_test_data(temp_dir):
    test_file = temp_dir / "test.py"
    test_file.write_text("your code here")
    return test_file
```

## Debugging Tests

### Run with debugger
```bash
pytest --pdb
```

### Drop into debugger on failure
```python
def test_debugging(self):
    import pdb; pdb.set_trace()
    # Test code...
```

### Show print output
```bash
pytest -s
```

### Show local variables on failure
```bash
pytest --showlocals
```

## Async Testing

### Writing async tests
```python
@pytest.mark.asyncio
async def test_async_function(self):
    result = await async_function()
    assert result is not None
```

### Async fixtures
```python
@pytest_asyncio.fixture
async def async_fixture():
    await setup()
    yield resource
    await cleanup()
```

## Resources

- [Pytest Documentation](https://docs.pytest.org/)
- [Pytest Asyncio](https://pytest-asyncio.readthedocs.io/)
- [Coverage.py](https://coverage.readthedocs.io/)
- [Test Patterns](https://martinfowler.com/bliki/GivenWhenThen.html)
