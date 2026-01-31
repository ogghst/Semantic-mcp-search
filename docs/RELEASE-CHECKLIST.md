# PyPI Release Checklist

Use this checklist when preparing to publish `semantic-code-search` to PyPI.

## Pre-Release Tasks

- [ ] **Code Review**: Ensure all code changes are reviewed and approved
- [ ] **Tests Pass**: Run full test suite (`pytest tests/ -v`)
- [ ] **Code Quality**:
  - [ ] `ruff check src/ tests/`
  - [ ] `ruff format src/ tests/`
  - [ ] `mypy src/`
  - [ ] `bandit -r src/`
- [ ] **Documentation Updated**:
  - [ ] README.md is current
  - [ ] CHANGELOG.md updated with release notes
  - [ ] ARCHITECTURE.md updated if needed
  - [ ] API documentation is current

## Version Bump

- [ ] **Update Version**:
  ```bash
  ./scripts/bump-version.sh
  ```
- [ ] **Review CHANGELOG.md**: Add detailed release notes
- [ ] **Commit Version Bump**:
  ```bash
  git commit -am "Bump version to X.Y.Z"
  ```

## Build and Test

- [ ] **Build Package**:
  ```bash
  ./scripts/build.sh
  ```
- [ ] **Local Install Test**:
  ```bash
  python3 -m venv .venv-test
  source .venv-test/bin/activate
  pip install dist/*.whl
  semantic-search --help
  python3 -c "import semantic_search; print(semantic_search.__version__)"
  deactivate
  rm -rf .venv-test
  ```

## TestPyPI Verification

- [ ] **Publish to TestPyPI**:
  ```bash
  export TEST_PYPI_API_TOKEN="pypi-..."
  ./scripts/test-publish.sh
  ```
- [ ] **Install from TestPyPI**:
  ```bash
  pip install --index-url https://test.pypi.org/simple/ \
      --extra-index-url https://pypi.org/simple \
      semantic-code-search
  ```
- [ ] **Test Installation**:
  ```bash
  semantic-search --help
  python3 -c "import semantic_search; print(semantic_search.__version__)"
  ```

## Git Tagging

- [ ] **Create Git Tag**:
  ```bash
  git tag -a v0.1.0 -m "Release v0.1.0"
  ```
- [ ] **Push Tag**:
  ```bash
  git push origin v0.1.0
  ```

## PyPI Publication

- [ ] **Final Verification**: Double-check everything above
- [ ] **Publish to PyPI**:
  ```bash
  export PYPI_API_TOKEN="pypi-..."
  ./scripts/publish.sh
  ```
- [ ] **Verify on PyPI**: Check https://pypi.org/project/semantic-code-search/
- [ ] **Install from PyPI**:
  ```bash
  pip install semantic-code-search
  ```

## Post-Release Tasks

- [ ] **GitHub Release**: Create release at https://github.com/ogghst/Semantic-mcp-search/releases/new
  - Tag: Select version tag
  - Title: Release X.Y.Z
  - Description: Copy from CHANGELOG.md
- [ ] **Announce Release**:
  - [ ] Update project website/blog
  - [ ] Post on social media
  - [ ] Notify relevant communities
- [ ] **Prepare Next Version**:
  - [ ] Update `__version__` to dev version (e.g., `0.2.0-dev`)
  - [ ] Add new section to CHANGELOG.md

## Rollback Plan (If Issues Found)

If critical issues are found after release:

1. **Yank the version** on PyPI (keeps it accessible but marks as broken):
   ```bash
   twine hide semantic_code_search-X.Y.Z*
   ```

2. **Announce the issue** to users

3. **Fix the issue** in a patch release

4. **Publish new version** immediately

## Quick Reference

### Version Format: X.Y.Z
- **X** (MAJOR): Breaking changes
- **Y** (MINOR): New features, backwards compatible
- **Z** (PATCH): Bug fixes, backwards compatible

### Files Modified During Release
1. `src/semantic_search/__init__.py` - Version number
2. `pyproject.toml` - Version number
3. `CHANGELOG.md` - Release notes

### Git Workflow
```bash
# 1. Bump version
./scripts/bump-version.sh

# 2. Update changelog
vim CHANGELOG.md

# 3. Commit changes
git commit -am "Bump version to X.Y.Z"

# 4. Create tag
git tag -a vX.Y.Z -m "Release X.Y.Z"

# 5. Push
git push && git push origin vX.Y.Z

# 6. Publish
./scripts/publish.sh
```

## Contact

For packaging issues, contact:
- GitHub Issues: https://github.com/ogghst/Semantic-mcp-search/issues
- Email: nicola@ogghst.com
