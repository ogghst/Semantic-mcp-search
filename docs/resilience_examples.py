"""
Examples demonstrating resilience patterns usage.

This file shows how to use the error handling and resilience patterns
in the semantic search MCP server.
"""

from semantic_search.errors import (
    SemanticSearchError,
    IndexingError,
    ChunkingError,
    EmbeddingError,
    VectorStoreError,
    SearchError,
    ConfigurationError,
    TimeoutError,
    CircuitBreakerOpenError,
)
from semantic_search.resilience import (
    CircuitBreaker,
    CircuitBreakerConfig,
    RetryDecorator,
    RetryConfig,
    retry,
    with_timeout,
    GracefulDegradation,
    combine_resilience,
)


# ============================================================================
# Example 1: Basic Error Handling
# ============================================================================

def process_file(filepath: str):
    """Example: Basic error handling with custom exceptions."""
    try:
        # File processing logic here
        if not filepath.endswith(('.py', '.js', '.ts')):
            raise ChunkingError(
                f"Unsupported file type: {filepath}",
                file_path=filepath,
                language="unknown"
            )

        # Process file...
        return {"status": "success", "chunks": 5}

    except ChunkingError as e:
        # Handle chunking-specific errors
        print(f"Chunking failed: {e}")
        print(f"Error code: {e.error_code}")
        print(f"Details: {e.details}")
        raise

    except SemanticSearchError as e:
        # Handle all semantic search errors
        print(f"Semantic search error: {e}")
        raise


# ============================================================================
# Example 2: Retry Logic
# ============================================================================

# Example 2a: Using the retry decorator
@retry(max_retries=3, base_delay=1.0, exceptions=(ConnectionError,))
def fetch_from_api(endpoint: str):
    """Retries 3 times with exponential backoff on ConnectionError."""
    # API call that might fail temporarily
    response = make_api_call(endpoint)
    return response


def make_api_call(endpoint: str):
    """Simulated API call that might fail."""
    # In real usage, this would be an actual API call
    pass


# Example 2b: Using RetryDecorator class with custom config
retry_config = RetryConfig(
    max_retries=5,
    base_delay=2.0,
    max_delay=60.0,
    jitter=True,
    jitter_factor=0.1
)

retry_with_jitter = RetryDecorator(
    config=retry_config,
    exceptions=(EmbeddingError, ConnectionError)
)


@retry_with_jitter
def generate_embeddings(text: str):
    """Generate embeddings with retry and jitter."""
    # Embedding generation that might fail
    if len(text) > 10000:
        raise EmbeddingError(
            "Text too long for embedding model",
            provider="openai",
            model="text-embedding-ada-002"
        )
    return [0.1] * 1536


# ============================================================================
# Example 3: Circuit Breaker Pattern
# ============================================================================

# Example 3a: Using circuit breaker to protect external service
embedding_breaker = CircuitBreaker(
    service_name="embedding_service",
    config=CircuitBreakerConfig(
        failure_threshold=5,
        success_threshold=2,
        timeout_seconds=60.0
    ),
    exceptions=(EmbeddingError, ConnectionError, TimeoutError)
)


@embedding_breaker
def call_embedding_api(text: str):
    """Protected embedding API call."""
    # This will be blocked if circuit is open
    embedding = make_embedding_request(text)
    return embedding


def make_embedding_request(text: str):
    """Simulated embedding API request."""
    pass


# Example 3b: Manually using circuit breaker
vector_store_breaker = CircuitBreaker(
    service_name="vector_store",
    config=CircuitBreakerConfig(
        failure_threshold=3,
        timeout_seconds=30.0
    )
)


def query_with_breaker(query_vector: list):
    """Query vector store with circuit breaker protection."""
    try:
        result = vector_store_breaker.call(
            perform_vector_query,
            query_vector
        )
        return result
    except CircuitBreakerOpenError as e:
        # Circuit is open, service unavailable
        print(f"Vector store temporarily unavailable: {e}")
        print(f"Retry after {e.details['retry_after_seconds']:.1f} seconds")
        # Could return cached results or fallback
        return None


def perform_vector_query(query_vector: list):
    """Actual vector query implementation."""
    pass


# ============================================================================
# Example 4: Timeout Handling
# ============================================================================

# Example 4a: Adding timeout to operations
@with_timeout(30.0)
def slow_indexing_operation(path: str):
    """Indexing operation that must complete within 30 seconds."""
    # Long-running indexing operation
    index_files(path)
    return {"indexed_files": 100}


