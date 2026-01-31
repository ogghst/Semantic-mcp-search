"""
Comprehensive security tests for Semantic MCP Search.

Tests path traversal prevention, input validation, secret detection,
and protection against common attack vectors.
"""

import os
import tempfile
from pathlib import Path

import pytest

from semantic_search.security import (
    PathValidator,
    InputValidator,
    SecretsScanner,
    resolve_path,
    is_safe_path,
    sanitize_query,
    is_safe_environment,
)
from semantic_search.security.errors import (
    PathTraversalError,
    UnsafePathError,
    InputValidationError,
    SecretDetectedError,
    ChunkSizeError,
)


# ============================================================================
# Path Traversal Tests
# ============================================================================


class TestPathTraversalPrevention:
    """Test protection against path traversal attacks."""

    def test_prevent_double_dot_traversal(self):
        """Test that ../ traversal is blocked."""
        validator = PathValidator(allowed_dirs=["/home/user/project"])

        with pytest.raises(PathTraversalError):
            validator.resolve_path("../../../etc/passwd")

    def test_prevent_windows_traversal(self):
        """Test that ..\\ traversal is blocked."""
        validator = PathValidator(allowed_dirs=["C:/Users/project"])

        with pytest.raises(PathTraversalError):
            validator.resolve_path("..\\..\\..\\Windows\\System32\\config")

    def test_prevent_mixed_traversal(self):
        """Test mixed Unix/Windows traversal patterns."""
        validator = PathValidator(allowed_dirs=["/home/user/project"])

        with pytest.raises(PathTraversalError):
            validator.resolve_path("..\\../etc/passwd")

    def test_prevent_absolute_path_escape(self):
        """Test that absolute paths outside allowed dirs are blocked."""
        validator = PathValidator(allowed_dirs=["/home/user/project"])

        with pytest.raises(UnsafePathError):
            validator.resolve_path("/etc/passwd")

    def test_prevent_home_directory_expansion(self):
        """Test that ~ expansion is blocked."""
        validator = PathValidator(allowed_dirs=["/home/user/project"])

        with pytest.raises(PathTraversalError):
            validator.resolve_path("~/.ssh/config")

    def test_prevent_env_variable_expansion(self):
        """Test that ${VAR} expansion is blocked."""
        validator = PathValidator(allowed_dirs=["/home/user/project"])

        with pytest.raises(PathTraversalError):
            validator.resolve_path("${HOME}/.ssh/config")

    def test_allow_safe_relative_path(self):
        """Test that safe relative paths are allowed."""
        validator = PathValidator(allowed_dirs=["/tmp/test"])

        # Should work with base
        result = validator.resolve_path("src/main.py", base="/tmp/test")
        assert result == Path("/tmp/test/src/main.py")

    def test_allow_allowed_directory(self):
        """Test that absolute paths within allowed dirs work."""
        validator = PathValidator(allowed_dirs=["/home/user/project"])

        result = validator.resolve_path("/home/user/project/src/main.py")
        assert result == Path("/home/user/project/src/main.py")

    def test_block_symlink_escape(self):
        """Test that symlinks outside allowed dirs are blocked."""
        with tempfile.TemporaryDirectory() as tmpdir:
            allowed_dir = Path(tmpdir) / "project"
            allowed_dir.mkdir()

            # Create symlink to parent directory
            symlink_path = allowed_dir / "escape_link"
            symlink_path.symlink_to(tmpdir)

            validator = PathValidator(
                allowed_dirs=[str(allowed_dir)], follow_symlinks=False
            )

            # Access through symlink should be blocked
            with pytest.raises(UnsafePathError):
                validator.validate_file_access(
                    symlink_path / "sensitive_file.txt", require_exists=False
                )


