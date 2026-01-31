# Security Quickstart Guide

## Quick Security Checklist

### For Developers

```bash
# 1. Run security audit
python scripts/security_audit.py

# 2. Run security tests only
pytest tests/integration/test_security.py -v

# 3. Scan dependencies
pip-audit
bandit -r src/

# 4. Check for secrets
python -c "from semantic_search.security import is_safe_environment; print('Safe' if is_safe_environment() else 'Unsafe')"
```

### Before Committing

```bash
# Run all security checks
make security

# Or manually
pytest tests/integration/test_security.py
bandit -r src/
pip-audit
```

## Common Security Patterns

### Validating User Input

```python
from semantic_search.security import InputValidator

validator = InputValidator()

# Validate query
clean_query = validator.validate_query(user_input)

# Validate filters
clean_filters = validator.validate_filters({
    "path_filter": "src/**/*.py",
    "max_results": 10
})

# Validate chunk sizes
chunk_size, overlap = validator.validate_chunk_size(1000, 200)
```

### Validating File Paths

```python
from semantic_search.security import PathValidator

validator = PathValidator(
    allowed_dirs=["/home/user/project"],
    allowed_extensions={".py", ".js", ".md"}
)

# Resolve and validate
safe_path = validator.resolve_path(user_path, base="/home/user")

# Check if safe without exceptions
if validator.is_safe_path(user_input):
    # Safe to use
    pass
```

### Detecting Secrets

```python
from semantic_search.security import SecretsScanner, check_log_for_secrets

scanner = SecretsScanner()

# Scan text for secrets
if scanner.contains_secrets(text):
    print("Secrets detected!")

# Sanitize log messages
is_safe, clean = check_log_for_secrets(log_message)
if not is_safe:
    logger.warning(f"Sanitized: {clean}")
```

## Security Best Practices

### DO ✅

- **Always** validate user input before processing
- **Always** resolve paths with PathValidator before file operations
- **Always** check for secrets before logging
- **Always** use environment variables for sensitive data
- **Always** run security tests before committing

### DON'T ❌

- **Never** use user input directly in file operations
- **Never** log API keys, tokens, or passwords
- **Never** hardcode secrets in code
- **Never** commit .env files to git
- **Never** bypass security validators

## Security Testing

### Run All Security Tests

```bash
pytest tests/integration/test_security.py -v
```

### Run Specific Test Categories

```bash
# Path traversal tests
pytest tests/integration/test_security.py::TestPathTraversalPrevention -v

# Input validation tests
pytest tests/integration/test_security.py::TestInputValidation -v

# Secret detection tests
pytest tests/integration/test_security.py::TestSecretDetection -v
```

### With Coverage

```bash
pytest tests/integration/test_security.py \
  --cov=src/semantic_search/security \
  --cov-report=term
```

## Security Configuration Files

| File | Purpose |
|------|---------|
| `.bandit` | Bandit security linter configuration |
| `.github/workflows/security.yml` | Automated security scanning |
| `.github/dependabot.yml` | Automated dependency updates |
| `docs/security.md` | Comprehensive security documentation |
| `scripts/security_audit.py` | Security audit script |

## Security Incident Response

If you discover a security vulnerability:

1. **Do NOT** create a public issue
2. **Do NOT** disclose publicly
3. **DO** report privately via GitHub Security Advisory
4. **DO** include steps to reproduce
5. **DO** suggest a fix if possible

## Getting Help

- Security Documentation: `docs/security.md`
- Security Tests: `tests/integration/test_security.py`
- Security Module: `src/semantic_search/security/`
