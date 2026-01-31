# PyPI Package Setup Summary

The `semantic-code-search` package has been successfully prepared for PyPI publication.

## Package Information

- **Name**: `semantic-code-search`
- **Version**: `0.1.0`
- **Author**: ogghst <nicola@ogghst.com>
- **License**: Apache-2.0
- **Python Version**: >=3.11
- **Repository**: https://github.com/ogghst/Semantic-mcp-search

## Files Created

### Build Scripts (in `/home/nicola/dev/Semantic-mcp-search/scripts/`)

1. **build.sh** - Main build script
   - Cleans previous builds
   - Runs tests
   - Builds sdist and wheel
   - Validates with twine

2. **test-publish.sh** - Publish to TestPyPI
   - Uses TEST_PYPI_API_TOKEN
   - Uploads to test.pypi.org
   - Provides installation test command

3. **publish.sh** - Publish to production PyPI
   - Uses PYPI_API_TOKEN
   - Double confirmation prompts
   - Optional git tag creation

4. **bump-version.sh** - Automated version bumping
   - Updates __init__.py
   - Updates pyproject.toml
   - Updates CHANGELOG.md
   - Provides next steps

### Documentation

1. **CHANGELOG.md** - Version history following Keep a Changelog format
2. **MANIFEST.in** - Package file inclusion/exclusion rules
3. **docs/packaging.md** - Comprehensive packaging guide (12KB)
4. **docs/RELEASE-CHECKLIST.md** - Step-by-step release checklist

### Configuration Updated

**pyproject.toml**:
- Author: ogghst <nicola@ogghst.com>
- License: Apache-2.0
- URLs updated to ogghst/Semantic-mcp-search
- Keywords expanded
- Entry point: `semantic-search`

## Quick Start

### 1. Make Scripts Executable

```bash
chmod +x /home/nicola/dev/Semantic-mcp-search/scripts/*.sh
```

### 2. Build the Package

```bash
cd /home/nicola/dev/Semantic-mcp-search
./scripts/build.sh
```

Expected output:
- Cleans previous builds
- Runs tests (if pytest.ini exists)
- Builds package
- Validates with twine
- Shows distribution files in `dist/`

### 3. Test Locally

```bash
# Create test environment
python3 -m venv .venv-test
source .venv-test/bin/activate

# Install the built package
pip install dist/*.whl

# Test CLI
semantic-search --help

# Test import
python3 -c "import semantic_search; print(semantic_search.__version__)"

# Cleanup
deactivate
rm -rf .venv-test
```

### 4. Test on TestPyPI

```bash
# Set your TestPyPI API token
export TEST_PYPI_API_TOKEN="pypi-..."

# Publish to TestPyPI
./scripts/test-publish.sh

# Install from TestPyPI and test
pip install --index-url https://test.pypi.org/simple/ \
    --extra-index-url https://pypi.org/simple \
    semantic-code-search

semantic-search --help
```

### 5. Publish to PyPI

```bash
# Set your PyPI API token
export PYPI_API_TOKEN="pypi-..."

# Publish to production PyPI
./scripts/publish.sh
```

The script will ask for confirmation twice before publishing.

## Setup Required

### Install Build Tools

```bash
python3 -m pip install --upgrade build twine
```

### PyPI Authentication

**Option 1: Environment Variables (Recommended)**

```bash
# TestPyPI
export TEST_PYPI_API_TOKEN="pypi-..."

# PyPI
export PYPI_API_TOKEN="pypi-..."
```

**Option 2: ~/.pypirc**

```bash
cat > ~/.pypirc << 'EOF'
[distutils]
index-servers =
    pypi
    testpypi

[testpypi]
username = __token__
password = pypi-...  # Your TestPyPI token

[pypi]
username = __token__
password = pypi-...  # Your PyPI token
EOF
```

### Create PyPI Tokens