class TestPathValidation:
    """Test path validation logic."""

    def test_max_path_length(self):
        """Test that overly long paths are rejected."""
        validator = PathValidator(max_path_length=100)

        with pytest.raises(ValueError, match="maximum length"):
            validator.resolve_path("a" * 200)

    def test_empty_path(self):
        """Test that empty paths are rejected."""
        validator = PathValidator()

        with pytest.raises(ValueError):
            validator.resolve_path("")

    def test_extension_whitelist(self):
        """Test file extension whitelist."""
        validator = PathValidator(allowed_extensions={".py", ".js"})

        # Python file should be allowed
        result = validator.validate_file_access("test.py", require_exists=False)
        assert result.suffix == ".py"

        # Executable should be blocked
        with pytest.raises(UnsafePathError, match="not allowed"):
            validator.validate_file_access("test.exe", require_exists=False)

    def test_is_safe_path_helper(self):
        """Test the is_safe_path helper function."""
        assert is_safe_path("src/main.py", base="/tmp")
        assert not is_safe_path("../../../etc/passwd", base="/tmp")


# ============================================================================
# Input Validation Tests
# ============================================================================


class TestInputValidation:
    """Test input validation and sanitization."""

    def test_empty_query(self):
        """Test that empty queries are rejected."""
        validator = InputValidator()

        with pytest.raises(InputValidationError):
            validator.validate_query("")

    def test_query_max_length(self):
        """Test that overly long queries are rejected."""
        validator = InputValidator(max_query_length=100)

        with pytest.raises(InputValidationError, match="maximum length"):
            validator.validate_query("a" * 200)

    def test_sql_injection_detection(self):
        """Test SQL injection pattern detection."""
        validator = InputValidator()

        malicious_queries = [
            "query'; DROP TABLE users; --",
            "query' OR '1'='1",
            "query'; DELETE FROM users; --",
            "query' UNION SELECT * FROM passwords--",
        ]

        for query in malicious_queries:
            with pytest.raises(InputValidationError, match="dangerous"):
                validator.validate_query(query)

    def test_command_injection_detection(self):
        """Test command injection pattern detection."""
        validator = InputValidator()

        malicious_queries = [
            "query || rm -rf /",
            "query && cat /etc/passwd",
            "query; reboot",
            "query`whoami`",
        ]

        for query in malicious_queries:
            with pytest.raises(InputValidationError, match="dangerous"):
                validator.validate_query(query)

    def test_xss_prevention(self):
        """Test XSS pattern detection."""
        validator = InputValidator(allow_html=False)

        xss_attempts = [
            "<script>alert('xss')</script>",
            "javascript:alert('xss')",
            "<img onerror=alert('xss')>",
        ]

        for attempt in xss_attempts:
            # Should strip HTML tags
            result = validator.validate_query(attempt)
            assert "<script>" not in result
            assert "javascript:" not in result
            assert "onerror=" not in result

    def test_filter_validation(self):
        """Test filter parameter validation."""
        validator = InputValidator()

        # Valid filters
        valid_filters = {
            "path_filter": "src/**/*.py",
            "language": "python",
            "max_results": 10,
            "threshold": 0.8,
        }

        result = validator.validate_filters(valid_filters)
        assert result["max_results"] == 10
        assert result["threshold"] == 0.8

    def test_too_many_filters(self):
        """Test that excessive filters are rejected."""
        validator = InputValidator(max_filter_count=3)

        many_filters = {f"filter_{i}": "value" for i in range(10)}

        with pytest.raises(InputValidationError, match="Too many"):
            validator.validate_filters(many_filters)

    def test_unknown_filter_key(self):
        """Test that unknown filter keys are rejected."""
        validator = InputValidator()

        with pytest.raises(InputValidationError, match="Unknown filter"):
            validator.validate_filters({"malicious_key": "value"})

    def test_path_filter_validation(self):
        """Test path filter parameter validation."""
        validator = InputValidator(max_path_length=50)

        with pytest.raises(InputValidationError, match="maximum length"):
            validator.validate_filters({"path_filter": "a" * 100})

    def test_language_validation(self):
        """Test language filter validation."""
        validator = InputValidator()

        # Valid languages
        assert validator.validate_filters({"language": "python"})["language"] == "python"
        assert validator.validate_filters({"language": "C++"})["language"] == "c++"

        # Invalid language
        with pytest.raises(InputValidationError, match="Invalid language"):
            validator.validate_filters({"language": "python<script>"})

    def test_chunk_size_validation(self):
        """Test chunk size parameter validation."""
        validator = InputValidator()

        # Valid parameters
        chunk_size, overlap = validator.validate_chunk_size(1000, 200)
        assert chunk_size == 1000
        assert overlap == 200

        # Chunk too large
        with pytest.raises(ChunkSizeError):
            validator.validate_chunk_size(100000, 100)

        # Overlap too large
        with pytest.raises(ChunkSizeError):
            validator.validate_chunk_size(1000, 600)

        # Negative overlap
        with pytest.raises(ChunkSizeError):
            validator.validate_chunk_size(1000, -100)

    def test_sanitize_query_helper(self):
        """Test the sanitize_query helper function."""
        # Should strip HTML
        result = sanitize_query("<p>query</p>")
        assert result == "query"

        # Should preserve normal text
        result = sanitize_query("normal query text")
        assert result == "normal query text"


