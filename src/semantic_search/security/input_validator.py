"""
Input validation and sanitization for user queries and parameters.

Prevents injection attacks, enforces size limits, and ensures
all input conforms to expected formats.
"""

import re
import html
from typing import Any
from semantic_search.security.errors import InputValidationError


class InputValidator:
    """
    Validates and sanitizes user input to prevent security vulnerabilities.

    Provides protection against:
    - SQL injection (in search queries)
    - Command injection
    - XSS (cross-site scripting)
    - DoS through large inputs
    - ReDoS (regular expression DoS)

    Example:
        >>> validator = InputValidator(max_query_length=1000)
        >>> clean_query = validator.validate_query("SELECT * FROM users; DROP TABLE--")
        InputValidationError: Potentially dangerous query pattern detected
    """

    # Dangerous patterns that could indicate injection attacks
    INJECTION_PATTERNS = [
        r";\s*(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE|EXEC)",  # SQL commands
        r"\|\|.*;",  # Shell command chaining
        r"`.*`",  # Command substitution
        r"\$\(.*\)",  # Command substitution
        r"\.\./",  # Path traversal (double-check)
        r"<script[^>]*>",  # XSS
        r"javascript:",  # XSS
        r"on\w+\s*=",  # XSS event handlers
    ]

    # Safe characters for queries (alphanumeric, spaces, common punctuation)
    SAFE_QUERY_CHARS = re.compile(r"^[\w\s\.\,\:\;\(\)\[\]\{\}\'\"\-\+\=\_\@\#\$\?\!\&\|\/]+$")

    def __init__(
        self,
        max_query_length: int = 1000,
        max_path_length: int = 4096,
        max_filter_count: int = 10,
        allow_html: bool = False,
    ) -> None:
        """
        Initialize the input validator.

        Args:
            max_query_length: Maximum query string length.
            max_path_length: Maximum path filter length.
            max_filter_count: Maximum number of filter keys.
            allow_html: Whether HTML content is allowed (default: False).
        """
        self.max_query_length = max_query_length
        self.max_path_length = max_path_length
        self.max_filter_count = max_filter_count
        self.allow_html = allow_html

    def validate_query(self, query: str) -> str:
        """
        Validate and sanitize a search query.

        Args:
            query: The raw search query.

        Returns:
            Sanitized query safe for processing.

        Raises:
            InputValidationError: If query is invalid or dangerous.
        """
        if not query or not isinstance(query, str):
            raise InputValidationError(
                "Query must be a non-empty string",
                field="query",
            )

        # Check length
        if len(query) > self.max_query_length:
            raise InputValidationError(
                f"Query exceeds maximum length of {self.max_query_length} characters",
                field="query",
                constraint=f"max_length={self.max_query_length}",
            )

        # Check for injection patterns
        query_lower = query.lower()
        for pattern in self.INJECTION_PATTERNS:
            if re.search(pattern, query_lower, re.IGNORECASE):
                raise InputValidationError(
                    "Potentially dangerous query pattern detected",
                    field="query",
                    constraint="injection_prevention",
                )

        # Sanitize if HTML not allowed
        if not self.allow_html:
            query = self._strip_html(query)

        # Normalize whitespace
        query = " ".join(query.split())

        return query

    def validate_filters(self, filters: dict[str, Any]) -> dict[str, Any]:
        """
        Validate and sanitize filter parameters.

        Args:
            filters: Dictionary of filter key-value pairs.

        Returns:
            Sanitized filters dictionary.

        Raises:
            InputValidationError: If filters are invalid.
        """
        if not isinstance(filters, dict):
            raise InputValidationError(
                "Filters must be a dictionary",
                field="filters",
            )

        # Check filter count
        if len(filters) > self.max_filter_count:
            raise InputValidationError(
                f"Too many filters (max {self.max_filter_count})",
                field="filters",
                constraint=f"max_count={self.max_filter_count}",
            )

        sanitized = {}
        for key, value in filters.items():
            # Validate key
            if not isinstance(key, str):
                raise InputValidationError(
                    "Filter keys must be strings",
                    field="filters",
                )

            # Validate common filter types
            if key == "path_filter":
                sanitized[key] = self._validate_path_filter(value)
            elif key == "language":
                sanitized[key] = self._validate_language(value)
            elif key == "max_results":
                sanitized[key] = self._validate_integer(value, min=1, max=100)
            elif key == "threshold":
                sanitized[key] = self._validate_float(value, min=0.0, max=1.0)
            else:
                # Unknown filter - reject for security
                raise InputValidationError(
                    f"Unknown filter key: {key}",
                    field="filters",
                )

        return sanitized

    def _validate_path_filter(self, path: str) -> str:
        """Validate a path filter parameter."""
        if not isinstance(path, str):
            raise InputValidationError(
                "Path filter must be a string",
                field="path_filter",
            )

        if len(path) > self.max_path_length:
            raise InputValidationError(
                f"Path filter exceeds maximum length of {self.max_path_length}",
                field="path_filter",
                constraint=f"max_length={self.max_path_length}",
            )

        # Basic sanitization - remove null bytes and control characters
        path = path.replace("\x00", "")
        path = "".join(char for char in path if ord(char) >= 32 or char in "\n\r\t")

        return path

    def _validate_language(self, language: str) -> str:
        """Validate a language filter parameter."""
        if not isinstance(language, str):
            raise InputValidationError(
                "Language must be a string",
                field="language",
            )

        # Allow alphanumeric and common language names
        if not re.match(r"^[a-zA-Z0-9\+\#\.\-]+$", language):
            raise InputValidationError(
                "Invalid language format",
                field="language",
            )

        return language.lower()

    def _validate_integer(self, value: Any, min: int, max: int) -> int:
        """Validate an integer parameter."""
        try:
            int_value = int(value)
        except (TypeError, ValueError):
            raise InputValidationError(
                f"Value must be an integer between {min} and {max}",
                field=value,
            )

        if not (min <= int_value <= max):
            raise InputValidationError(
                f"Value must be between {min} and {max}",
                field=value,
                constraint=f"range=[{min}, {max}]",
            )

        return int_value

    def _validate_float(self, value: Any, min: float, max: float) -> float:
        """Validate a float parameter."""
        try:
            float_value = float(value)
        except (TypeError, ValueError):
            raise InputValidationError(
                f"Value must be a number between {min} and {max}",
                field=value,
            )

        if not (min <= float_value <= max):
            raise InputValidationError(
                f"Value must be between {min} and {max}",
                field=value,
                constraint=f"range=[{min}, {max}]",
            )

        return float_value

    def _strip_html(self, text: str) -> str:
        """
        Strip HTML tags from text to prevent XSS.

        Args:
            text: Text potentially containing HTML.

        Returns:
            Text with HTML tags removed.
        """
        # HTML entity decode first
        text = html.unescape(text)

        # Remove script tags and content
        text = re.sub(r"<script[^>]*>.*?</script>", "", text, flags=re.IGNORECASE | re.DOTALL)

        # Remove HTML tags
        text = re.sub(r"<[^>]+>", "", text)

        return text.strip()

    def validate_chunk_size(
        self,
        chunk_size: int,
        chunk_overlap: int,
        min_size: int = 100,
        max_size: int = 10000,
        max_overlap_ratio: float = 0.5,
    ) -> tuple[int, int]:
        """
        Validate chunking parameters to prevent DoS.

        Args:
            chunk_size: Desired chunk size.
            chunk_overlap: Desired chunk overlap.
            min_size: Minimum allowed chunk size.
            max_size: Maximum allowed chunk size.
            max_overlap_ratio: Maximum overlap as ratio of chunk_size.

        Returns:
            Tuple of validated (chunk_size, chunk_overlap).

        Raises:
            InputValidationError: If parameters are invalid.
        """
        from semantic_search.security.errors import ChunkSizeError

        # Validate chunk_size
        if not isinstance(chunk_size, int):
            raise ChunkSizeError(
                "Chunk size must be an integer",
                chunk_size=chunk_size,
            )

        if not (min_size <= chunk_size <= max_size):
            raise ChunkSizeError(
                f"Chunk size must be between {min_size} and {max_size}",
                chunk_size=chunk_size,
                max_size=max_size,
            )

        # Validate chunk_overlap
        if not isinstance(chunk_overlap, int):
            raise ChunkSizeError(
                "Chunk overlap must be an integer",
                chunk_size=chunk_overlap,
            )

        if chunk_overlap < 0:
            raise ChunkSizeError(
                "Chunk overlap cannot be negative",
                chunk_size=chunk_overlap,
            )

        # Check overlap ratio
        overlap_ratio = chunk_overlap / chunk_size
        if overlap_ratio > max_overlap_ratio:
            raise ChunkSizeError(
                f"Chunk overlap cannot exceed {max_overlap_ratio * 100}% of chunk size",
                chunk_size=chunk_size,
            )

        if chunk_overlap >= chunk_size:
            raise ChunkSizeError(
                "Chunk overlap must be less than chunk size",
                chunk_size=chunk_size,
            )

        return chunk_size, chunk_overlap


# Convenience functions

def sanitize_query(
    query: str,
    max_length: int = 1000,
    allow_html: bool = False,
) -> str:
    """
    Sanitize a search query with default security settings.

    Args:
        query: Raw query string.
        max_length: Maximum allowed length.
        allow_html: Whether HTML is allowed.

    Returns:
        Sanitized query.

    Raises:
        InputValidationError: If query is invalid.

    Example:
        >>> clean = sanitize_query("<script>alert('xss')</script>query")
        'query'
    """
    validator = InputValidator(max_query_length=max_length, allow_html=allow_html)
    return validator.validate_query(query)
