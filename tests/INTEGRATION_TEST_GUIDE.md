# Integration Tests for Workflow 2 - Testing Guide

## Overview

Comprehensive integration tests have been created for the Semantic MCP Search indexing pipeline (Workflow 2). This test suite ensures >80% test coverage for all critical indexing components.

## Test Statistics

- **File**: `/home/nicola/dev/Semantic-mcp-search/tests/integration/test_indexing_integration.py`
- **Total Lines**: 1,242
- **Test Functions**: 38
- **Test Classes**: 6

## Test Structure

### 1. TestMerkleTreeDiffDetection (8 tests)
Tests for Merkle tree-based change detection system.

```bash
# Run all Merkle tree tests
pytest tests/integration/test_indexing_integration.py::TestMerkleTreeDiffDetection -v
```

**Tests:**
- `test_build_merkle_tree_from_files` - Build tree from real code directory
- `test_detect_file_changes` - Detect modified files
- `test_detect_added_files` - Detect new files
- `test_detect_deleted_files` - Detect removed files
- `test_merkle_tree_serialization` - Serialize/deserialize tree
- `test_verify_file_integrity` - Verify file content hashes
- `test_merkle_tree_build_performance` - Performance benchmark

**Coverage:**
- Tree building from file hashes
- Change detection (add, modify, delete)
- Root hash verification
- Serialization/deserialization
- Performance for small directories

### 2. TestCodeChunkingIntegration (5 tests)
Tests for code chunking functionality.

```bash
# Run chunking tests
pytest tests/integration/test_indexing_integration.py::TestCodeChunkingIntegration -v
```

**Tests:**
- `test_chunk_python_file` - Chunk Python files
- `test_chunk_javascript_file` - Chunk JavaScript files
- `test_chunk_respects_boundaries` - Verify semantic boundaries
- `test_chunk_metadata_extraction` - Verify metadata extraction
- `test_chunk_with_different_sizes` - Test different chunk sizes

**Coverage:**
- Python file chunking
- JavaScript file chunking
- Semantic boundary detection
- Metadata extraction (type, name, parameters)
- Chunk size and overlap handling

### 3. TestVectorStoreOperations (10 tests)
Tests for ChromaDB vector store operations.

```bash
# Run vector store tests
pytest tests/integration/test_indexing_integration.py::TestVectorStoreOperations -v
```

**Tests:**
- `test_add_single_embedding` - Add one embedding
- `test_add_batch_embeddings` - Batch add embeddings
- `test_search_embeddings` - Similarity search
- `test_search_with_filters` - Search with metadata filters
- `test_delete_embedding` - Delete by ID
- `test_delete_by_metadata` - Delete by metadata filter
- `test_get_embedding` - Retrieve by ID
- `test_clear_store` - Clear all embeddings
- `test_search_performance` - Search benchmark
- `test_vector_store_batch_add_performance` - Batch add benchmark

**Coverage:**
- CRUD operations (Create, Read, Update, Delete)
- Batch operations
- Similarity search
- Metadata filtering
- Performance benchmarks

### 4. TestEmbeddingGeneration (6 tests)
Tests for embedding generation providers.

```bash
# Run embedding tests
pytest tests/integration/test_indexing_integration.py::TestEmbeddingGeneration -v
```

**Tests:**
- `test_c2llm_single_embedding` - C2LLM single embedding
- `test_c2llm_batch_embeddings` - C2LLM batch embeddings
- `test_remote_embedding` - Remote provider embedding
- `test_embedding_normalization` - L2 normalization
- `test_cosine_similarity` - Similarity calculation
- `test_embedding_determinism` - Deterministic output

**Coverage:**
- C2LLM provider (768-dim CodeBERT)
- Remote provider (1536-dim OpenAI)
- Normalization
- Cosine similarity
- Batch processing

### 5. TestPerformanceBenchmarks (6 tests)
Performance benchmarks for indexing pipeline.

```bash
# Run performance tests (marked as slow)
pytest tests/integration/test_indexing_integration.py::TestPerformanceBenchmarks -v -m slow
```