# ============================================================================
# Secret Detection Tests
# ============================================================================


class TestSecretDetection:
    """Test secret detection capabilities."""

    def test_detect_aws_keys(self):
        """Test AWS key detection."""
        scanner = SecretsScanner()

        assert scanner.contains_secrets("AKIAIOSFODNN7EXAMPLE")
        findings = scanner.scan_text("AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE")
        assert len(findings) > 0

    def test_detect_openai_key(self):
        """Test OpenAI API key detection."""
        scanner = SecretsScanner()

        assert scanner.contains_secrets("sk-1234567890abcdefghijklmnopqrstuvwxyz123456")
        findings = scanner.scan_text("OPENAI_API_KEY=sk-1234567890abcdef1234567890abcdef12345678")
        assert len(findings) > 0

    def test_detect_jwt_tokens(self):
        """Test JWT token detection."""
        scanner = SecretsScanner()

        jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U"
        assert scanner.contains_secrets(jwt)

    def test_detect_private_keys(self):
        """Test private key detection."""
        scanner = SecretsScanner()

        assert scanner.contains_secrets("-----BEGIN PRIVATE KEY-----")
        assert scanner.contains_secrets("-----BEGIN RSA PRIVATE KEY-----")

    def test_detect_database_urls(self):
        """Test database URL detection."""
        scanner = SecretsScanner()

        assert scanner.contains_secrets("postgres://user:password@localhost/db")
        assert scanner.contains_secrets("mongodb://user:secret@localhost:27017")

    def test_detect_github_tokens(self):
        """Test GitHub token detection."""
        scanner = SecretsScanner()

        assert scanner.contains_secrets("ghp_1234567890abcdefghijklmnopqrstuv")
        findings = scanner.scan_text("GITHUB_TOKEN=ghp_1234567890abcdef1234567890abcdef")
        assert len(findings) > 0

    def test_detect_passwords(self):
        """Test password detection."""
        scanner = SecretsScanner()

        assert scanner.contains_secrets("password=SuperSecret123!")
        findings = scanner.scan_text("DATABASE_PASSWORD=mysecretpassword123")
        assert len(findings) > 0

    def test_scan_file_with_secrets(self):
        """Test scanning files for secrets."""
        scanner = SecretsScanner()

        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".py") as f:
            f.write("API_KEY = 'sk-1234567890abcdef1234567890abcdef12345678'\n")
            f.flush()
            temp_path = f.name

        try:
            findings = scanner.scan_file(temp_path)
            assert len(findings) > 0
        finally:
            os.unlink(temp_path)

    def test_validate_safe_env_file(self):
        """Test validation of safe .env file (with placeholders)."""
        scanner = SecretsScanner()

        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".env") as f:
            f.write("API_KEY=your_api_key_here\n")
            f.write("SECRET=<CHANGE_ME>\n")
            f.flush()
            temp_path = f.name

        try:
            # Should be safe (placeholders only)
            is_safe, _ = scanner.validate_env_file(temp_path)
            assert is_safe
        finally:
            os.unlink(temp_path)

    def test_validate_unsafe_env_file(self):
        """Test validation of unsafe .env file (with real secrets)."""
        scanner = SecretsScanner()

        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".env") as f:
            f.write("API_KEY=sk-1234567890abcdef1234567890abcdef12345678\n")
            f.flush()
            temp_path = f.name

        try:
            # Should be unsafe (real secret)
            is_safe, findings = scanner.validate_env_file(temp_path)
            assert not is_safe
            assert len(findings) > 0
        finally:
            os.unlink(temp_path)

    def test_check_log_for_secrets(self):
        """Test log message sanitization."""
        from semantic_search.security.secrets import check_log_for_secrets

        # Safe message
        is_safe, sanitized = check_log_for_secrets("Processing query: user search")
        assert is_safe
        assert sanitized == "Processing query: user search"

        # Unsafe message with API key
        is_safe, sanitized = check_log_for_secrets(
            "Connected with API_KEY=sk-1234567890abcdef1234567890abcdef"
        )
        assert not is_safe
        assert "REDACTED" in sanitized
        assert "sk-1234" not in sanitized


