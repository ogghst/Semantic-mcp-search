# CI/CD Documentation

This document describes the continuous integration and deployment (CI/CD) pipelines for the Semantic MCP Search project.

## Overview

The project uses GitHub Actions for comprehensive CI/CD automation, ensuring code quality, security, and smooth releases.

## Workflows

### 1. CI Pipeline (`.github/workflows/ci.yml`)

**Triggers:**
- Push to `main` or `develop` branches
- Pull requests to `main` or `develop` branches

**Jobs:**

#### Lint (Ruff)
- Runs on Python 3.11, 3.12, 3.13
- Checks code style and potential issues
- Command: `ruff check src/ tests/`

#### Format Check (Ruff Format)
- Verifies code formatting
- Command: `ruff format --check src/ tests/`
- Fails if code is not properly formatted

#### Type Check (MyPy)
- Runs on Python 3.11, 3.12, 3.13
- Validates type hints
- Command: `mypy src/`

#### Test (Pytest)
- Runs full test suite with coverage on Python 3.11, 3.12, 3.13
- Generates coverage reports (XML, HTML, terminal)
- Uploads coverage to Codecov
- Command: `pytest --cov=src/semantic_code_search --cov-report=xml --cov-report=html`

#### Security (Bandit)
- Security linter for Python
- Runs on Python 3.11, 3.12, 3.13
- Command: `bandit -r src/ -c pyproject.toml`

#### Security Audit (pip-audit)
- Checks for known vulnerabilities in dependencies
- Command: `pip-audit --desc --format json`
- Continues on error (warnings only)

#### Dependency Safety (safety)
- Checks installed dependencies against security database
- Command: `safety check --json`
- Continues on error (warnings only)

#### Pre-commit Hooks
- Runs all pre-commit hooks
- Command: `pre-commit run --all-files`

#### Required Checks Status
- Ensures all critical jobs pass before merge
- Blocks merge if any required check fails

### 2. Release Pipeline (`.github/workflows/release.yml`)

**Triggers:**
- Git tag push matching `v*.*.*`
- Manual workflow dispatch with version input

**Jobs:**

#### Full Test Suite
- Runs all tests on Python 3.11, 3.12, 3.13
- Uploads coverage to Codecov with "release" flag

#### Security Scanning
- Comprehensive security analysis
- Generates JSON reports for Bandit, pip-audit, and safety
- Uploads security artifacts

#### Build Package
- Builds wheel and source distributions
- Validates package with `twine check`
- Uploads build artifacts

#### Publish to PyPI
- Publishes package to PyPI using trusted publishing
- Environment: `pypi`
- Requires PyPI API token configuration

#### Create GitHub Release
- Generates changelog from git commits
- Creates GitHub release with tag
- Attaches build artifacts (wheel, tarball)
- Requires `contents: write` permission

#### Notify Success
- Creates release summary
- Provides PyPI and GitHub release links

### 3. Nightly Build (`.github/workflows/nightly.yml`)

**Triggers:**
- Every night at 2 AM UTC
- Manual workflow dispatch

**Jobs:**

#### Full Test Suite
- Runs complete test suite on all Python versions
- Uploads detailed coverage reports
- Coverage reports retained for 7 days

#### Security Scanning
- Comprehensive security analysis
- Generates Bandit, pip-audit, and safety reports
- Reports retained for 30 days
- Creates security summary in GitHub Actions

#### Performance Benchmarks
- Runs pytest benchmarks
- Compares against historical benchmarks
- Uses `benchmark-action/github-action-benchmark`
- Alerts on 200%+ performance degradation
- Benchmark data retained for 30 days

#### Dependency Updates
- Checks for outdated packages
- Runs dependency audit
- Generates dependency report
- Reports retained for 7 days

#### Code Quality Report
- Runs Ruff and MyPy analysis
- Generates quality reports
- Reports retained for 7 days
- Creates quality summary in GitHub Actions

#### Nightly Summary
- Aggregates all job results
- Creates comprehensive nightly build summary

### 4. Pull Request Checks (`.github/workflows/pr.yml`)

**Triggers:**
- Pull request opened, synchronized, or reopened
- Runs on `pull_request_target` for better security

**Jobs:**

#### Quick Lint
- Fast Ruff check
- Comments on PR with results
- Python 3.12 only (for speed)

#### Quick Format Check
- Verifies code formatting
- Comments on PR with formatting issues
- Provides fix command

#### Quick Type Check
- Fast MyPy check
- Comments on PR with type errors

#### Unit Tests
- Runs unit tests only (excludes slow/integration)
- Tests on Python 3.11 and 3.12
- Comments on PR with test results
- Includes pass/fail statistics

#### Security Scan
- Runs Bandit security analysis
- Comments on PR with security issues
- Lists each issue with severity and location

#### PR Summary Check
- Validates PR description length
- Checks for conventional commits format in title
- Provides feedback on PR quality

#### Block Merge
- Ensures all checks pass before allowing merge
- Fails if any required job fails
- Lists which checks failed

## Status Badges

Add these badges to your README.md:

```markdown
# CI/CD Status

[![CI](https://github.com/YOUR_USERNAME/semantic-mcp-search/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_USERNAME/semantic-mcp-search/actions/workflows/ci.yml)
[![Release](https://github.com/YOUR_USERNAME/semantic-mcp-search/actions/workflows/release.yml/badge.svg)](https://github.com/YOUR_USERNAME/semantic-mcp-search/actions/workflows/release.yml)
[![Nightly](https://github.com/YOUR_USERNAME/semantic-mcp-search/actions/workflows/nightly.yml/badge.svg)](https://github.com/YOUR_USERNAME/semantic-mcp-search/actions/workflows/nightly.yml)
[![codecov](https://codecov.io/gh/YOUR_USERNAME/semantic-mcp-search/branch/main/graph/badge.svg)](https://codecov.io/gh/YOUR_USERNAME/semantic-mcp-search)
```