def index_files(path: str):
    """Simulated file indexing."""
    pass


# Example 4b: Timeout with custom callback
def timeout_handler():
    """Called when timeout occurs."""
    print("Operation timed out, logging for monitoring...")
    log_timeout_event()


def log_timeout_event():
    """Log timeout event."""
    pass


@with_timeout(10.0, on_timeout=timeout_handler)
def vector_store_operation():
    """Vector store operation with 10s timeout and callback."""
    # Operation that should complete quickly
    pass


# ============================================================================
# Example 5: Graceful Degradation
# ============================================================================

# Example 5a: Fallback to cache on failure
cache = {}


def get_from_cache(key: str):
    """Get value from cache."""
    return cache.get(key)


def generate_cache_key(query: str, filters: dict):
    """Generate cache key."""
    return f"{query}:{filters}"


@GracefulDegradation.fallback_to_cache(
    primary_func=None,  # Will use the wrapped function
    cache_getter=get_from_cache,
    cache_key_func=lambda query: f"search:{query}"
)
def search_with_cache_fallback(query: str):
    """Search that falls back to cache on failure."""
    results = perform_search(query)
    return results


def perform_search(query: str):
    """Actual search implementation."""
    pass


# Example 5b: Return partial results on error
def partial_results_factory(error):
    """Create partial results when search fails."""
    return {
        "results": [],
        "partial": True,
        "error": str(error),
        "message": "Search returned partial results due to error"
    }


@GracefulDegradation.return_partial_on_error(
    partial_value_factory=partial_results_factory
)
def search_with_partial_results(query: str, path_filter: str = None):
    """Search that returns partial results on non-critical errors."""
    # Search implementation that might encounter non-critical errors
    all_results = []

    # Search multiple paths, continue if one fails
    if path_filter:
        results = search_path(path_filter, query)
        all_results.extend(results)

    return {"results": all_results, "partial": False}


def search_path(path: str, query: str):
    """Search a specific path."""
    pass


# Example 5c: Continue on non-critical errors
@GracefulDegradation.continue_on_error(error_types=(ChunkingError, IndexingError))
def process_file_batch(files: list):
    """Process batch of files, continuing on individual failures."""
    results = []
    for file in files:
        result = process_single_file(file)
        if result is not None:  # None indicates error was caught
            results.append(result)
    return results


def process_single_file(filepath: str):
    """Process a single file."""
    pass


# ============================================================================
# Example 6: Combining Multiple Patterns
# ============================================================================

# Example 6a: Full resilience stack
search_breaker = CircuitBreaker(
    service_name="search_service",
    config=CircuitBreakerConfig(failure_threshold=5)
)


@combine_resilience(
    search_breaker,  # Circuit breaker (outermost)
    retry(max_retries=3, base_delay=1.0, exceptions=(VectorStoreError,)),  # Retry
    with_timeout(30.0)  # Timeout (innermost)
)
def resilient_search(query: str):
    """Search with full resilience: circuit breaker + retry + timeout."""
    # This function is protected by all three patterns
    results = execute_search(query)
    return results


def execute_search(query: str):
    """Actual search implementation."""
    pass


# Example 6b: Embedding service with full resilience
embedding_breaker = CircuitBreaker(
    service_name="embedding_service",
    config=CircuitBreakerConfig(
        failure_threshold=3,
        timeout_seconds=60.0
    )
)


@combine_resilience(
    embedding_breaker,
    retry(max_retries=3, base_delay=2.0, exceptions=(EmbeddingError, TimeoutError)),
    with_timeout(30.0)
)
def resilient_embedding(text: str):
    """Generate embeddings with full resilience."""
    embedding = call_embedding_model(text)
    return embedding


def call_embedding_model(text: str):
    """Actual embedding model call."""
    pass


# ============================================================================
# Example 7: Configuration Integration
# ============================================================================

from semantic_search.config import get_settings

settings = get_settings()

# Create retry config from settings
retry_from_config = RetryDecorator(
    config=RetryConfig(
        max_retries=settings.resilience.retry_max_attempts,
        base_delay=settings.resilience.retry_base_delay,
        max_delay=settings.resilience.retry_max_delay,
        jitter=settings.resilience.retry_jitter,
        jitter_factor=settings.resilience.retry_jitter_factor
    ),
    exceptions=(EmbeddingError, VectorStoreError, TimeoutError)
)