# ============================================================================
# Integration Tests
# ============================================================================


class TestSecurityIntegration:
    """Integration tests for security measures."""

    def test_full_search_validation_pipeline(self):
        """Test complete search validation pipeline."""
        path_validator = PathValidator(allowed_dirs=["/tmp/test"])
        input_validator = InputValidator()

        # Valid search
        query = "how to authenticate users"
        filters = {"path_filter": "src/**/*.py", "max_results": 10}

        clean_query = input_validator.validate_query(query)
        clean_filters = input_validator.validate_filters(filters)

        assert clean_query == query
        assert clean_filters["max_results"] == 10

    def test_malicious_search_blocked(self):
        """Test that malicious search queries are blocked."""
        path_validator = PathValidator(allowed_dirs=["/tmp/test"])
        input_validator = InputValidator()

        # Malicious query
        query = "search'; DROP TABLE users; --"

        with pytest.raises(InputValidationError):
            input_validator.validate_query(query)

    def test_path_traversal_in_filters(self):
        """Test path traversal in filter parameters."""
        input_validator = InputValidator()

        malicious_filters = {"path_filter": "../../../etc/passwd"}

        # Should be sanitized (pattern not blocked but should be caught by path validator)
        result = input_validator.validate_filters(malicious_filters)
        assert result["path_filter"] == "../../../etc/passwd"

        # Path validator should catch it
        path_validator = PathValidator(allowed_dirs=["/tmp/test"])
        with pytest.raises(PathTraversalError):
            path_validator.resolve_path(result["path_filter"])

    def test_combined_security_measures(self):
        """Test multiple security layers working together."""
        path_validator = PathValidator(allowed_dirs=["/tmp/test"])
        input_validator = InputValidator()
        secrets_scanner = SecretsScanner()

        # Check for secrets in query
        query = "API_KEY=sk-1234 how to authenticate"
        assert secrets_scanner.contains_secrets(query)

        # Check path traversal
        with pytest.raises(PathTraversalError):
            path_validator.resolve_path("../../etc/passwd")

        # Check injection
        malicious = "query'; DROP TABLE users; --"
        with pytest.raises(InputValidationError):
            input_validator.validate_query(malicious)


# ============================================================================
# Error Handling Tests
# ============================================================================


class TestSecurityErrors:
    """Test security error handling."""

    def test_path_traversal_error_logging(self):
        """Test that PathTraversalError provides safe logging."""
        error = PathTraversalError(
            "Traversal detected", path="../../etc/passwd"
        )
        log_message = error.log_safe()

        # Path should be removed from logs
        assert "../../etc/passwd" not in log_message
        assert "path removed" in log_message.lower()

    def test_secret_error_logging(self):
        """Test that SecretDetectedError provides safe logging."""
        error = SecretDetectedError(
            "API key detected",
            secret_type="api_key",
            pattern="sk-"
        )
        log_message = error.log_safe()

        # Pattern should not be logged
        assert "sk-" not in log_message
        assert "pattern_matched" in log_message.lower()

    def test_input_validation_error_details(self):
        """Test InputValidationError provides useful details."""
        error = InputValidationError(
            "Query too long",
            field="query",
            value="a" * 5000,
            constraint="max_length=1000"
        )

        assert "query" in str(error)
        assert error.details["value_length"] == 5000