## Required GitHub Configuration

### 1. Branch Protection Rules

Configure these settings in GitHub repository settings:

**For `main` branch:**
- ✅ Require status checks to pass before merging
- ✅ Require branches to be up to date before merging
- Required checks:
  - Lint (Ruff)
  - Format Check (Ruff Format)
  - Type Check (MyPy)
  - Test (Pytest)
  - Security (Bandit)
- ✅ Require pull request reviews
- ✅ Restrict who can push to matching branches
- ✅ Require linear history

### 2. Secrets Configuration

No secrets required for public workflows (uses trusted publishing).

For PyPI publishing:
1. Go to PyPI account settings
2. Create a new API token or use trusted publishing
3. Add `pypi` environment in GitHub Actions
4. Configure OpenID Connect (recommended) or add `PYPI_API_TOKEN` secret

### 3. Codecov Integration

1. Sign up at https://codecov.io
2. Add your repository
3. Copy the token (optional for public repos)
4. Add `CODECOV_TOKEN` secret if needed

## Local Development

### Running CI Checks Locally

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run all CI checks
make lint          # Ruff linting
make format-check  # Ruff format check
make typecheck     # MyPy type checking
make test          # Run tests with coverage
make security      # Bandit security scan
make audit         # pip-audit dependency audit
make all           # Run all checks
```

### Pre-commit Hooks

Install pre-commit hooks to run checks automatically before pushing:

```bash
pip install pre-commit
pre-commit install
```

Pre-commit will run:
- Ruff formatting
- Ruff linting
- MyPy type checking
- trailing whitespace
- end of file fixes
- mixed line ending

## Troubleshooting

### CI Failures

**Lint Failures:**
```bash
# Fix locally
ruff check src/ tests/
ruff check --fix src/ tests/
```

**Format Failures:**
```bash
# Fix locally
ruff format src/ tests/
```

**Type Check Failures:**
```bash
# Check locally
mypy src/
```

**Test Failures:**
```bash
# Run specific test
pytest tests/test_specific.py -v

# Run with coverage
pytest --cov=src/semantic_code_search --cov-report=html
open htmlcov/index.html
```

**Security Failures:**
```bash
# Check locally
bandit -r src/ -c pyproject.toml
```

### Release Failures

**Build Failures:**
```bash
# Build locally
pip install build twine
python -m build
twine check dist/*
```

**PyPI Publishing Failures:**
- Check PyPI token configuration
- Verify package version is incremented
- Ensure package name is available on PyPI

### Nightly Failures

Check the nightly summary in GitHub Actions for:
- Security vulnerabilities
- Performance regressions
- Dependency updates needed
- Code quality issues

## Performance Targets

| Pipeline | Target Time | Actual Time |
|----------|-------------|-------------|
| CI (push) | < 5 minutes | ~3-4 minutes |
| CI (PR) | < 3 minutes | ~2-3 minutes |
| Release | < 10 minutes | ~7-8 minutes |
| Nightly | < 15 minutes | ~10-12 minutes |

## Best Practices

### For Developers

1. **Before Pushing:**
   - Run `make all` locally
   - Fix any failures before pushing
   - Ensure all tests pass

2. **Before Creating PR:**
   - Update branch with latest main
   - Run full test suite
   - Check PR description follows guidelines
   - Use conventional commits in PR title

3. **During Development:**
   - Write tests for new features
   - Add type hints to all functions
   - Run security scan before committing sensitive code
   - Keep PRs focused and atomic

### For Maintainers

1. **Reviewing PRs:**
   - Check all CI checks pass
   - Review automated comments on PR
   - Verify coverage hasn't decreased
   - Ensure no security issues introduced

2. **Creating Releases:**
   - Update version in `pyproject.toml`
   - Create git tag: `git tag v1.0.0 && git push origin v1.0.0`
   - Monitor release workflow
   - Verify GitHub release created
   - Verify package published to PyPI

3. **Monitoring Nightly:**
   - Check security reports weekly
   - Review performance trends
   - Update dependencies when vulnerabilities found
   - Investigate performance regressions

## Maintenance

### Updating CI/CD Workflows

1. Create feature branch
2. Modify workflow files in `.github/workflows/`
3. Test in a fork or test repository
4. Create PR with changes
5. Verify all checks pass
6. Merge to main

### Adding New Checks

To add a new check to CI:

1. Add job in `.github/workflows/ci.yml`
2. Add to required checks in branch protection rules
3. Update documentation
4. Test on existing PRs

### Updating Dependencies

When updating Python dependencies:

1. Update `pyproject.toml`
2. Run `pip install -e ".[dev]"`
3. Run all CI checks locally
4. Test in PR
5. Monitor nightly builds for issues

## Related Documentation

- [ARCHITECTURE.md](../ARCHITECTURE.md) - Project architecture
- [CONTRIBUTING.md](../CONTRIBUTING.md) - Contribution guidelines (if exists)
- [README.md](../README.md) - Project overview

## Support

For CI/CD issues:
- Check workflow logs in GitHub Actions
- Review this documentation
- Open an issue with workflow logs attached
- Tag with `ci-cd` label