**Tests:**
- `test_chunking_performance` - Chunking <100ms for typical files
- `test_embedding_generation_performance` - 50 embeddings <5s
- `test_vector_store_batch_add_performance` - 100 embeddings <2s
- `test_search_performance` - Search <500ms
- `test_end_to_end_indexing_performance` - Full pipeline <1s
- `test_merkle_tree_build_performance` - Tree build <50ms

**Coverage:**
- Chunking throughput
- Embedding generation latency
- Vector store operation speed
- End-to-end pipeline performance
- Merkle tree build time

### 6. TestEdgeCases (4 tests)
Edge cases and error handling.

```bash
# Run edge case tests
pytest tests/integration/test_indexing_integration.py::TestEdgeCases -v
```

**Tests:**
- `test_merkle_tree_empty_files` - Handle empty file list
- `test_chunk_empty_file` - Chunk empty files
- `test_search_empty_store` - Search empty vector store
- `test_get_nonexistent_embedding` - Get missing embedding
- `test_concurrent_add_operations` - Concurrent operations

**Coverage:**
- Empty inputs
- Missing data
- Concurrent access
- Error handling

## Running Tests

### Prerequisites

Install test dependencies:

```bash
pip install -r requirements-test.txt
```

Or install manually:

```bash
pip install pytest pytest-asyncio pytest-cov pytest-timeout
pip install chromadb numpy tree-sitter
```

### Run All Integration Tests

```bash
# Run all integration tests
pytest tests/integration/ -v

# Run with coverage
pytest tests/integration/ -v --cov=src/semantic_search --cov-report=html

# Run with detailed output
pytest tests/integration/ -vv --tb=long
```

### Run Specific Test Categories

```bash
# Run only unit tests
pytest tests/ -m unit -v

# Run only integration tests
pytest tests/ -m integration -v

# Run only performance tests
pytest tests/ -m "slow and performance" -v

# Run only chunking tests
pytest tests/ -m chunking -v

# Run only embedding tests
pytest tests/ -m embedding -v

# Run only vector store tests
pytest tests/ -m vector_store -v
```

### Run Specific Test Classes

```bash
# Run only Merkle tree tests
pytest tests/integration/test_indexing_integration.py::TestMerkleTreeDiffDetection -v

# Run only chunking tests
pytest tests/integration/test_indexing_integration.py::TestCodeChunkingIntegration -v

# Run only vector store tests
pytest tests/integration/test_indexing_integration.py::TestVectorStoreOperations -v
```

### Run Individual Tests

```bash
# Run specific test
pytest tests/integration/test_indexing_integration.py::TestMerkleTreeDiffDetection::test_build_merkle_tree_from_files -v
```

## Test Coverage

### Coverage Report

Generate detailed coverage report:

```bash
# Generate HTML coverage report
pytest tests/integration/ -v --cov=src/semantic_search --cov-report=html

# View coverage in browser
open htmlcov/index.html  # macOS
xdg-open htmlcov/index.html  # Linux
```

### Target Coverage

- **Statements**: >80%
- **Branches**: >75%
- **Functions**: >80%
- **Lines**: >80%

### Modules Covered

1. **Merkle Tree** (`src/semantic_search/indexer/merkle.py`)
   - Tree building
   - Change detection
   - Serialization
   - Hash verification

2. **Code Chunker** (`src/semantic_search/processing/chunker.py`)
   - File parsing
   - AST-based chunking
   - Metadata extraction
   - Size-based fallback

3. **Vector Store** (`src/semantic_search/storage/chromadb_store.py`)
   - CRUD operations
   - Batch operations
   - Search and filtering
   - Persistence

4. **Embeddings** (`src/semantic_search/embeddings/`)
   - C2LLM provider
   - Remote provider
   - Normalization
   - Similarity calculation

## Fixtures (conftest.py)

### Workflow 2 Fixtures

Located in `/home/nicola/dev/Semantic-mcp-search/tests/conftest.py`:

