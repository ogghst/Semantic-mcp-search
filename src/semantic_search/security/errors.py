"""
Security-related exceptions for Semantic MCP Search.

Provides specific exception types for different security violations
to enable proper error handling and logging.
"""


class SecurityError(Exception):
    """
    Base exception for all security-related errors.

    All security exceptions inherit from this class, allowing
    broad exception handling for security violations.

    Attributes:
        message: Human-readable error description.
        details: Optional dictionary with additional context.
    """

    def __init__(self, message: str, details: dict | None = None) -> None:
        """
        Initialize security error.

        Args:
            message: Error description.
            details: Optional additional context (sanitized before logging).
        """
        self.message = message
        self.details = details or {}
        super().__init__(self.message)

    def __str__(self) -> str:
        """Return error message without sensitive details."""
        return self.message

    def log_safe(self) -> str:
        """
        Return a log-safe version of the error.

        Removes any sensitive information from details before logging.

        Returns:
            Sanitized error message safe for logs.
        """
        if not self.details:
            return self.message

        # Sanitize details (remove paths, secrets, etc.)
        safe_details = {}
        for key, value in self.details.items():
            if "path" in key.lower():
                safe_details[key] = "<path removed>"
            elif "secret" in key.lower() or "key" in key.lower() or "token" in key.lower():
                safe_details[key] = "<redacted>"
            else:
                safe_details[key] = str(value)[:100]  # Truncate long values

        return f"{self.message} - Details: {safe_details}"


class PathTraversalError(SecurityError):
    """
    Raised when path traversal attack is detected.

    This occurs when input contains patterns like "../" or attempts
    to escape the allowed directory structure.

    Example:
        >>> raise PathTraversalError("Path traversal detected: ../../etc/passwd")
    """

    def __init__(self, message: str, path: str | None = None) -> None:
        """
        Initialize path traversal error.

        Args:
            message: Error description.
            path: The malicious path (sanitized in logs).
        """
        details = {"path": path} if path else None
        super().__init__(message, details=details)


class UnsafePathError(SecurityError):
    """
    Raised when a path is outside allowed directories.

    This occurs when a validated path attempts to access files
    outside the configured sandbox/allowed directories.

    Example:
        >>> raise UnsafePathError(
        ...     "Path /etc/passwd is outside allowed directories",
        ...     path="/etc/passwd",
        ...     allowed_dirs=["/home/user/project"]
        ... )
    """

    def __init__(
        self,
        message: str,
        path: str | None = None,
        allowed_dirs: list[str] | None = None,
    ) -> None:
        """
        Initialize unsafe path error.

        Args:
            message: Error description.
            path: The unsafe path (sanitized in logs).
            allowed_dirs: List of allowed directories.
        """
        details = {}
        if path:
            details["path"] = path
        if allowed_dirs:
            details["allowed_dirs_count"] = len(allowed_dirs)
        super().__init__(message, details=details)


class InputValidationError(SecurityError):
    """
    Raised when input validation fails.

    This occurs when user input violates security constraints,
    such as size limits, invalid characters, or malformed data.

    Example:
        >>> raise InputValidationError(
        ...     "Query exceeds maximum length",
        ...     field="query",
        ...     max_length=1000,
        ...     actual_length=5000
        ... )
    """

    def __init__(
        self,
        message: str,
        field: str | None = None,
        value: str | None = None,
        constraint: str | None = None,
    ) -> None:
        """
        Initialize input validation error.

        Args:
            message: Error description.
            field: The field that failed validation.
            value: The invalid value (sanitized in logs).
            constraint: The constraint that was violated.
        """
        details = {}
        if field:
            details["field"] = field
        if value:
            details["value_length"] = len(str(value))
        if constraint:
            details["constraint"] = constraint
        super().__init__(message, details=details)


class SecretDetectedError(SecurityError):
    """
    Raised when a potential secret is detected in input.

    This occurs when input patterns match known secret formats
    (API keys, tokens, passwords, etc.).

    Example:
        >>> raise SecretDetectedError(
        ...     "Potential API key detected",
        ...     secret_type="api_key",
        ...     pattern="sk-"
        ... )
    """

    def __init__(
        self,
        message: str,
        secret_type: str | None = None,
        pattern: str | None = None,
    ) -> None:
        """
        Initialize secret detected error.

        Args:
            message: Error description.
            secret_type: Type of secret detected (e.g., "api_key", "jwt").
            pattern: The pattern that matched (sanitized).
        """
        details = {}
        if secret_type:
            details["secret_type"] = secret_type
        if pattern:
            details["pattern_matched"] = True
        super().__init__(message, details=details)


class ChunkSizeError(SecurityError):
    """
    Raised when chunk size parameters are invalid or potentially dangerous.

    This prevents DoS attacks through extremely large or malformed chunk sizes.

    Example:
        >>> raise ChunkSizeError(
        ...     "Chunk size exceeds maximum",
        ...     chunk_size=10000000,
        ...     max_size=100000
        ... )
    """

    def __init__(
        self,
        message: str,
        chunk_size: int | None = None,
        max_size: int | None = None,
    ) -> None:
        """
        Initialize chunk size error.

        Args:
            message: Error description.
            chunk_size: The invalid chunk size.
            max_size: The maximum allowed size.
        """
        details = {}
        if chunk_size is not None:
            details["chunk_size"] = chunk_size
        if max_size is not None:
            details["max_size"] = max_size
        super().__init__(message, details=details)
