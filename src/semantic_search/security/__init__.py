"""
Security utilities for Semantic MCP Search.

This package provides comprehensive security measures including:
- Path validation and traversal prevention
- Input sanitization
- Secret detection and management
- Security event logging
"""

from semantic_search.security.input_validator import InputValidator, sanitize_query
from semantic_search.security.path_validator import PathValidator, resolve_path, is_safe_path
from semantic_search.security.secrets import SecretsScanner, is_safe_environment
from semantic_search.security.errors import (
    SecurityError,
    PathTraversalError,
    InputValidationError,
    UnsafePathError,
    SecretDetectedError,
)

__all__ = [
    # Path validation
    "PathValidator",
    "resolve_path",
    "is_safe_path",
    # Input validation
    "InputValidator",
    "sanitize_query",
    # Secrets management
    "SecretsScanner",
    "is_safe_environment",
    # Exceptions
    "SecurityError",
    "PathTraversalError",
    "InputValidationError",
    "UnsafePathError",
    "SecretDetectedError",
]
