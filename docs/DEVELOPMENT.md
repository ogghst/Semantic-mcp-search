# Development Tooling Guide

This document provides a comprehensive guide to the CI/CD pipeline and development tools configured for the Semantic MCP Search project.

## Quick Start

### Initial Setup

Run the automated setup script:

```bash
./scripts/setup.sh
```

This will:
- Check your Python version (requires 3.11+)
- Create a virtual environment
- Install all dependencies
- Set up pre-commit hooks
- Run initial quality checks

### Manual Setup

```bash
# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
make dev

# Install pre-commit hooks
make pre-commit-install
```

## Makefile Commands

The project includes a comprehensive Makefile for common development tasks:

### Installation

```bash
make install      # Install production dependencies
make dev          # Install development dependencies
```

### Code Quality

```bash
make lint         # Run Ruff linter
make format       # Format code with Ruff
make format-check # Check code formatting without modifying
make type-check   # Run MyPy type checker
make security     # Run Bandit security linter
```

### Testing

```bash
make test         # Run pytest tests
make test-cov     # Run tests with coverage report
```

### Combined Commands

```bash
make all          # Run lint + type-check + test
make ci           # Run full CI pipeline (format-check + lint + type-check + test + security)
```

### Utilities

```bash
make clean        # Remove build artifacts and cache files
make pre-commit-install   # Install pre-commit hooks
make pre-commit-run       # Run all pre-commit hooks manually
make help         # Show all available commands
```

## CI/CD Pipeline

The GitHub Actions workflow (`.github/workflows/ci.yml`) runs on every push and pull request to `main` and `develop` branches.

### Pipeline Jobs

#### 1. Lint (Ruff)
- Runs Ruff linter on Python 3.11 and 3.12
- Checks code style and potential issues
- Uses pip caching for faster builds

#### 2. Type Check (MyPy)
- Performs static type checking
- Catches type errors before runtime
- Supports both Python 3.11 and 3.12

#### 3. Test (Pytest)
- Runs the full test suite
- Generates coverage reports (XML and terminal)
- Uploads coverage to Codecov
- Tests on both Python 3.11 and 3.12

#### 4. Security (Bandit)
- Scans for security vulnerabilities
- Uses configuration from pyproject.toml
- Runs on both Python versions

#### 5. Format Check (Ruff Format)
- Verifies code formatting
- Ensures consistent code style
- Blocks PRs with formatting issues

### Matrix Testing

All jobs run on a Python version matrix:
- Python 3.11
- Python 3.12

This ensures compatibility across supported versions.

### Caching

The workflow uses GitHub Actions caching for:
- pip dependencies
- Faster build times
- Reduced network usage

## Pre-commit Hooks

Pre-commit hooks are configured in `.pre-commit-config.yaml`:

### Available Hooks

1. **Ruff Linter** - Fast Python linter
   - Auto-fixes issues where possible
   - Exits on error if fixes were needed

2. **Ruff Format** - Code formatter
   - Ensures consistent formatting
   - Runs automatically before commits

3. **MyPy** - Static type checker
   - Catches type errors
   - Uses type hints for better code quality

4. **Bandit** - Security linter
   - Finds common security issues
   - Uses configuration from pyproject.toml

5. **Pre-commit Hooks**
   - Trailing whitespace fixer
   - End-of-file fixer
   - YAML syntax checker
   - TOML syntax checker
   - Large file detector

### Using Pre-commit

```bash
# Install hooks
make pre-commit-install

# Run hooks manually on all files
make pre-commit-run

# Run hooks on specific files
pre-commit run --files src/semantic_code_search/file.py

# Skip hooks (not recommended)
git commit --no-verify -m "Message"
```

## Ruff Configuration

Ruff is configured via `.ruff.toml`:

### Key Settings

- **Line length**: 100 characters
- **Target version**: Python 3.11
- **Quote style**: Double quotes
- **Indent style**: Spaces

### Enabled Rules

