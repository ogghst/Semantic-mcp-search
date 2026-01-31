# Packaging Guide: semantic-code-search

This guide covers the complete workflow for building, testing, and publishing the `semantic-code-search` package to PyPI.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Project Structure](#project-structure)
3. [Version Management](#version-management)
4. [Building the Package](#building-the-package)
5. [Testing the Package](#testing-the-package)
6. [Publishing to TestPyPI](#publishing-to-testpypi)
7. [Publishing to PyPI](#publishing-to-pypi)
8. [Post-Release Tasks](#post-release-tasks)

## Prerequisites

### Required Tools

```bash
# Install build tools
python -m pip install --upgrade build twine

# Install development dependencies (optional but recommended)
python -m pip install --upgrade ".[dev]"
```

### PyPI Account Setup

1. Create an account at https://test.pypi.org/account/register/ (for testing)
2. Create an account at https://pypi.org/account/register/ (for production)
3. Enable 2FA (Two-Factor Authentication) on both accounts
4. Create API tokens:
   - For TestPyPI: Project-scoped token for `semantic-code-search`
   - For PyPI: Project-scoped token for `semantic-code-search`

### Authentication Methods

You can authenticate with PyPI using either:

**Option 1: Environment Variables (Recommended)**

```bash
# TestPyPI token
export TEST_PYPI_API_TOKEN="pypi-..." # Your TestPyPI token

# PyPI token
export PYPI_API_TOKEN="pypi-..." # Your PyPI token
```

**Option 2: ~/.pypirc Configuration**

Create `~/.pypirc`:

```ini
[distutils]
index-servers =
    pypi
    testpypi

[testpypi]
username = __token__
password = pypi-... # Your TestPyPI token

[pypi]
username = __token__
password = pypi-... # Your PyPI token
```

## Project Structure

```
semantic-mcp-search/
├── src/
│   └── semantic_search/           # Main package
│       ├── __init__.py            # Contains __version__
│       ├── cli.py                 # CLI entry point
│       ├── config.py              # Configuration
│       └── ...
├── tests/                         # Test suite
├── docs/                          # Documentation
├── scripts/                       # Build and publish scripts
│   ├── build.sh                   # Build package
│   ├── test-publish.sh            # Publish to TestPyPI
│   └── publish.sh                 # Publish to PyPI
├── CHANGELOG.md                   # Version history
├── LICENSE                        # Apache-2.0
├── MANIFEST.in                    # Additional files to include
├── pyproject.toml                 # Package metadata
└── README.md                      # Package documentation
```

## Version Management

### Single Source of Truth

The version is defined in ONE place: `/home/nicola/dev/Semantic-mcp-search/src/semantic_search/__init__.py`

```python
__version__ = "0.1.0"
```

The `pyproject.toml` reads this version dynamically (in future versions).

### Semantic Versioning

We follow [Semantic Versioning 2.0.0](https://semver.org/):

- **MAJOR**: Incompatible API changes
- **MINOR**: Backwards-compatible functionality additions
- **PATCH**: Backwards-compatible bug fixes

### Version Bump Workflow

1. Update `__version__` in `src/semantic_search/__init__.py`
2. Update `version` in `pyproject.toml` (currently manual)
3. Add entry to `CHANGELOG.md`
4. Commit changes: `git commit -m "Bump version to X.Y.Z"`
5. Create git tag: `git tag -a vX.Y.Z -m "Release X.Y.Z"`

### Update CHANGELOG.md

For each release, update `CHANGELOG.md`:

```markdown
## [X.Y.Z] - YYYY-MM-DD

### Added
- New feature 1
- New feature 2

### Changed
- Modified existing feature

### Fixed
- Bug fix 1
- Bug fix 2

### Removed
- Deprecated feature
```

## Building the Package

### Quick Build

```bash
# Use the build script
./scripts/build.sh
```

This will:
1. Clean previous builds (`dist/`, `build/`, `*.egg-info`)
2. Run tests (if `pytest.ini` exists)
3. Build source distribution (`sdist`) and wheel (`whl`)
4. Validate package with `twine check`

### Manual Build

```bash
# Clean previous builds
rm -rf dist/ build/ *.egg-info

# Build both sdist and wheel
python -m build

# Verify the package
twine check dist/*
```

### Build Artifacts

After building, you'll find:

```
dist/
├── semantic_code_search-0.1.0.tar.gz       # Source distribution
└── semantic_code_search-0.1.0-py3-none-any.whl  # Wheel
```

### Build Verification

```bash
# Check package metadata
twine check dist/*

# Expected output:
# Checking dist/semantic_code_search-0.1.0.tar.gz: PASSED
# Checking dist/semantic_code_search-0.1.0-py3-none-any.whl: PASSED
```

## Testing the Package

### Local Installation Test

```bash
# Create test virtual environment
python -m venv .venv-test
source .venv-test/bin/activate  # On Windows: .venv-test\Scripts\activate

# Install the built package
pip install dist/*.whl

# Test CLI
semantic-search --help

# Test import
python -c "import semantic_search; print(semantic_search.__version__)"

# Deactivate and cleanup
deactivate
rm -rf .venv-test
```

### TestPyPI Installation

After publishing to TestPyPI (see below):

```bash
# Install from TestPyPI
pip install --index-url https://test.pypi.org/simple/ \
    --extra-index-url https://pypi.org/simple \
    semantic-code-search

# Test installation
semantic-search --help
```

## Publishing to TestPyPI

TestPyPI is a separate instance of PyPI for testing.

### Automated Publishing (Recommended)

```bash
# Ensure TEST_PYPI_API_TOKEN is set
export TEST_PYPI_API_TOKEN="pypi-..."

# Run the test publish script
./scripts/test-publish.sh
```

### Manual Publishing

```bash
# Build the package first
./scripts/build.sh

# Upload to TestPyPI
twine upload --repository testpypi dist/*
```

### Verify TestPyPI Publication

1. Check package page: https://test.pypi.org/project/semantic-code-search/
2. Install from TestPyPI:
   ```bash
   pip install --index-url https://test.pypi.org/simple/ \
       --extra-index-url https://pypi.org/simple \
       semantic-code-search
   ```
3. Test the installation

## Publishing to PyPI

### Pre-Release Checklist

- [ ] Version number updated in `__init__.py` and `pyproject.toml`
- [ ] CHANGELOG.md updated with release notes
- [ ] All tests passing (`pytest`)
- [ ] Code quality checks passing (`ruff check`, `mypy`)
- [ ] Documentation updated
- [ ] Package builds successfully (`./scripts/build.sh`)
- [ ] Tested on TestPyPI
- [ ] Git commit created with version bump
- [ ] Git tag created (e.g., `git tag -a v0.1.0 -m "Release v0.1.0"`)

### Automated Publishing (Recommended)

```bash
# Ensure PYPI_API_TOKEN is set
export PYPI_API_TOKEN="pypi-..."

# Run the publish script
./scripts/publish.sh
```

The script will:
1. Ask for confirmation twice
2. Build the package
3. Upload to PyPI
4. Optionally create a git tag

### Manual Publishing

```bash
# Build the package
./scripts/build.sh

# Upload to PyPI
twine upload dist/*
```

### Verify PyPI Publication

1. Check package page: https://pypi.org/project/semantic-code-search/
2. Install from PyPI:
   ```bash
   pip install semantic-code-search
   ```
3. Test the installation
4. Update GitHub releases page

## Post-Release Tasks

### Git Operations

```bash
# Push the tag to GitHub
git push origin v0.1.0

# Create GitHub Release
# Go to: https://github.com/ogghst/Semantic-mcp-search/releases/new
# - Tag: Select v0.1.0
# - Title: Release v0.1.0
# - Description: Copy from CHANGELOG.md
```

### Update Documentation

- Update README.md if needed
- Update ARCHITECTURE.md if needed
- Add any new examples or tutorials

### Announce Release

Consider announcing the release:
- GitHub Release Notes
- Project blog or website
- Social media (Twitter, Mastodon, etc.)
- Relevant communities (Reddit, Discord, etc.)

## Troubleshooting

### Build Issues

**Error: `ModuleNotFoundError`**

```bash
# Ensure all dependencies are installed
pip install -e ".[dev]"
```

**Error: `twine check` fails**

- Check package metadata in `pyproject.toml`
- Ensure README.md exists and is properly formatted
- Verify license information

### Publish Issues

**Error: `403 Forbidden`**

- Check API token is valid
- Ensure token has project-scoped permissions
- Verify you're publishing to the correct repository

**Error: `File already exists`**

- Version number already exists on PyPI
- Bump version and rebuild

**Error: `Invalid distribution file`**

- Run `twine check dist/*` to identify issues
- Check package structure and metadata

### Testing Issues

**Import Error After Installation**

```bash
# Verify package structure
python -m pip show semantic-code-search

# Check if package is installed
pip list | grep semantic-code-search
```

## Package Metadata

### Current Configuration

```toml
[project]
name = "semantic-code-search"
version = "0.1.0"
description = "Semantic code search MCP server with tree-sitter parsing and vector embeddings"
readme = "README.md"
requires-python = ">=3.11"
license = { text = "Apache-2.0" }
authors = [
    { name = "ogghst", email = "nicola@ogghst.com" }
]
keywords = ["mcp", "semantic-search", "code-search", "vector-embeddings", "tree-sitter", "chromadb", "ast-parsing"]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Intended Audience :: Developers",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
    "Topic :: Software Development :: Libraries :: Python Modules",
    "Topic :: Text Processing :: Indexing",
]

[project.urls]
Homepage = "https://github.com/ogghst/Semantic-mcp-search"
Documentation = "https://github.com/ogghst/Semantic-mcp-search#readme"
Repository = "https://github.com/ogghst/Semantic-mcp-search.git"
Issues = "https://github.com/ogghst/Semantic-mcp-search/issues"

[project.scripts]
semantic-search = "semantic_search.cli:app"
```

### Dependencies

**Core Dependencies:**
- `mcp` - Model Context Protocol
- `fastapi` - Async web framework
- `uvicorn[standard]` - ASGI server
- `pydantic>=2.0.0` - Data validation
- `pydantic-settings` - Settings management
- `chromadb` - Vector database
- `c2llm` - Language model client
- `tree-sitter` - Parser generator
- `tree-sitter-python` - Python grammar
- `tree-sitter-javascript` - JavaScript grammar
- `tree-sitter-typescript` - TypeScript grammar
- `aiofiles` - Async file operations
- `click` - Command interface
- `typer` - CLI builder

**Optional Dependencies:**
- `openai>=1.0.0` - OpenAI API client

## Quick Reference

### Common Commands

```bash
# Build package
./scripts/build.sh

# Test build locally
pip install dist/*.whl

# Publish to TestPyPI
./scripts/test-publish.sh

# Publish to PyPI
./scripts/publish.sh

# Verify on TestPyPI
pip install --index-url https://test.pypi.org/simple/ \
    --extra-index-url https://pypi.org/simple \
    semantic-code-search

# Verify on PyPI
pip install semantic-code-search
```

## Resources

- [PyPI Packaging Tutorial](https://packaging.python.org/tutorials/packaging-projects/)
- [Twine Documentation](https://twine.readthedocs.io/)
- [TestPyPI](https://test.pypi.org/)
- [PyPI](https://pypi.org/)
- [Semantic Versioning](https://semver.org/)
- [Keep a Changelog](https://keepachangelog.com/)

## Support

For issues or questions about packaging:

1. Check this guide first
2. Review [PyPI documentation](https://pypi.org/help/)
3. Open an issue: https://github.com/ogghst/Semantic-mcp-search/issues