# Create circuit breaker from settings
breaker_from_config = CircuitBreaker(
    service_name="configured_service",
    config=CircuitBreakerConfig(
        failure_threshold=settings.resilience.circuit_breaker_failure_threshold,
        success_threshold=settings.resilience.circuit_breaker_success_threshold,
        timeout_seconds=settings.resilience.circuit_breaker_timeout
    )
)


# ============================================================================
# Example 8: Monitoring and Statistics
# ============================================================================

def monitor_circuit_breaker(breaker: CircuitBreaker):
    """Monitor circuit breaker health."""
    stats = breaker.get_stats()

    print(f"Circuit Breaker: {stats['service_name']}")
    print(f"  State: {stats['state']}")
    print(f"  Total Requests: {stats['total_requests']}")
    print(f"  Failures: {stats['total_failures']}")
    print(f"  Opened Count: {stats['opened_count']}")

    if stats['state'] == 'open':
        print(f"  ⚠️  Circuit is OPEN! Blocking requests...")
        print(f"  Time in current state: {stats['time_since_state_change']:.1f}s")
    elif stats['state'] == 'half_open':
        print(f"  ⚠️  Circuit is HALF_OPEN, testing recovery...")
    else:
        print(f"  ✓ Circuit is CLOSED, normal operation")


def log_failure_metrics(error: SemanticSearchError, operation: str):
    """Log failure metrics for monitoring."""
    print(f"Failure in {operation}:")
    print(f"  Error Code: {error.error_code}")
    print(f"  Message: {error.message}")
    print(f"  Details: {error.details}")

    # In production, send to monitoring system
    # monitoring_service.increment(f"errors.{error.error_code}")
    # monitoring_service.increment(f"operations.{operation}.failures")


# ============================================================================
# Example 9: Real-World Usage Pattern
# ============================================================================

class SemanticSearchService:
    """Example service using resilience patterns."""

    def __init__(self):
        # Create circuit breakers for different services
        self.embedding_breaker = CircuitBreaker(
            "embedding_service",
            config=CircuitBreakerConfig(failure_threshold=5, timeout_seconds=60)
        )

        self.vector_store_breaker = CircuitBreaker(
            "vector_store",
            config=CircuitBreakerConfig(failure_threshold=3, timeout_seconds=30)
        )

        # Create retry decorators
        self.embedding_retry = retry(
            max_retries=3,
            base_delay=1.0,
            exceptions=(EmbeddingError, TimeoutError)
        )

    def search(self, query: str, max_results: int = 10):
        """Execute search with full resilience."""
        try:
            # Generate query embedding with resilience
            embedding = self._get_embedding(query)

            # Search vector store with resilience
            results = self._search_vector_store(embedding, max_results)

            return results

        except SemanticSearchError as e:
            # Handle and log error
            print(f"Search failed: {e}")
            # Could return cached results or fallback
            return self._get_cached_results(query)

    @combine_resilience(
        None,  # Will use self.embedding_breaker
        retry(max_retries=3, base_delay=1.0, exceptions=(EmbeddingError,)),
        with_timeout(30.0)
    )
    def _get_embedding(self, text: str):
        """Get embedding with retry and timeout."""
        # Protected by circuit breaker decorator
        return generate_embeddings(text)

    @combine_resilience(
        None,  # Will use self.vector_store_breaker
        retry(max_retries=2, base_delay=0.5, exceptions=(VectorStoreError,)),
        with_timeout(10.0)
    )
    def _search_vector_store(self, embedding: list, max_results: int):
        """Search vector store with resilience."""
        return query_vector_store(embedding, max_results)

    def _get_cached_results(self, query: str):
        """Fallback to cached results."""
        return {"results": [], "cached": True}


def generate_embeddings(text: str):
    """Generate embeddings."""
    pass


def query_vector_store(embedding: list, max_results: int):
    """Query vector store."""
    pass


# ============================================================================
# Usage Examples
# ============================================================================

if __name__ == "__main__":
    # Example 1: Basic usage
    print("Example 1: Basic Error Handling")
    try:
        process_file("test.py")
    except ChunkingError as e:
        print(f"Caught: {e}")

    # Example 2: Check circuit breaker health
    print("\nExample 2: Circuit Breaker Health")
    monitor_circuit_breaker(embedding_breaker)

    # Example 3: Using the service
    print("\nExample 3: Full Service Usage")
    service = SemanticSearchService()
    # results = service.search("how to handle authentication?")
    # print(f"Found {len(results['results'])} results")

    print("\n✓ All examples completed successfully!")