- `E` - pycodestyle errors
- `W` - pycodestyle warnings
- `F` - Pyflakes
- `I` - isort (import sorting)
- `B` - flake8-bugbear
- `C4` - flake8-comprehensions
- `UP` - pyupgrade
- `ARG` - flake8-unused-arguments
- `SIM` - flake8-simplify
- `TCH` - flake8-type-checking
- `RUF` - Ruff-specific rules
- `PTH` - flake8-use-pathlib
- `PERF` - Perflint
- `LOG` - flake8-logging
- `G` - flake8-logging-format
- `ASYNC` - flake8-async
- `S` - flake8-bandit (security)

### Excluded Directories

- `docs/` - Documentation files
- `tests/fixtures/` - Test fixtures
- Standard build/cache directories

## MyPy Configuration

MyPy is configured for strict type checking:

### Settings

- **Python version**: 3.11
- **Mode**: Strict
- **Imports**: Checked (no missing imports allowed)
- **Definitions**: No untyped defs allowed
- **Generics**: No any generics allowed

### Overrides

Some third-party modules have missing imports ignored:
- `tree_sitter.*`
- `chromadb.*`

## Bandit Configuration

Bandit is configured for security scanning:

### Excluded Directories

- `tests/` - Test files
- `.venv/` - Virtual environment
- `venv/` - Virtual environment
- `docs/` - Documentation
- `tests/fixtures/` - Test fixtures

### Skipped Tests

- `B101` - Assert used (allowed in tests)

## Coverage Configuration

Coverage is configured in `pyproject.toml`:

### Settings

- **Branch coverage**: Enabled
- **Parallel execution**: Enabled
- **Source**: `src/semantic_code_search`
- **Omissions**: Tests and `__init__.py` files

### Report Formats

- Terminal (with missing lines)
- HTML (in `htmlcov/` directory)
- XML (for CI/CD integration)

### Excluded Lines

- `pragma: no cover`
- `__repr__` methods
- `raise AssertionError`
- `raise NotImplementedError`
- `if __name__ == .__main__.:`
- `if TYPE_CHECKING:`
- `@abstractmethod`

## Development Workflow

### Recommended Workflow

1. **Start development**
   ```bash
   source venv/bin/activate
   ```

2. **Create a feature branch**
   ```bash
   git checkout -b feature/your-feature
   ```

3. **Make changes**
   - Edit code
   - Run tests: `make test`
   - Format code: `make format`
   - Check linting: `make lint`

4. **Run quality checks**
   ```bash
   make all  # or `make ci` for full pipeline
   ```

5. **Commit**
   - Pre-commit hooks run automatically
   - Fix any issues they find
   - Commit again if needed

6. **Push and create PR**
   - CI/CD pipeline runs automatically
   - Fix any failures
   - Request review

### Quick Quality Check Cycle

```bash
# Format, lint, type-check, and test in one command
make ci

# Or run individually
make format && make lint && make type-check && make test
```

## Troubleshooting

### Pre-commit Issues

```bash
# Update pre-commit hooks
pre-commit autoupdate

# Clear pre-commit cache
pre-commit clean

# Reinstall hooks
pre-commit install --force
```

### Virtual Environment Issues

```bash
# Remove and recreate
rm -rf venv
python3 -m venv venv
source venv/bin/activate
make dev
```

### Import Errors

```bash
# Reinstall in editable mode
pip install -e ".[dev]"
```

### Cache Issues

```bash
# Clean all caches
make clean

# Remove ruff cache
rm -rf .ruff_cache

# Remove mypy cache
rm -rf .mypy_cache

# Remove pytest cache
rm -rf .pytest_cache
```

## Additional Resources

- [Ruff Documentation](https://docs.astral.sh/ruff/)
- [MyPy Documentation](https://mypy.readthedocs.io/)
- [Pytest Documentation](https://docs.pytest.org/)
- [Bandit Documentation](https://bandit.readthedocs.io/)
- [Pre-commit Documentation](https://pre-commit.com/)
- [GitHub Actions Documentation](https://docs.github.com/en/actions)

## Contributing

When contributing to this project:

1. Follow the development workflow above
2. Ensure all CI/CD checks pass
3. Write tests for new features
4. Update documentation as needed
5. Keep code coverage high
6. Follow the existing code style
7. Write descriptive commit messages

Your PR will be automatically checked by the CI/CD pipeline. If any checks fail, fix the issues and push again.
