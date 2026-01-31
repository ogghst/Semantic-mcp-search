# Resilience Patterns - Quick Reference

## Quick Start

### 1. Basic Retry
```python
from semantic_search.resilience import retry

@retry(max_retries=3, exceptions=(ConnectionError,))
def fetch_data():
    return api_call()
```

### 2. Circuit Breaker
```python
from semantic_search.resilience import CircuitBreaker

breaker = CircuitBreaker("service_name", failure_threshold=5)

@breaker
def call_service():
    return external_api.call()
```

### 3. Timeout
```python
from semantic_search.resilience import with_timeout

@with_timeout(30.0)
def operation():
    return slow_function()
```

### 4. Full Stack
```python
from semantic_search.resilience import combine_resilience

@combine_resilience(
    circuit_breaker,
    retry(max_retries=3),
    with_timeout(30.0)
)
def protected_function():
    return sensitive_operation()
```

## Exception Types

| Exception | Use Case |
|-----------|----------|
| `IndexingError` | File scanning, Merkle tree failures |
| `ChunkingError` | AST parsing, chunking failures |
| `EmbeddingError` | Embedding API failures |
| `VectorStoreError` | Database connection issues |
| `SearchError` | Query execution failures |
| `ConfigurationError` | Invalid settings |
| `TimeoutError` | Operation timeout |
| `CircuitBreakerOpenError` | Circuit breaker active |
| `RetryExhaustedError` | All retries failed |

## Configuration

Environment variables (prefix `RESILIENCE_`):

```bash
RETRY_MAX_ATTEMPTS=3
RETRY_BASE_DELAY=1.0
RETRY_MAX_DELAY=60.0
CIRCUIT_BREAKER_FAILURE_THRESHOLD=5
CIRCUIT_BREAKER_TIMEOUT=60.0
DEFAULT_TIMEOUT=30.0
EMBEDDING_TIMEOUT=30.0
VECTOR_STORE_TIMEOUT=10.0
FALLBACK_TO_CACHE=true
```

## Common Patterns

### API Call with Full Resilience
```python
@combine_resilience(
    CircuitBreaker("api", config=CircuitBreakerConfig(failure_threshold=5)),
    retry(max_retries=3, base_delay=1.0, exceptions=(APIError,)),
    with_timeout(30.0)
)
def call_api():
    return requests.get(url)
```

### Batch Processing with Error Continuation
```python
@GracefulDegradation.continue_on_error(error_types=(ProcessingError,))
def process_batch(items):
    for item in items:
        process_item(item)
```

### Search with Cache Fallback
```python
@GracefulDegradation.fallback_to_cache(
    primary_func=None,
    cache_getter=cache.get,
    cache_key_func=lambda q: f"search:{q}"
)
def search(query):
    return perform_search(query)
```

## Circuit Breaker States

```
CLOSED → Normal operation
    ↓
  [failures >= threshold]
    ↓
OPEN → Blocking requests
    ↓
  [timeout elapsed]
    ↓
HALF_OPEN → Testing recovery
    ↓
  [success >= threshold] → CLOSED
  [failure] → OPEN
```

## Monitoring

```python
# Get circuit breaker stats
stats = breaker.get_stats()
print(f"State: {stats['state']}")
print(f"Failures: {stats['total_failures']}")
print(f"Opened: {stats['opened_count']} times")
```

## Testing

```bash
# Run all resilience tests
pytest tests/integration/test_resilience.py -v

# Run specific test
pytest tests/integration/test_resilience.py::TestCircuitBreaker -v

# With coverage
pytest tests/integration/test_resilience.py --cov
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Circuit won't close | Lower `success_threshold` or check exceptions |
| Retries not working | Verify exception types match |
| Timeout not triggering | Check for blocking operations |
| Too many failures | Adjust `failure_threshold` |

## Best Practices

1. **Layer patterns**: Circuit Breaker → Retry → Timeout
2. **Monitor stats**: Track state changes and failure rates
3. **Provide fallbacks**: Use cache or partial results
4. **Tune thresholds**: Adjust based on service reliability
5. **Log failures**: Enable `log_all_failures` for debugging
6. **Test failures**: Simulate failures in tests

## Further Reading

- Full documentation: `docs/RESILIENCE.md`
- Examples: `docs/resilience_examples.py`
- Implementation: `src/semantic_search/resilience.py`
- Tests: `tests/integration/test_resilience.py`
