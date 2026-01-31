# Error Handling and Resilience Patterns

This document describes the comprehensive error handling and resilience patterns implemented in the Semantic Search MCP Server.

## Table of Contents

1. [Overview](#overview)
2. [Custom Exceptions](#custom-exceptions)
3. [Retry Logic](#retry-logic)
4. [Circuit Breaker Pattern](#circuit-breaker-pattern)
5. [Timeout Handling](#timeout-handling)
6. [Graceful Degradation](#graceful-degradation)
7. [Configuration](#configuration)
8. [Usage Examples](#usage-examples)
9. [Testing](#testing)

---

## Overview

The resilience system provides multiple layers of protection against failures:

- **Custom Exceptions**: Hierarchical exception structure with error codes
- **Retry Logic**: Exponential backoff with jitter to prevent thundering herd
- **Circuit Breaker**: Prevents cascading failures by temporarily disabling failing services
- **Timeouts**: Configurable timeouts for all operations
- **Graceful Degradation**: Fallback strategies when services fail

---

## Custom Exceptions

### Exception Hierarchy

```
SemanticSearchError (base)
├── IndexingError
├── ChunkingError
├── EmbeddingError
├── VectorStoreError
├── SearchError
├── ConfigurationError
├── TimeoutError
├── FileWatcherError
├── ValidationError
├── CircuitBreakerOpenError
├── RetryExhaustedError
└── CacheError
```

### Exception Features

All exceptions include:
- **message**: Human-readable error description
- **error_code**: Machine-readable error code
- **details**: Additional context (file paths, operation names, etc.)
- **to_dict()**: Convert to dictionary for API responses

### Usage Examples

```python
from semantic_search.errors import ChunkingError

# Raising a chunking error
raise ChunkingError(
    "Failed to parse Python AST",
    file_path="src/main.py",
    language="python",
    details={"line_number": 42}
)

# Catching and handling
try:
    process_file("src/main.py")
except ChunkingError as e:
    print(f"Error code: {e.error_code}")
    print(f"Details: {e.details}")
    # Handle chunking-specific error
except SemanticSearchError as e:
    # Catch all semantic search errors
    print(f"Error: {e}")
```

---

## Retry Logic

### Features

- **Exponential Backoff**: Delay increases exponentially with each retry
- **Jitter**: Random variation to prevent thundering herd problem
- **Selective Retry**: Only retry on specific exception types
- **Configurable**: Max retries, delays, and backoff base
- **Async Support**: Works with both sync and async functions

### Basic Usage

```python
from semantic_search.resilience import retry

@retry(max_retries=3, base_delay=1.0, exceptions=(ConnectionError,))
def fetch_data(url):
    response = requests.get(url)
    return response.json()
```

### Advanced Configuration

```python
from semantic_search.resilience import RetryDecorator, RetryConfig

config = RetryConfig(
    max_retries=5,
    base_delay=2.0,
    max_delay=60.0,
    exponential_base=2.0,
    jitter=True,
    jitter_factor=0.1
)

retry_decorator = RetryDecorator(
    config=config,
    exceptions=(EmbeddingError, ConnectionError)
)

@retry_decorator
def generate_embedding(text):
    return embedding_model.embed(text)
```

### Retry Progression

With `base_delay=1.0`, `exponential_base=2.0`, `jitter=True`:

- Attempt 1: Immediate
- Attempt 2: ~2s delay (1.0 * 2^1 ± jitter)
- Attempt 3: ~4s delay (1.0 * 2^2 ± jitter)
- Attempt 4: ~8s delay (1.0 * 2^3 ± jitter)

---

## Circuit Breaker Pattern

### What is Circuit Breaker?

The circuit breaker pattern prevents cascading failures by:
1. **CLOSED** (normal): Requests pass through normally
2. **OPEN** (failing): Requests fail immediately without calling service
3. **HALF_OPEN** (testing): Allow test requests to check if service recovered

### State Transitions

```
CLOSED ─[failures >= threshold]──> OPEN
  ↑                                │
  │                         [timeout elapsed]
  │                                ↓
  └───────[successes >= threshold]─┴─ HALF_OPEN
              ↑                        │
              └────[failure]────────────┘
```

### Basic Usage

```python
from semantic_search.resilience import CircuitBreaker, CircuitBreakerConfig

# Create circuit breaker
breaker = CircuitBreaker(
    service_name="embedding_service",
    config=CircuitBreakerConfig(
        failure_threshold=5,  # Open after 5 failures
        success_threshold=2,  # Close after 2 successes
        timeout_seconds=60    # Try again after 60s
    ),
    exceptions=(EmbeddingError, ConnectionError)
)

# Use as decorator
@breaker
def call_api():
    return external_service.call()

# Or call manually
try:
    result = breaker.call(risky_function, arg1, arg2)
except CircuitBreakerOpenError as e:
    print(f"Service unavailable: {e}")
    print(f"Retry after {e.details['retry_after_seconds']}s")
```

### Monitoring

```python
# Get circuit breaker statistics
stats = breaker.get_stats()
print(f"State: {stats['state']}")
print(f"Total requests: {stats['total_requests']}")
print(f"Failures: {stats['total_failures']}")
print(f"Opened count: {stats['opened_count']}")

# Reset manually
breaker.reset()
```

### Best Practices

1. **Use for external services**: API calls, database connections
2. **Tune thresholds**: Adjust based on service reliability
3. **Monitor state**: Log state changes for debugging
4. **Provide fallbacks**: Return cached results when open

---

## Timeout Handling

### Features

- **Configurable timeouts**: Per-operation timeout limits
- **Graceful handling**: Clear error messages
- **Callback support**: Execute code on timeout
- **Async/sync**: Works with both function types

### Basic Usage

```python
from semantic_search.resilience import with_timeout

@with_timeout(30.0)
def slow_operation():
    # Must complete within 30 seconds
    return process_large_dataset()
```

### With Callback

```python
def timeout_handler():
    print("Operation timed out!")
    log_timeout_event()

@with_timeout(10.0, on_timeout=timeout_handler)
def api_call():
    return external_api.fetch()
```

### Configuration Integration

```python
from semantic_search.config import get_settings

settings = get_settings()

@with_timeout(settings.resilience.embedding_timeout)
def generate_embedding(text):
    return embedding_model.embed(text)
```

---

## Graceful Degradation

### Strategies

1. **Fallback to Cache**: Use cached results when service fails
2. **Partial Results**: Return partial results on non-critical errors
3. **Continue on Error**: Process remaining items despite failures
4. **Default Values**: Return safe defaults instead of failing

### Fallback to Cache

```python
from semantic_search.resilience import GracefulDegradation

cache = {}

@GracefulDegradation.fallback_to_cache(
    primary_func=None,
    cache_getter=cache.get,
    cache_key_func=lambda query: f"search:{query}"
)
def search(query):
    return perform_search(query)

# On failure, returns cached results instead of raising
```

### Partial Results

```python
def partial_factory(error):
    return {
        "results": [],
        "partial": True,
        "error": str(error)
    }

@GracefulDegradation.return_partial_on_error(
    partial_value_factory=partial_factory
)
def process_batch(items):
    results = []
    for item in items:
        results.append(process_item(item))
    return results
```

### Continue on Error

```python
@GracefulDegradation.continue_on_error(
    error_types=(ChunkingError, IndexingError)
)
def process_file_batch(files):
    results = []
    for file in files:
        result = process_file(file)
        # Returns None on error, continues processing
        if result is not None:
            results.append(result)
    return results
```

---

## Configuration

### Environment Variables

```bash
# Retry configuration
RESILIENCE_RETRY_MAX_ATTEMPTS=3
RESILIENCE_RETRY_BASE_DELAY=1.0
RESILIENCE_RETRY_MAX_DELAY=60.0
RESILIENCE_RETRY_JITTER=true
RESILIENCE_RETRY_JITTER_FACTOR=0.1

# Circuit breaker configuration
RESILIENCE_CIRCUIT_BREAKER_ENABLED=true
RESILIENCE_CIRCUIT_BREAKER_FAILURE_THRESHOLD=5
RESILIENCE_CIRCUIT_BREAKER_SUCCESS_THRESHOLD=2
RESILIENCE_CIRCUIT_BREAKER_TIMEOUT=60.0

# Timeout configuration
RESILIENCE_DEFAULT_TIMEOUT=30.0
RESILIENCE_EMBEDDING_TIMEOUT=30.0
RESILIENCE_VECTOR_STORE_TIMEOUT=10.0
RESILIENCE_INDEXING_TIMEOUT=300.0

# Graceful degradation
RESILIENCE_ENABLE_GRACEFUL_DEGRADATION=true
RESILIENCE_FALLBACK_TO_CACHE=true
RESILIENCE_RETURN_PARTIAL_RESULTS=false

# Failure handling
RESILIENCE_CONTINUE_ON_NON_CRITICAL_ERRORS=true
RESILIENCE_LOG_ALL_FAILURES=true
```

### Programmatic Configuration

```python
from semantic_search.config import get_settings

settings = get_settings()

# Access resilience settings
max_retries = settings.resilience.retry_max_attempts
circuit_enabled = settings.resilience.circuit_breaker_enabled
default_timeout = settings.resilience.default_timeout
```

---

## Usage Examples

### Example 1: Embedding Service

```python
from semantic_search.resilience import combine_resilience, retry, with_timeout
from semantic_search.errors import EmbeddingError

# Full resilience stack
@combine_resilience(
    circuit_breaker,
    retry(max_retries=3, base_delay=2.0, exceptions=(EmbeddingError,)),
    with_timeout(30.0)
)
def get_embedding(text):
    """Generate embeddings with full resilience."""
    return embedding_model.embed(text)
```

### Example 2: Vector Store Operations

```python
from semantic_search.resilience import CircuitBreaker, CircuitBreakerConfig

breaker = CircuitBreaker(
    "vector_store",
    config=CircuitBreakerConfig(failure_threshold=3, timeout_seconds=30)
)

@breaker
def query_vectors(query_embedding, n_results=10):
    """Query vector store with circuit breaker protection."""
    return vector_store.query(query_embedding, n_results)
```

### Example 3: Batch Processing

```python
from semantic_search.resilience import GracefulDegradation

@GracefulDegradation.continue_on_error(error_types=(IndexingError,))
def index_files(file_paths):
    """Index multiple files, continuing on individual failures."""
    for filepath in file_paths:
        try:
            index_file(filepath)
        except IndexingError as e:
            logger.error(f"Failed to index {filepath}: {e}")
            # Continue with next file
```

### Example 4: Search with Fallback

```python
def search_with_fallback(query):
    """Search that degrades gracefully on failure."""
    try:
        # Try live search
        return perform_search(query)
    except SearchError:
        # Fallback to cached results
        cached = get_cached_search(query)
        if cached:
            return {"results": cached, "cached": True}
        # Final fallback to empty results
        return {"results": [], "partial": True}
```

---

## Testing

### Running Tests

```bash
# Run all resilience tests
pytest tests/integration/test_resilience.py -v

# Run specific test class
pytest tests/integration/test_resilience.py::TestCircuitBreaker -v

# Run with coverage
pytest tests/integration/test_resilience.py --cov=src/semantic_search/resilience
```

### Test Coverage

The test suite covers:
- Circuit breaker state transitions
- Retry logic with exponential backoff
- Timeout handling (sync and async)
- Graceful degradation strategies
- Combined resilience patterns
- Integration scenarios

### Example Test

```python
def test_circuit_breaker_opens_on_threshold():
    """Test circuit breaker opens after failure threshold."""
    config = CircuitBreakerConfig(failure_threshold=3)
    breaker = CircuitBreaker("test_service", config=config)

    def failing_func():
        raise ConnectionError("Failed")

    # First two failures - circuit stays closed
    for _ in range(2):
        with pytest.raises(ConnectionError):
            breaker.call(failing_func)

    assert breaker.state == CircuitState.CLOSED

    # Third failure opens circuit
    with pytest.raises(ConnectionError):
        breaker.call(failing_func)

    assert breaker.state == CircuitState.OPEN
```

---

## Best Practices

### 1. Layer Resilience Patterns Correctly

Apply patterns from outermost to innermost:
1. Circuit Breaker (prevents calls to failing service)
2. Retry (handles temporary failures)
3. Timeout (prevents hanging)

```python
@combine_resilience(
    circuit_breaker,  # Outermost
    retry(...),       # Middle
    with_timeout(...) # Innermost
)
def protected_function():
    pass
```

### 2. Choose Appropriate Thresholds

- **Failure threshold**: Too low = false positives, too high = slow recovery
- **Timeout**: Balance between responsiveness and allowing slow operations
- **Retry attempts**: Balance between persistence and wasting time

### 3. Monitor and Alert

```python
# Log circuit breaker state changes
if breaker.state == CircuitState.OPEN:
    alert_team(f"Circuit breaker {breaker.service_name} is OPEN")

# Track retry statistics
if retry_count > threshold:
    alert_team(f"High retry count detected for {operation}")
```

### 4. Provide Fallbacks

```python
try:
    result = protected_operation()
except CircuitBreakerOpenError:
    # Use cached results
    result = get_cached_result()
except TimeoutError:
    # Return partial results
    result = get_partial_result()
```

### 5. Test Failure Scenarios

```python
# Test that your code handles failures gracefully
def test_search_degradation():
    with mock.patch('embedding_model.embed', side_effect=EmbeddingError):
        result = search_service.search("query")
        assert result['cached'] == True  # Should use cache
```

---

## Troubleshooting

### Circuit Breaker Won't Close

**Problem**: Circuit stays open even after service recovers

**Solutions**:
1. Check `success_threshold` - might be too high
2. Verify exceptions are being caught correctly
3. Manually reset: `breaker.reset()`

### Retries Not Working

**Problem**: Function fails immediately without retrying

**Solutions**:
1. Check exception types match `exceptions` parameter
2. Verify function is actually raising the expected exceptions
3. Check for nested exception handling

### Timeouts Not Triggering

**Problem**: Long-running operations don't timeout

**Solutions**:
1. For I/O operations, ensure they're not blocking the timeout
2. Use async timeouts for async operations
3. Check timeout value is appropriate for operation

---

## Additional Resources

- **Example Usage**: See `docs/resilience_examples.py`
- **Test Suite**: See `tests/integration/test_resilience.py`
- **API Reference**: See docstrings in `src/semantic_search/resilience.py`

---

## Summary

The resilience system provides:

- **Robust error handling** with custom exceptions
- **Automatic recovery** via retry logic
- **Failure isolation** via circuit breaker
- **Responsive operations** via timeouts
- **Graceful degradation** when services fail

When used together, these patterns create a highly resilient semantic search system that can handle temporary failures, prevent cascading outages, and provide acceptable service even under degraded conditions.