```python
# Sample code files
sample_python_file()  # Real Python file with classes/functions
sample_javascript_file()  # Real JavaScript file
temp_code_directory()  # Directory with sample project structure

# Vector store
chromadb_store()  # Persistent ChromaDB store for testing

# Embedding providers
c2llm_provider()  # Mock C2LLM provider (768-dim)
mock_embedding_provider()  # Generic mock embedding provider

# Merkle tree
merkle_tree()  # Pre-built Merkle tree with sample data

# Test data
sample_code_chunks()  # Sample chunk dictionaries
```

## CI/CD Integration

### GitHub Actions Example

```yaml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      - name: Install dependencies
        run: |
          pip install -r requirements-test.txt
      - name: Run integration tests
        run: |
          pytest tests/integration/ -v --cov=src/semantic_search
      - name: Upload coverage
        uses: codecov/codecov-action@v3
```

## Troubleshooting

### Common Issues

#### 1. Tree-sitter Import Errors

```
ImportError: tree-sitter is required
```

**Solution:**
```bash
pip install tree-sitter tree-sitter-languages
```

#### 2. ChromaDB Import Errors

```
ImportError: No module named 'chromadb'
```

**Solution:**
```bash
pip install chromadb
```

#### 3. Async Test Warnings

```
RuntimeWarning: coroutine 'func' was never awaited
```

**Solution:**
Ensure tests are marked with `@pytest.mark.asyncio` and `asyncio_mode=auto` is set in pytest.ini.

#### 4. Temporary File Cleanup

Tests may leave temporary files if interrupted. Clean up manually:

```bash
# Remove test fixtures
rm -rf tests/fixtures/

# Remove test artifacts
rm -rf .pytest_cache/
rm -rf htmlcov/
```

## Performance Thresholds

Current performance thresholds (can be adjusted in `pytest.ini`):

| Operation | Target |
|-----------|--------|
| Chunking (typical file) | <100ms |
| Embedding (50 texts) | <5s |
| Batch Add (100 embeddings) | <2s |
| Search (100 embeddings) | <500ms |
| End-to-End Pipeline | <1s |
| Merkle Tree Build | <50ms |

## Contributing Tests

When adding new tests:

1. **Follow naming convention**: `test_<functionality>_<scenario>`
2. **Use descriptive docstrings**: Include Given/When/Then structure
3. **Add appropriate markers**: `@pytest.mark.integration`, `@pytest.mark.chunking`, etc.
4. **Include edge cases**: Empty inputs, null values, concurrent access
5. **Add performance tests**: For critical paths
6. **Update this guide**: Document new tests

Example:

```python
@pytest.mark.integration
@pytest.mark.chunking
def test_chunk_rust_file(sample_rust_file: Path):
    """
    Test chunking a Rust file.

    Given:
        A Rust file with structs and impls
    When:
        Chunking the file
    Then:
        Should produce semantic chunks with correct metadata
    """
    from semantic_search.processing.chunker import TreeSitterChunker

    chunker = TreeSitterChunker()
    chunks = chunker.chunk_file(
        file_path=sample_rust_file,
        chunk_size=500,
        overlap=50
    )

    assert len(chunks) > 0
    for chunk in chunks:
        assert chunk.metadata.get("language") == "rust"
```

## Test Reports

### Generate Test Report

```bash
# Generate verbose test report
pytest tests/integration/ -v --tb=short > test_report.txt

# Generate JSON report
pytest tests/integration/ --json-report --json-report-file=test_report.json
```

### Coverage Badge

Generate coverage badge for README:

```bash
# Generate coverage badge
pytest tests/integration/ --cov=src/semantic_search --cov-report=term
```

## Continuous Improvement

### Coverage Goals

- **Current Target**: >80%
- **Stretch Goal**: >90%
- **Critical Paths**: 100%

### Test Maintenance

- Review and update tests monthly
- Remove obsolete tests
- Add tests for new features
- Update performance thresholds as needed
- Refactor duplicate test code

---

**Last Updated**: 2025-01-31
**Test Suite Version**: 1.0.0
**Total Tests**: 38
**Coverage Target**: >80%
