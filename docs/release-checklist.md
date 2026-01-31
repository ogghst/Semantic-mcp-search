# Release Checklist v0.1.0

This checklist guides you through releasing version 0.1.0 of Semantic Code Search MCP Server.

## Pre-Release Checklist

### 1. Code Quality
- [ ] All tests passing: `pytest tests/ -v`
- [ ] Test coverage >80%: `pytest --cov=src/semantic_code_search --cov-report=html`
- [ ] No linting errors: `ruff check src/ tests/`
- [ ] No type errors: `mypy src/`
- [ ] No security issues: `bandit -r src/`
- [ ] All examples run successfully: `python examples/basic_usage.py`

### 2. Documentation
- [ ] README.md is up-to-date
  - [ ] Installation instructions
  - [ ] Quick start guide
  - [ ] Configuration options
  - [ ] MCP integration instructions
- [ ] ARCHITECTURE.md is complete
- [ ] CHANGELOG.md updated for v0.1.0
  - [ ] All features listed
  - [ ] Breaking changes noted (if any)
  - [ ] Migration guide included (if needed)
- [ ] Examples are runnable and documented
  - [ ] examples/basic_usage.py
  - [ ] examples/indexing.py
  - [ ] examples/custom_embeddings.py
  - [ ] examples/advanced_search.py
  - [ ] examples/mcp_client.py
- [ ] API documentation is accurate
- [ ] Inline code comments are clear

### 3. Versioning
- [ ] Version bumped to 0.1.0 in:
  - [ ] pyproject.toml
  - [ ] src/semantic_search/__init__.py
  - [ ] README.md (quick reference)
- [ ] Version tag in Git: `git tag -a v0.1.0 -m "Release v0.1.0"`

### 4. Dependencies
- [ ] All dependencies pinned in pyproject.toml
- [ ] No security vulnerabilities in dependencies: `pip-audit`
- [ ] Tested with Python 3.11, 3.12, 3.13
- [ ] Optional dependencies documented (OpenAI, dev tools)

### 5. Configuration
- [ ] Default configuration tested
- [ ] Environment variables documented
- [ ] .env.example provided
- [ ] Configuration validation works

## Build Process

### 6. Build Package
```bash
# Clean previous builds
rm -rf dist/ build/ *.egg-info

# Build wheel and source distribution
python -m build

# Verify build files
ls -lh dist/
# Expected: semantic_code_search-0.1.0-py3-none-any.whl
#          semantic-code-search-0.1.0.tar.gz
```

- [ ] Wheel built successfully
- [ ] Source distribution built successfully
- [ ] Build size is reasonable (<50MB)

### 7. Test Package Installation
```bash
# Create fresh virtual environment
python -m venv /tmp/test_env
source /tmp/test_env/bin/activate

# Install from built wheel
pip install dist/semantic_code_search-0.1.0-py3-none-any.whl

# Test basic import
python -c "import semantic_search; print(semantic_search.__version__)"

# Test CLI
semantic-search --help

# Test basic functionality
python examples/basic_usage.py
```

- [ ] Installs without errors
- [ ] Version is correct (0.1.0)
- [ ] CLI command works
- [ ] Basic example runs successfully

### 8. Test in Clean Environment
```bash
# Test on different Python versions
python3.11 -m venv /tmp/env311 && source /tmp/env311/bin/activate && pip install dist/*.whl
python3.12 -m venv /tmp/env312 && source /tmp/env312/bin/activate && pip install dist/*.whl
python3.13 -m venv /tmp/env313 && source /tmp/env313/bin/activate && pip install dist/*.whl
```

- [ ] Works on Python 3.11
- [ ] Works on Python 3.12
- [ ] Works on Python 3.13

## Git & GitHub

### 9. Git Preparation
```bash
# Create release branch
git checkout -b release/v0.1.0

# Commit version bump
git add pyproject.toml src/semantic_search/__init__.py CHANGELOG.md
git commit -m "chore: bump version to 0.1.0"

# Merge to main
git checkout main
git merge release/v0.1.0

# Create annotated tag
git tag -a v0.1.0 -m "Release v0.1.0: Initial release

Features:
- Semantic code search with embeddings
- Tree-sitter AST-aware chunking
- Merkle tree incremental indexing
- MCP server integration
- Pluggable embedding providers (C2LLM, OpenAI, HF)
- ChromaDB vector storage
- CLI and configuration support
"

# Push to remote
git push origin main
git push origin v0.1.0
```

- [ ] Release branch created
- [ ] Version committed
- [ ] Merged to main
- [ ] Tag created and pushed

## Publishing

### 10. PyPI Publishing (TestPyPI First)
```bash
# Install twine
pip install twine

# Upload to TestPyPI
python -m twine upload --repository testpypi dist/*

# Test installation from TestPyPI
pip install --index-url https://test.pypi.org/simple/ semantic-code-search

# If successful, upload to PyPI
python -m twine upload dist/*
```