1. **TestPyPI**: https://test.pypi.org/manage/account/token/
   - Scope: Entire account
   - Create token

2. **PyPI**: https://pypi.org/manage/account/token/
   - Scope: Project `semantic-code-search`
   - Create token

## Package Structure After Build

```
dist/
├── semantic_code_search-0.1.0.tar.gz       # Source distribution
└── semantic_code_search-0.1.0-py3-none-any.whl  # Wheel
```

## Version Management

### Single Source of Truth

Version is defined in: `src/semantic_search/__init__.py`

```python
__version__ = "0.1.0"
```

### Bump Version

```bash
./scripts/bump-version.sh
```

This will:
1. Prompt for new version (X.Y.Z)
2. Update `__init__.py`
3. Update `pyproject.toml`
4. Update `CHANGELOG.md`
5. Provide next steps

### Git Tagging

```bash
# After committing version bump
git tag -a v0.1.0 -m "Release v0.1.0"
git push origin v0.1.0
```

## Documentation

For detailed information:

- **Packaging Guide**: `/home/nicola/dev/Semantic-mcp-search/docs/packaging.md`
- **Release Checklist**: `/home/nicola/dev/Semantic-mcp-search/docs/RELEASE-CHECKLIST.md`
- **CHANGELOG**: `/home/nicola/dev/Semantic-mcp-search/CHANGELOG.md`

## Verification Checklist

Before publishing to PyPI:

- [ ] Build succeeds: `./scripts/build.sh`
- [ ] Tests pass: `pytest tests/`
- [ ] Code quality: `ruff check src/` && `mypy src/`
- [ ] Local install test: `pip install dist/*.whl`
- [ ] TestPyPI test: `./scripts/test-publish.sh`
- [ ] Install from TestPyPI works
- [ ] CHANGELOG.md updated
- [ ] Version bumped
- [ ] Git tag created
- [ ] Documentation current

## Troubleshooting

### Build Fails

```bash
# Check Python version (>=3.11)
python3 --version

# Install build tools
python3 -m pip install --upgrade build twine

# Clean and retry
rm -rf dist build *.egg-info
./scripts/build.sh
```

### Upload Fails

```bash
# Check package
twine check dist/*

# Verify token is set
echo $PYPI_API_TOKEN

# Check token scope (must be for semantic-code-search)
```

### Import Errors After Install

```bash
# Verify package contents
tar -tzf dist/semantic_code_search-0.1.0.tar.gz | grep __init__.py

# Check package structure
unzip -l dist/semantic_code_search-0.1.0-py3-none-any.whl
```

## Files Reference

| File | Purpose |
|------|---------|
| `scripts/build.sh` | Build package |
| `scripts/test-publish.sh` | Publish to TestPyPI |
| `scripts/publish.sh` | Publish to PyPI |
| `scripts/bump-version.sh` | Version bumping |
| `docs/packaging.md` | Full packaging guide |
| `docs/RELEASE-CHECKLIST.md` | Release checklist |
| `CHANGELOG.md` | Version history |
| `MANIFEST.in` | Package file rules |
| `pyproject.toml` | Package metadata |

## Next Steps

1. **Install build tools**: `python3 -m pip install --upgrade build twine`
2. **Make scripts executable**: `chmod +x scripts/*.sh`
3. **Build package**: `./scripts/build.sh`
4. **Test locally**: Create venv, install from dist/
5. **Test on TestPyPI**: `./scripts/test-publish.sh`
6. **When ready**: `./scripts/publish.sh`

## Support

For issues or questions:
- GitHub Issues: https://github.com/ogghst/Semantic-mcp-search/issues
- Email: nicola@ogghst.com

## Resources

- [PyPI Packaging Tutorial](https://packaging.python.org/tutorials/packaging-projects/)
- [Twine Documentation](https://twine.readthedocs.io/)
- [Semantic Versioning](https://semver.org/)
- [Keep a Changelog](https://keepachangelog.com/)
