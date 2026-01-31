# Security Documentation

## Overview

This document describes the comprehensive security measures implemented in the Semantic MCP Search server to protect against common vulnerabilities and attack vectors.

## Table of Contents

1. [Security Architecture](#security-architecture)
2. [Path Security](#path-security)
3. [Input Validation](#input-validation)
4. [Secrets Management](#secrets-management)
5. [Dependency Security](#dependency-security)
6. [Security Testing](#security-testing)
7. [CI/CD Security](#cicd-security)
8. [Incident Response](#incident-response)

---

## Security Architecture

### Defense in Depth

The project implements multiple layers of security controls:

```
┌─────────────────────────────────────────────┐
│         MCP Protocol Layer                  │
├─────────────────────────────────────────────┤
│         Input Validation Layer              │
│  • Query sanitization                       │
│  • Parameter validation                     │
│  • Type checking                            │
├─────────────────────────────────────────────┤
│         Path Security Layer                 │
│  • Traversal prevention                     │
│  • Directory sandboxing                     │
│  • Extension whitelisting                   │
├─────────────────────────────────────────────┤
│         Application Logic Layer             │
│  • Secure file operations                   │
│  • Safe error handling                      │
│  • Security event logging                   │
├─────────────────────────────────────────────┤
│         Data Layer                          │
│  • Secret detection                         │
│  • Environment variable validation          │
└─────────────────────────────────────────────┘
```

---

## Path Security

### Path Traversal Prevention

**Threat:** Attackers using `../` sequences to access files outside allowed directories.

**Implementation:** `/src/semantic_search/security/path_validator.py`

```python
from semantic_search.security import PathValidator, resolve_path

# Configure allowed directories
validator = PathValidator(
    allowed_dirs=["/home/user/project"],
    allowed_extensions={".py", ".js", ".md"},
    follow_symlinks=False  # Don't follow symlinks for security
)

# Validate and resolve paths
try:
    safe_path = validator.resolve_path(user_input, base="/home/user/project")
    print(f"Safe path: {safe_path}")
except PathTraversalError:
    print("Path traversal attempt detected!")
```

**Protections:**

- **Pattern Detection:** Blocks `../`, `..\\`, `~`, `${VAR}`
- **Sandbox Enforcement:** Resolves paths and checks against allowed directories
- **Symlink Protection:** Optional symlink following (disabled by default)
- **Extension Whitelisting:** Only allows specified file types
- **Length Limits:** Prevents excessively long paths (DoS protection)

**Testing:**

```bash
# Run path traversal tests
pytest tests/integration/test_security.py::TestPathTraversalPrevention -v
```

### Secure File Operations

**Guidelines:**

1. **Always validate paths before file operations:**
   ```python
   validator = PathValidator(allowed_dirs=[workspace_root])
   safe_path = validator.validate_file_access(
       user_path,
       require_exists=True,
       require_file=True
   )
   ```

2. **Never use user input directly in file operations:**
   ```python
   # BAD
   with open(user_path, 'r') as f:  # UNSAFE!

   # GOOD
   safe_path = validator.resolve_path(user_path)
   with open(safe_path, 'r') as f:  # SAFE
   ```

3. **Use pathlib for cross-platform compatibility:**
   ```python
   from pathlib import Path

   # Resolves platform-specific path separators
   safe_path = Path(validator.resolve_path(user_input))
   ```

---

## Input Validation

### Query Validation

**Threat:** Injection attacks through search queries (SQL injection, command injection, XSS).

**Implementation:** `/src/semantic_search/security/input_validator.py`

```python
from semantic_search.security import InputValidator, sanitize_query

validator = InputValidator(
    max_query_length=1000,
    allow_html=False
)

# Validate and sanitize
clean_query = validator.validate_query(user_query)
```

**Protections:**

- **Injection Pattern Detection:** Blocks SQL commands, shell operators, command substitution
- **XSS Prevention:** Strips HTML tags by default
- **Length Limits:** Prevents DoS through large inputs
- **Character Validation:** Only allows safe characters
- **Whitespace Normalization:** Collapses multiple spaces

**Example Detections:**

```python
# SQL Injection
validator.validate_query("'; DROP TABLE users; --")
# Raises: InputValidationError

# Command Injection
validator.validate_query("query || cat /etc/passwd")
# Raises: InputValidationError

# XSS
validator.validate_query("<script>alert('xss')</script>")
# Returns: "alert('xss')"  (HTML stripped)
```

### Filter Validation

```python
# Validate filter parameters
filters = {
    "path_filter": "src/**/*.py",
    "language": "python",
    "max_results": 10,
    "threshold": 0.8
}

clean_filters = validator.validate_filters(filters)
```

**Rules:**

- Maximum of 10 filters (configurable)
- Only known filter keys accepted
- Type checking for all values
- Range validation (e.g., max_results: 1-100)

### Chunk Size Validation

**Threat:** DoS through extreme chunk sizes.

```python
# Validate chunking parameters
chunk_size, overlap = validator.validate_chunk_size(
    chunk_size=1000,
    chunk_overlap=200,
    min_size=100,
    max_size=10000,
    max_overlap_ratio=0.5
)
```

**Protections:**

- Min/max chunk size limits
- Overlap must be < 50% of chunk size
- Overlap cannot be negative or >= chunk size

---

## Secrets Management

### Secret Detection

**Threat:** Accidentally logging or exposing API keys, passwords, tokens.

**Implementation:** `/src/semantic_search/security/secrets.py`

```python
from semantic_search.security import SecretsScanner, check_log_for_secrets

scanner = SecretsScanner()

# Scan text for secrets
if scanner.contains_secrets("API_KEY=sk-1234567890"):
    print("Secret detected!")

# Check log messages before logging
is_safe, clean_message = check_log_for_secrets(log_message)
if not is_safe:
    logger.warning(f"Sanitized: {clean_message}")
else:
    logger.info(clean_message)
```

**Detected Patterns:**

| Secret Type | Pattern Example |
|------------|----------------|
| AWS Access Key | `AKIA[0-9A-Z]{16}` |
| OpenAI API Key | `sk-[a-zA-Z0-9]{48}` |
| GitHub Token | `ghp_[a-zA-Z0-9]{36}` |
| JWT | `eyJ[a-zA-Z0-9_-]*\.eyJ...` |
| Private Key | `-----BEGIN PRIVATE KEY-----` |
| Database URL | `postgres://user:pass@host` |
| Password | `password=...` |

### Environment Variable Security

**Rules:**

1. **Never log environment variables directly:**
   ```python
   # BAD
   logger.info(f"Config: {os.environ}")

   # GOOD
   logger.info("Configuration loaded from environment")
   ```

2. **Validate .env files:**
   ```python
   from semantic_search.security import is_safe_environment

   if not is_safe_environment(".env"):
       raise SecurityError("Real secrets detected in .env file!")
   ```

3. **Use .env.example for templates:**
   ```bash
   # .env.example (safe to commit)
   EMBEDDINGS_API_KEY=your_openai_api_key_here
   DATABASE_URL=postgresql://user:password@localhost/db

   # .env (DO NOT COMMIT)
   EMBEDDINGS_API_KEY=sk-actual-real-key
   ```

### API Key Management

**Best Practices:**

1. **Use environment variables for secrets:**
   ```python
   import os

   api_key = os.getenv("EMBEDDINGS_API_KEY")
   if not api_key:
       raise ValueError("EMBEDDINGS_API_KEY not set")
   ```

2. **Never include secrets in code:**
   ```python
   # BAD
   API_KEY = "sk-1234567890abcdef"  # NEVER DO THIS

   # GOOD
   API_KEY = os.getenv("EMBEDDINGS_API_KEY")
   ```

3. **Validate .env.example has no real secrets:**
   ```bash
   python -m semantic_search.security validate .env.example
   ```

---

## Dependency Security

### Automated Scanning

**GitHub Actions:** `.github/workflows/security.yml`

```yaml
name: Security Scan

on:
  push:
    branches: [main]
  pull_request:
  schedule:
    - cron: '0 0 * * 0'  # Weekly

jobs:
  dependency-audit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Run pip-audit
        run: |
          pip install pip-audit
          pip-audit --desc --format json

      - name: Run Bandit
        run: |
          pip install bandit[toml]
          bandit -r src/ -f json

      - name: Run Safety
        run: |
          pip install safety
          safety check --json
```

### Manual Scanning

```bash
# Check for known vulnerabilities
pip-audit

# Security linting
bandit -r src/

# Check for security issues in dependencies
safety check

# Update dependencies securely
pip install --upgrade pip
pip install --upgrade --upgrade-strategy eager <package>
```

### Dependabot Configuration

**File:** `.github/dependabot.yml`

```yaml
version: 2
updates:
  - package-ecosystem: "pip"
    directory: "/"
    schedule:
      interval: "weekly"
    open-pull-requests-limit: 10
    ignore:
      # Ignore updates for packages with major version bumps
      - dependency-name: "numpy"
        update-types: ["version-update:semver-major"]
```

---

## Security Testing

### Running Security Tests

```bash
# Run all security tests
pytest tests/integration/test_security.py -v

# Run specific test categories
pytest tests/integration/test_security.py::TestPathTraversalPrevention -v
pytest tests/integration/test_security.py::TestInputValidation -v
pytest tests/integration/test_security.py::TestSecretDetection -v

# Run with coverage
pytest tests/integration/test_security.py --cov=src/semantic_search/security
```

### Test Coverage

| Category | Tests | Coverage |
|----------|-------|----------|
| Path Traversal | 10 | 95% |
| Input Validation | 15 | 92% |
| Secret Detection | 12 | 90% |
| Error Handling | 6 | 88% |

### Security Test Checklist

- [ ] Path traversal with `../`
- [ ] Path traversal with `..\\`
- [ ] Absolute path escapes
- [ ] Home directory expansion (`~`)
- [ ] Environment variable expansion (`${VAR}`)
- [ ] Symlink attacks
- [ ] SQL injection in queries
- [ ] Command injection
- [ ] XSS attempts
- [ ] Large input handling (DoS)
- [ ] Secret detection in logs
- [ ] Secret detection in .env files
- [ ] Chunk size validation

---

## CI/CD Security

### GitHub Security Features

1. **Dependabot:** Automated dependency updates
2. **CodeQL:** Static analysis (coming soon)
3. **Secret Scanning:** GitHub's built-in secret detection
4. **Branch Protection:** Require reviews for main branch

### Pre-commit Hooks

**File:** `.pre-commit-config.yaml`

```yaml
repos:
  - repo: https://github.com/PyCQA/bandit
    rev: '1.7.5'
    hooks:
      - id: bandit
        args: ['-r', 'src/']

  - repo: https://github.com/Yelp/detect-secrets
    rev: v1.4.0
    hooks:
      - id: detect-secrets
        args: ['--baseline', '.secrets.baseline']
```

### Security Audit Log

Location: `logs/security_audit.log`

Format:
```
2024-01-31 10:15:22 [WARN] PathTraversalError: ../../../etc/passwd
2024-01-31 10:16:45 [WARN] SecretDetectedError: api_key in query
2024-01-31 10:18:12 [INFO] InputValidationError: Query exceeds max length
```

---

## Error Messages

### Sanitization Policy

**Principle:** Never expose system paths, secrets, or internal details in error messages.

**Before (UNSAFE):**
```python
raise ValueError(f"Failed to read file at {user_path}: {e}")
```

**After (SAFE):**
```python
raise UnsafePathError("Failed to access requested file")
```

### Error Handling Examples

```python
from semantic_search.security.errors import (
    SecurityError,
    PathTraversalError,
    UnsafePathError
)

# Log-safe error messages
try:
    safe_path = validator.resolve_path(user_input)
except PathTraversalError as e:
    # e.log_safe() removes sensitive details
    logger.warning(f"Security violation: {e.log_safe()}")
    raise
```

---

## Incident Response

### Security Incident Process

1. **Detection:** Automated alerts from security tests
2. **Assessment:** Evaluate severity and impact
3. **Containment:** Apply patches or disable features
4. **Eradication:** Remove vulnerabilities
5. **Recovery:** Monitor for recurrence
6. **Post-Mortem:** Document and learn

### Reporting Security Issues

**Private Disclosure:** Please report security issues privately via:
- GitHub Security Advisory (private)
- Email: security@[project-domain]

**Do NOT:**
- Publicly disclose unpatched vulnerabilities
- Create public issues for security problems
- Exploit vulnerabilities for demonstration

### Security Update Process

1. Fix vulnerability in private branch
2. Create security advisory
3. Update dependencies
4. Release patched version
5. Publish advisory
6. Notify users (if applicable)

---

## Compliance

### OWASP Top 10 Coverage

| Risk | Status | Mitigation |
|------|--------|------------|
| A01: Broken Access Control | ✅ | Path validation, sandboxing |
| A02: Cryptographic Failures | ⚠️ | Uses env vars, plans for encryption at rest |
| A03: Injection | ✅ | Input validation, pattern detection |
| A04: Insecure Design | ✅ | Security-by-default architecture |
| A05: Security Misconfiguration | ✅ | Secure defaults, no debug in production |
| A06: Vulnerable Components | ✅ | Automated dependency scanning |
| A07: Authentication Failures | N/A | Single-user, local-only |
| A08: Data Integrity Failures | ✅ | Merkle tree verification |
| A09: Security Logging Failures | ✅ | Security event logging |
| A10: SSRF | N/A | No external HTTP requests from user input |

### Future Enhancements

- [ ] Encryption at rest for vector store
- [ ] Audit logging for all operations
- [ ] Rate limiting for search queries
- [ ] Content Security Policy (CSP) headers
- [ ] CodeQL static analysis
- [ ] Fuzzing tests

---

## Quick Reference

### Common Security Patterns

```python
# Validate user input
from semantic_search.security import InputValidator, PathValidator

input_validator = InputValidator()
path_validator = PathValidator(allowed_dirs=[workspace_root])

# Validate query
clean_query = input_validator.validate_query(user_query)

# Validate path
safe_path = path_validator.resolve_path(user_path, base=workspace_root)

# Check for secrets in logs
from semantic_search.security import check_log_for_secrets
is_safe, clean_log = check_log_for_secrets(log_message)

# Handle errors safely
from semantic_search.security.errors import SecurityError
try:
    # operation
except SecurityError as e:
    logger.warning(e.log_safe())  # Sanitized message
```

### Security Checklist

Before deploying to production:

- [ ] Run all security tests: `pytest tests/integration/test_security.py`
- [ ] Scan dependencies: `pip-audit && bandit -r src/`
- [ ] Validate .env.example: `python -m semantic_search.security validate .env.example`
- [ ] Check .env for real secrets
- [ ] Review error messages for sensitive data
- [ ] Enable security logging
- [ ] Set `DEBUG=false` in production
- [ ] Review allowed file extensions
- [ ] Test path traversal protection
- [ ] Verify symlink handling

---

**Last Updated:** 2024-01-31
**Security Version:** 1.0.0
**Maintainer:** Security Team