- [ ] Uploaded to TestPyPI
- [ ] Installation from TestPyPI works
- [ ] Uploaded to production PyPI
- [ ] Package appears on https://pypi.org/project/semantic-code-search/

### 11. Verify PyPI Package
```bash
# Install from PyPI in fresh environment
python -m venv /tmp/pypi_test
source /tmp/pypi_test/bin/activate
pip install semantic-code-search

# Verify
python -c "import semantic_search; print(semantic_search.__version__)"
# Should print: 0.1.0

# Test MCP server
semantic-search --help
```

- [ ] Installs from PyPI
- [ ] Version is correct
- [ ] All features work

## GitHub Release

### 12. Create GitHub Release
1. Go to: https://github.com/yourusername/semantic-mcp-search/releases/new
2. Tag: Select `v0.1.0`
3. Title: `Release v0.1.0`
4. Description:

```markdown
## Release v0.1.0 - Initial Semantic Code Search Server

This is the initial release of Semantic Code Search MCP Server!

### Highlights

- **Semantic Search**: Find code using natural language queries
- **Intelligent Indexing**: Tree-sitter AST parsing + Merkle tree incremental updates
- **Local-First**: Privacy-focused with offline C2LLM embeddings
- **MCP Integration**: Works seamlessly with Claude Desktop
- **Flexible**: Pluggable embeddings and vector stores

### Installation

```bash
pip install semantic-code-search
```

### Quick Start

```bash
# Start MCP server
semantic-search --codebase-path /path/to/code

# Configure Claude Desktop
# Add to ~/.config/Claude/claude_desktop_config.json:
{
  "mcpServers": {
    "semantic-search": {
      "command": "semantic-search",
      "args": ["--codebase-path", "/path/to/code"]
    }
  }
}
```

### What's New

See [CHANGELOG.md](https://github.com/yourusername/semantic-mcp-search/blob/main/CHANGELOG.md) for full details.

### Documentation

- [README](https://github.com/yourusername/semantic-mcp-search#readme)
- [Architecture](https://github.com/yourusername/semantic-mcp-search/blob/main/ARCHITECTURE.md)
- [Examples](https://github.com/yourusername/semantic-mcp-search/tree/main/examples)

### Support

- Report bugs: [Issues](https://github.com/yourusername/semantic-mcp-search/issues)
- Discussions: [GitHub Discussions](https://github.com/yourusername/semantic-mcp-search/discussions)
```

- [ ] GitHub release created
- [ ] Release notes are clear and comprehensive
- [ ] Links to documentation work
- [ ] Attachments (if any): wheel, sdist

## Post-Release

### 13. Announcements
- [ ] Tweet about release
- [ ] Post in relevant communities (r/Python, MCP community, etc.)
- [ ] Update website/blog if applicable
- [ ] Notify stakeholders/maintainers

### 14. Monitoring
- [ ] Monitor PyPI downloads
- [ ] Watch GitHub issues for bug reports
- [ ] Check for installation issues
- [ ] Respond to questions and feedback

### 15. Documentation Updates
- [ ] Update any version-specific references
- [ ] Update installation counts/badges
- [ ] Add "Released on January 31, 2025" to README

### 16. Next Version Planning
- [ ] Create milestone for v0.2.0
- [ ] Move unfinished features to v0.2.0 milestone
- [ ] Document known issues
- [ ] Start feature planning for next release

## Validation Checklist

### Final Validation
- [ ] Can install from PyPI: `pip install semantic-code-search`
- [ ] Can run basic example: `python examples/basic_usage.py`
- [ ] MCP server starts: `semantic-search`
- [ ] Works with Claude Desktop
- [ ] All documentation links work
- [ ] CHANGELOG is accurate
- [ ] Version numbers are consistent
- [ ] GitHub release is published
- [ ] PyPI package is live

## Success Criteria

Release is successful when:
- All checked items above are complete
- At least 5 successful test installations
- No critical bugs reported within 24 hours
- Documentation is clear and comprehensive

## Rollback Plan

If critical issues found:
1. Yank PyPI release: `python -m twine yank semantic-code-search 0.1.0`
2. Create hotfix version 0.1.1
3. Document issue and fix
4. Re-release after fixes validated

---

## Quick Reference Commands

```bash
# Testing
pytest tests/ -v --cov=src/semantic_code_search
ruff check src/ tests/
mypy src/
bandit -r src/

# Building
python -m build
twine check dist/*

# Publishing
twine upload --repository testpypi dist/*  # Test first
twine upload dist/*                        # Production

# Git
git tag -a v0.1.0 -m "Release v0.1.0"
git push origin v0.1.0

# Verification
pip install semantic-code-search
python -c "import semantic_search; print(semantic_search.__version__)"
```

---

## Contact

For release questions or issues:
- GitHub: https://github.com/yourusername/semantic-mcp-search/issues
- Email: your.email@example.com
