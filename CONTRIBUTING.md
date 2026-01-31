# Contributing to Semantic MCP Search

Thank you for your interest in contributing to the Semantic Codebase Search MCP Server! This document provides guidelines and instructions for contributing.

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Code Style Guidelines](#code-style-guidelines)
- [Testing Guidelines](#testing-guidelines)
- [Pull Request Process](#pull-request-process)
- [Release Process](#release-process)

---

## Code of Conduct

### Our Pledge

We are committed to making participation in this project a harassment-free experience for everyone, regardless of level of experience, gender, gender identity and expression, sexual orientation, disability, personal appearance, body size, race, ethnicity, age, religion, or nationality.

### Our Standards

**Positive Behavior**:
- Using welcoming and inclusive language
- Being respectful of differing viewpoints and experiences
- Gracefully accepting constructive criticism
- Focusing on what is best for the community
- Showing empathy towards other community members

**Unacceptable Behavior**:
- Harassment, trolling, or derogatory comments
- Personal or political attacks
- Public or private harassment
- Publishing others' private information
- Any other conduct which could reasonably be considered inappropriate

### Reporting Issues

If you experience or witness unacceptable behavior, please contact the project maintainers at [your-email@example.com].

---

## Getting Started

### Ways to Contribute

There are many ways to contribute:

1. **Report Bugs**: Create detailed bug reports
2. **Suggest Features**: Propose new features or enhancements
3. **Write Code**: Submit pull requests with bug fixes or new features
4. **Improve Documentation**: Help make docs clearer and more comprehensive
5. **Review Pull Requests**: Provide feedback on others' contributions
6. **Answer Questions**: Help other users in issues and discussions

### What to Work On

Check out our [Good First Issues](https://github.com/yourusername/semantic-mcp-search/labels/good%20first%20issue) for beginner-friendly tasks.

For more experienced contributors, look at [Enhancement Requests](https://github.com/yourusername/semantic-mcp-search/labels/enhancement) and [Bug Reports](https://github.com/yourusername/semantic-mcp-search/labels/bug).

---

## Development Setup

### Prerequisites

- Python 3.11 or higher
- Git
- Make (optional, for using Makefile commands)
- Docker (optional, for containerized development)

### Fork and Clone

1. Fork the repository on GitHub
2. Clone your fork:

```bash
git clone https://github.com/yourusername/semantic-mcp-search.git
cd semantic-mcp-search
```

3. Add the upstream remote:

```bash
git remote add upstream https://github.com/original-owner/semantic-mcp-search.git
```

### Create Virtual Environment

```bash
# Create virtual environment
python -m venv .venv

# Activate on Linux/Mac
source .venv/bin/activate

# Activate on Windows
.venv\Scripts\activate
```

### Install Dependencies

```bash
# Install with development dependencies
pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install
```

### Verify Installation

```bash
# Run tests
pytest

# Run linting
ruff check src/ tests/

# Run type checking
mypy src/
```

---

## Code Style Guidelines

We follow strict code quality standards to maintain consistency and reliability.

### Python Code Style

We use:
- **PEP 8** style guide (enforced by Ruff)
- **Type hints** on all functions (enforced by MyPy)
- **Docstrings** on all public modules, classes, and functions (Google style)

#### Ruff Configuration

```toml
# .ruff.toml
line-length = 100
target-version = "py311"

select = [
    "E",   # pycodestyle errors
    "W",   # pycodestyle warnings
    "F",   # pyflakes
    "I",   # isort
    "B",   # flake8-bugbear
    "C4",  # flake8-comprehensions
    "UP",  # pyupgrade
]
```

#### Formatting Code

```bash
# Format code with ruff
ruff format src/ tests/

# Check formatting without modifying
ruff format --check src/ tests/
```

### Type Hints

All functions must have type hints:

```python
from typing import List, Dict, Any, Optional

async def search(
    query: str,
    filters: Optional[Dict[str, Any]] = None,
    limit: int = 10
) -> List[SearchResult]:
    """
    Perform semantic search.

    Args:
        query: Search query string
        filters: Optional metadata filters
        limit: Maximum number of results

    Returns:
        List of search results sorted by relevance
    """
    pass
```

### Docstrings

Use Google-style docstrings:

```python
def function_name(param1: str, param2: int) -> bool:
    """
    Brief description of function.

    Longer description if needed. Can span multiple lines.

    Args:
        param1: Description of param1
        param2: Description of param2

    Returns:
        Description of return value

    Raises:
        ValueError: If param1 is invalid
        TypeError: If param2 is not an int

    Example:
        >>> result = function_name("test", 42)
        True
    """
    pass
```

### Naming Conventions

| Type | Convention | Example |
|------|------------|---------|
| Variables | snake_case | `search_results` |
| Functions | snake_case | `get_embeddings()` |
| Classes | PascalCase | `VectorStore` |
| Constants | UPPER_SNAKE_CASE | `MAX_CACHE_SIZE` |
| Private | _leading_underscore | `_internal_method()` |

### Import Order

```python
# 1. Standard library imports
import asyncio
from pathlib import Path
from typing import List, Dict, Any

# 2. Third-party imports
from pydantic import BaseModel, Field
from mcp.types import Tool

# 3. Local imports
from .config import Settings
from .storage.base import VectorStore
```

### Error Handling

```python
# Always use specific exceptions
try:
    result = await vector_store.search(embedding)
except VectorStoreError as e:
    logger.error(f"Vector store error: {e}")
    raise SearchError("Failed to perform search") from e
```

### Async/Await Guidelines

- Always use `async`/`await` for I/O operations
- Use `asyncio.gather()` for parallel operations
- Handle `asyncio.CancelledError` appropriately

```python
async def batch_search(queries: List[str]) -> Dict[str, List[SearchResult]]:
    """Search multiple queries in parallel."""
    tasks = [self.search(q) for q in queries]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    return {
        q: r for q, r in zip(queries, results)
        if not isinstance(r, Exception)
    }
```

---

## Testing Guidelines

We maintain high test coverage (>80%) for critical paths.

### Test Structure

```
tests/
├── unit/              # Unit tests (fast, isolated)
│   ├── test_config.py
│   ├── test_searcher.py
│   └── test_chunker.py
├── integration/       # Integration tests (slower, broader)
│   ├── test_mcp_server.py
│   └── test_indexing.py
└── conftest.py        # Shared fixtures
```

### Writing Tests

Use pytest with async support:

```python
import pytest
from semantic_search.searcher import SearchPipeline

@pytest.mark.asyncio
async def test_search_returns_results():
    """Test that search returns results."""
    pipeline = SearchPipeline(mock_embedder, mock_store)

    results = await pipeline.search("test query")

    assert len(results) > 0
    assert results[0].score > 0.7
```

### Test Fixtures

```python
# conftest.py
import pytest
from semantic_search.config import Settings

@pytest.fixture
def settings():
    """Provide test settings."""
    return Settings(
        vectorstore_path=":memory:",
        embeddings_provider="mock"
    )

@pytest.fixture
async def vector_store(settings):
    """Provide initialized vector store."""
    store = ChromaDBVectorStore(settings)
    yield store
    await store.clear()
```

### Test Markers

```python
# Unit test (fast, isolated)
@pytest.mark.unit
def test_config_validation():
    pass

# Integration test (slower)
@pytest.mark.integration
async def test_full_search_pipeline():
    pass

# Slow test (network I/O, large files)
@pytest.mark.slow
async def test_real_embedding_generation():
    pass
```

### Running Tests

```bash
# Run all tests
pytest

# Run only unit tests
pytest -m unit

# Skip slow tests
pytest -m "not slow"

# Run with coverage
pytest --cov=src/semantic_code_search --cov-report=html

# Run specific test file
pytest tests/test_searcher.py

# Run specific test
pytest tests/test_searcher.py::test_search_returns_results

# Run with verbose output
pytest -v
```

### Coverage Requirements

- **Overall coverage**: >80%
- **Critical paths**: >90% (search, indexing, embeddings)
- **New features**: Must have tests before merge

### Test Best Practices

1. **Arrange-Act-Assert** pattern:
```python
def test_something():
    # Arrange
    input_data = create_test_data()

    # Act
    result = function_under_test(input_data)

    # Assert
    assert result == expected_output
```

2. Use descriptive test names:
```python
# Good
def test_search_with_invalid_query_raises_value_error():
    pass

# Bad
def test_search_bad():
    pass
```

3. Mock external dependencies:
```python
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_search_with_mocked_embeddings():
    with patch('semantic_search.embeddings.openai.OpenAIEmbeddingGenerator.embed_batch') as mock:
        mock.return_value = [[0.1, 0.2, 0.3]]
        # test logic...
```

---

## Pull Request Process

### Before You Start

1. Check [existing issues](https://github.com/yourusername/semantic-mcp-search/issues) for related work
2. Comment on the issue to indicate you're working on it
3. Discuss significant changes in an issue or discussion first

### Creating a Branch

```bash
# Update main
git checkout main
git pull upstream main

# Create feature branch
git checkout -b feature/your-feature-name
# or
git checkout -b fix/your-bug-fix
```

Branch naming:
- `feature/` - New features
- `fix/` - Bug fixes
- `docs/` - Documentation changes
- `refactor/` - Refactoring
- `test/` - Test improvements
- `perf/` - Performance improvements

### Making Changes

1. Write clean, well-documented code
2. Add/update tests for your changes
3. Update relevant documentation
4. Run all tests and ensure they pass

```bash
# Format code
ruff format src/ tests/

# Lint code
ruff check src/ tests/

# Run tests
pytest -m "not slow"

# Type check
mypy src/
```

### Commit Messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>[optional scope]: <description>

[optional body]

[optional footer]
```

Types:
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes (formatting, etc.)
- `refactor`: Code refactoring
- `test`: Test additions/changes
- `chore`: Build/process changes
- `perf`: Performance improvements

Examples:

```
feat(searcher): add query expansion for better recall

Implement synonym-based query expansion to improve search recall
by automatically searching with related terms.

Closes #123
```

```
fix(chunker): handle empty files gracefully

Empty files were causing IndexError during chunking. Now returns
empty list instead of crashing.

Fixes #456
```

### Pushing Changes

```bash
# Push to your fork
git push origin feature/your-feature-name
```

### Creating Pull Request

1. Go to the repository on GitHub
2. Click "New Pull Request"
3. Select your branch
4. Fill out the PR template:

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Testing
- [ ] Unit tests added/updated
- [ ] Integration tests added/updated
- [ ] All tests pass locally

## Checklist
- [ ] Code follows style guidelines
- [ ] Self-review completed
- [ ] Comments added to complex code
- [ ] Documentation updated
- [ ] No new warnings generated
- [ ] Changes have been rebased onto main

## Related Issues
Fixes #123
Related to #456
```

### Review Process

1. **Automated Checks**: CI will run tests, linting, and type checking
2. **Code Review**: Maintainers will review your code
3. **Address Feedback**: Make requested changes
4. **Approval**: Once approved, the PR will be merged

### What Makes a Good PR?

- **Clear Purpose**: Single, focused change
- **Well-Tested**: Comprehensive tests included
- **Documented**: Docstrings and comments added
- **Clean Code**: Follows style guidelines
- **No Regressions**: All tests pass
- **Backward Compatible**: Unless it's a major version bump

---

## Release Process

### Versioning

We follow [Semantic Versioning](https://semver.org/):

- **MAJOR**: Incompatible API changes
- **MINOR**: New functionality (backwards compatible)
- **PATCH**: Bug fixes (backwards compatible)

### Creating a Release

1. Update version in `pyproject.toml`:

```toml
[project]
version = "0.2.0"  # Update this
```

2. Update `CHANGELOG.md`:

```markdown
## [0.2.0] - 2024-01-15

### Added
- Query expansion feature
- Support for Go language

### Fixed
- Memory leak in file watcher

### Changed
- Improved search performance by 30%
```

3. Commit changes:

```bash
git add pyproject.toml CHANGELOG.md
git commit -m "chore: release v0.2.0"
```

4. Create git tag:

```bash
git tag -a v0.2.0 -m "Release v0.2.0"
git push upstream v0.2.0
```

5. Create GitHub Release:
   - Go to "Releases" on GitHub
   - "Draft a new release"
   - Tag: `v0.2.0`
   - Title: `v0.2.0`
   - Description: Copy from CHANGELOG
   - Publish release

6. Publish to PyPI (for maintainers):

```bash
# Build
python -m build

# Check
twine check dist/*

# Upload to TestPyPI first
twine upload --repository testpypi dist/*

# Test install from TestPyPI
pip install --index-url https://test.pypi.org/simple/ semantic-code-search

# Upload to PyPI
twine upload dist/*
```

---

## Additional Resources

### Documentation

- [API Reference](./docs/api.md)
- [User Guide](./docs/user-guide.md)
- [Architecture](./ARCHITECTURE.md)
- [OpenAPI Spec](./docs/openapi.yaml)

### Tools Used

- **Testing**: [pytest](https://docs.pytest.org/)
- **Linting**: [ruff](https://docs.astral.sh/ruff/)
- **Type Checking**: [mypy](https://mypy.readthedocs.io/)
- **Pre-commit**: [pre-commit](https://pre-commit.com/)
- **Documentation**: [mkdocs](https://www.mkdocs.org/)

### Getting Help

- **GitHub Issues**: For bug reports and feature requests
- **GitHub Discussions**: For questions and ideas
- **Discord/Slack**: For real-time chat (if available)

---

## Recognition

Contributors will be recognized in:
- `CONTRIBUTORS.md` file
- Release notes
- Project documentation

Thank you for contributing to Semantic MCP Search!
