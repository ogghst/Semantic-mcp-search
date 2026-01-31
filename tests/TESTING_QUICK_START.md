# Workflow 2 Integration Tests - Quick Start

## Quick Reference

### Run All Tests
```bash
pytest tests/integration/test_indexing_integration.py -v
```

### Run with Coverage
```bash
pytest tests/integration/test_indexing_integration.py -v --cov=src/semantic_search --cov-report=html
```

### Run Specific Test Classes
```bash
# Merkle tree tests
pytest tests/integration/test_indexing_integration.py::TestMerkleTreeDiffDetection -v

# Chunking tests
pytest tests/integration/test_indexing_integration.py::TestCodeChunkingIntegration -v

# Vector store tests
pytest tests/integration/test_indexing_integration.py::TestVectorStoreOperations -v

# Embedding tests
pytest tests/integration/test_indexing_integration.py::TestEmbeddingGeneration -v

# Performance tests
pytest tests/integration/test_indexing_integration.py::TestPerformanceBenchmarks -v -m slow

# Edge case tests
pytest tests/integration/test_indexing_integration.py::TestEdgeCases -v
```

### Run by Markers
```bash
pytest tests/ -m integration -v           # All integration tests
pytest tests/ -m chunking -v              # Chunking tests only
pytest tests/ -m embedding -v             # Embedding tests only
pytest tests/ -m vector_store -v          # Vector store tests only
pytest tests/ -m "performance and slow" -v  # Performance tests only
```

## Test Statistics

- **Total Tests**: 38
- **Test Classes**: 6
- **Lines of Code**: 1,242
- **Coverage Target**: >80%

## Test Classes Overview

| Class | Tests | Focus |
|-------|-------|-------|
| TestMerkleTreeDiffDetection | 8 | Change detection |
| TestCodeChunkingIntegration | 5 | Code chunking |
| TestVectorStoreOperations | 10 | Vector store CRUD |
| TestEmbeddingGeneration | 6 | Embedding providers |
| TestPerformanceBenchmarks | 6 | Performance |
| TestEdgeCases | 4 | Error handling |

## Key Fixtures

```python
sample_python_file()      # Real Python file
sample_javascript_file()  # Real JavaScript file
chromadb_store()          # ChromaDB store
c2llm_provider()          # Mock C2LLM (768-dim)
merkle_tree()             # Pre-built tree
sample_code_chunks()      # Sample chunks
temp_code_directory()     # Sample project
```

## Performance Thresholds

| Operation | Target |
|-----------|--------|
| Chunking | <100ms |
| Embedding (50) | <5s |
| Batch Add (100) | <2s |
| Search | <500ms |
| End-to-End | <1s |
| Merkle Build | <50ms |

## Files

- **Tests**: `/home/nicola/dev/Semantic-mcp-search/tests/integration/test_indexing_integration.py`
- **Fixtures**: `/home/nicola/dev/Semantic-mcp-search/tests/conftest.py`
- **Guide**: `/home/nicola/dev/Semantic-mcp-search/tests/INTEGRATION_TEST_GUIDE.md`
- **Summary**: `/home/nicola/dev/Semantic-mcp-search/tests/WORKFLOW2_TEST_SUMMARY.md`

## Install Dependencies

```bash
pip install pytest pytest-asyncio pytest-cov pytest-timeout
pip install chromadb numpy tree-sitter
```

## View Coverage

```bash
# Generate HTML report
pytest tests/integration/test_indexing_integration.py --cov=src/semantic_search --cov-report=html

# Open in browser
open htmlcov/index.html  # macOS
xdg-open htmlcov/index.html  # Linux
```
