"""
Custom exceptions for Semantic Search MCP Server.

Provides a hierarchy of exceptions with error codes and helpful messages
for robust error handling throughout the application.
"""

from typing import Optional, Dict, Any


class SemanticSearchError(Exception):
    """
    Base exception for all semantic search errors.

    Attributes:
        message (str): Human-readable error message
        error_code (str): Machine-readable error code
        details (Dict[str, Any]): Additional error context
    """

    def __init__(
        self,
        message: str,
        error_code: str = "SEMANTIC_SEARCH_ERROR",
        details: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.error_code = error_code
        self.details = details or {}
        super().__init__(self.message)

    def __str__(self) -> str:
        if self.details:
            return f"[{self.error_code}] {self.message} - Details: {self.details}"
        return f"[{self.error_code}] {self.message}"

    def to_dict(self) -> Dict[str, Any]:
        """Convert exception to dictionary for API responses."""
        return {
            "error_code": self.error_code,
            "message": self.message,
            "details": self.details
        }


class IndexingError(SemanticSearchError):
    """
    Errors during the indexing process.

    Raised when:
    - File scanning fails
    - Merkle tree computation fails
    - File reading/parsing fails
    - Index update operations fail
    """

    def __init__(
        self,
        message: str,
        file_path: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        error_details = details or {}
        if file_path:
            error_details["file_path"] = file_path
        super().__init__(
            message,
            error_code="INDEXING_ERROR",
            details=error_details
        )


class ChunkingError(SemanticSearchError):
    """
    Errors during document chunking.

    Raised when:
    - File parsing fails
    - Language detection fails
    - AST parsing errors occur
    - Chunk size limits are exceeded
    """

    def __init__(
        self,
        message: str,
        file_path: Optional[str] = None,
        language: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        error_details = details or {}
        if file_path:
            error_details["file_path"] = file_path
        if language:
            error_details["language"] = language
        super().__init__(
            message,
            error_code="CHUNKING_ERROR",
            details=error_details
        )


class EmbeddingError(SemanticSearchError):
    """
    Errors during embedding generation.

    Raised when:
    - Embedding API calls fail
    - Model loading fails
    - Embedding dimension mismatches
    - Batch processing fails
    """

    def __init__(
        self,
        message: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        error_details = details or {}
        if provider:
            error_details["provider"] = provider
        if model:
            error_details["model"] = model
        super().__init__(
            message,
            error_code="EMBEDDING_ERROR",
            details=error_details
        )


class VectorStoreError(SemanticSearchError):
    """
    Errors during vector store operations.

    Raised when:
    - Database connection fails
    - Vector insert/delete operations fail
    - Query execution fails
    - Collection management fails
    """

    def __init__(
        self,
        message: str,
        operation: Optional[str] = None,
        collection: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        error_details = details or {}
        if operation:
            error_details["operation"] = operation
        if collection:
            error_details["collection"] = collection
        super().__init__(
            message,
            error_code="VECTOR_STORE_ERROR",
            details=error_details
        )


class SearchError(SemanticSearchError):
    """
    Errors during search operations.

    Raised when:
    - Query embedding fails
    - Similarity search fails
    - Result ranking fails
    - No results found (when required)
    """

    def __init__(
        self,
        message: str,
        query: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        error_details = details or {}
        if query:
            error_details["query"] = query[:100] + "..." if len(query) > 100 else query
        super().__init__(
            message,
            error_code="SEARCH_ERROR",
            details=error_details
        )


class ConfigurationError(SemanticSearchError):
    """
    Errors in configuration or settings.

    Raised when:
    - Invalid environment variables
    - Missing required configuration
    - Invalid configuration values
    - Configuration file parsing fails
    """

    def __init__(
        self,
        message: str,
        setting_key: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        error_details = details or {}
        if setting_key:
            error_details["setting_key"] = setting_key
        super().__init__(
            message,
            error_code="CONFIGURATION_ERROR",
            details=error_details
        )


class TimeoutError(SemanticSearchError):
    """
    Errors when operations exceed time limits.

    Raised when:
    - API calls timeout
    - File operations timeout
    - Indexing operations timeout
    - Search queries timeout
    """

    def __init__(
        self,
        message: str,
        operation: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        error_details = details or {}
        if operation:
            error_details["operation"] = operation
        if timeout_seconds:
            error_details["timeout_seconds"] = timeout_seconds
        super().__init__(
            message,
            error_code="TIMEOUT_ERROR",
            details=error_details
        )


class FileWatcherError(SemanticSearchError):
    """
    Errors during file system watching.

    Raised when:
    - Watcher initialization fails
    - Event processing fails
    - Directory watching fails
    """

    def __init__(
        self,
        message: str,
        watch_path: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        error_details = details or {}
        if watch_path:
            error_details["watch_path"] = watch_path
        super().__init__(
            message,
            error_code="FILE_WATCHER_ERROR",
            details=error_details
        )


class ValidationError(SemanticSearchError):
    """
    Errors during input/output validation.

    Raised when:
    - Invalid input parameters
    - Schema validation fails
    - Type checking fails
    """

    def __init__(
        self,
        message: str,
        field: Optional[str] = None,
        value: Optional[Any] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        error_details = details or {}
        if field:
            error_details["field"] = field
        if value is not None:
            error_details["value"] = str(value)[:100]
        super().__init__(
            message,
            error_code="VALIDATION_ERROR",
            details=error_details
        )


class CircuitBreakerOpenError(SemanticSearchError):
    """
    Raised when circuit breaker is open and operations are blocked.

    This is a special error that indicates the service is temporarily
    unavailable due to repeated failures. The operation might succeed
    if retried after the circuit breaker resets.
    """

    def __init__(
        self,
        message: str = "Circuit breaker is open. Service temporarily unavailable.",
        service: Optional[str] = None,
        retry_after: Optional[float] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        error_details = details or {}
        if service:
            error_details["service"] = service
        if retry_after:
            error_details["retry_after_seconds"] = retry_after
        super().__init__(
            message,
            error_code="CIRCUIT_BREAKER_OPEN",
            details=error_details
        )


class RetryExhaustedError(SemanticSearchError):
    """
    Raised when all retry attempts are exhausted.

    This indicates that an operation was attempted multiple times
    but failed consistently. Contains information about the
    underlying errors.
    """

    def __init__(
        self,
        message: str,
        attempts: int,
        last_error: Optional[Exception] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        error_details = details or {}
        error_details["attempts"] = attempts
        if last_error:
            error_details["last_error"] = str(last_error)
            error_details["last_error_type"] = type(last_error).__name__
        super().__init__(
            message,
            error_code="RETRY_EXHAUSTED",
            details=error_details
        )


class CacheError(SemanticSearchError):
    """
    Errors during caching operations.

    Raised when:
    - Cache storage fails
    - Cache retrieval fails
    - Cache invalidation fails
    """

    def __init__(
        self,
        message: str,
        cache_key: Optional[str] = None,
        operation: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        error_details = details or {}
        if cache_key:
            error_details["cache_key"] = cache_key
        if operation:
            error_details["operation"] = operation
        super().__init__(
            message,
            error_code="CACHE_ERROR",
            details=error_details
        )
