"""
Integration tests for resilience patterns.

Tests circuit breaker, retry logic, timeouts, and graceful degradation.
"""

import asyncio
import time
from typing import List
from unittest.mock import Mock, patch
import pytest

from semantic_search.resilience import (
    CircuitBreaker,
    CircuitState,
    CircuitBreakerConfig,
    CircuitBreakerStats,
    RetryDecorator,
    RetryConfig,
    retry,
    with_timeout,
    GracefulDegradation,
    combine_resilience
)
from semantic_search.errors import (
    SemanticSearchError,
    CircuitBreakerOpenError,
    TimeoutError,
    EmbeddingError,
    VectorStoreError
)


class TestCircuitBreaker:
    """Test circuit breaker pattern."""

    def test_circuit_breaker_initial_state(self):
        """Test circuit breaker starts in closed state."""
        breaker = CircuitBreaker("test_service")
        assert breaker.state == CircuitState.CLOSED
        assert breaker.stats.failure_count == 0
        assert breaker.stats.success_count == 0

    def test_circuit_breaker_opens_on_threshold(self):
        """Test circuit breaker opens after failure threshold."""
        config = CircuitBreakerConfig(failure_threshold=3)
        breaker = CircuitBreaker("test_service", config=config)

        def failing_func():
            raise ConnectionError("Connection failed")

        # First two failures should not open circuit
        for _ in range(2):
            with pytest.raises(ConnectionError):
                breaker.call(failing_func)
        assert breaker.state == CircuitState.CLOSED

        # Third failure should open circuit
        with pytest.raises(ConnectionError):
            breaker.call(failing_func)
        assert breaker.state == CircuitState.OPEN
        assert breaker.stats.opened_count == 1

    def test_circuit_breaker_blocks_requests_when_open(self):
        """Test circuit breaker blocks requests when open."""
        config = CircuitBreakerConfig(failure_threshold=2, timeout_seconds=10)
        breaker = CircuitBreaker("test_service", config=config)

        def failing_func():
            raise ConnectionError("Connection failed")

        # Open the circuit
        with pytest.raises(ConnectionError):
            breaker.call(failing_func)
        with pytest.raises(ConnectionError):
            breaker.call(failing_func)

        assert breaker.state == CircuitState.OPEN

        # Next call should raise CircuitBreakerOpenError
        with pytest.raises(CircuitBreakerOpenError) as exc_info:
            breaker.call(failing_func)

        assert exc_info.value.details["service"] == "test_service"
        assert "retry_after_seconds" in exc_info.value.details

    def test_circuit_breaker_half_open_to_closed(self):
        """Test circuit breaker transitions from half-open to closed on success."""
        config = CircuitBreakerConfig(
            failure_threshold=2,
            success_threshold=2,
            timeout_seconds=0.1  # Short timeout for testing
        )
        breaker = CircuitBreaker("test_service", config=config)

        def failing_func():
            raise ConnectionError("Connection failed")

        def success_func():
            return "success"

        # Open the circuit
        with pytest.raises(ConnectionError):
            breaker.call(failing_func)
        with pytest.raises(ConnectionError):
            breaker.call(failing_func)
        assert breaker.state == CircuitState.OPEN

        # Wait for timeout
        time.sleep(0.15)

        # First success should move to half-open
        result = breaker.call(success_func)
        assert result == "success"
        assert breaker.state == CircuitState.HALF_OPEN

        # Second success should close circuit
        result = breaker.call(success_func)
        assert result == "success"
        assert breaker.state == CircuitState.CLOSED

    def test_circuit_breaker_half_open_to_open_on_failure(self):
        """Test circuit breaker reopens on failure in half-open state."""
        config = CircuitBreakerConfig(
            failure_threshold=2,
            timeout_seconds=0.1
        )
        breaker = CircuitBreaker("test_service", config=config)

        def failing_func():
            raise ConnectionError("Connection failed")

        def success_func():
            return "success"

        # Open the circuit
        with pytest.raises(ConnectionError):
            breaker.call(failing_func)
        with pytest.raises(ConnectionError):
            breaker.call(failing_func)

        # Wait for timeout
        time.sleep(0.15)

        # Move to half-open
        result = breaker.call(success_func)
        assert breaker.state == CircuitState.HALF_OPEN

        # Failure in half-open should reopen immediately
        with pytest.raises(ConnectionError):
            breaker.call(failing_func)
        assert breaker.state == CircuitState.OPEN

    def test_circuit_breaker_custom_exceptions(self):
        """Test circuit breaker only counts specified exceptions."""
        config = CircuitBreakerConfig(failure_threshold=2)
        breaker = CircuitBreaker(
            "test_service",
            config=config,
            exceptions=(ConnectionError,)  # Only count ConnectionError
        )

        def raise_connection_error():
            raise ConnectionError("Connection failed")

        def raise_value_error():
            raise ValueError("Invalid value")

        # ValueError should not count towards failure threshold
        with pytest.raises(ValueError):
            breaker.call(raise_value_error)
        assert breaker.state == CircuitState.CLOSED
        assert breaker.stats.failure_count == 0

        # ConnectionError should count
        with pytest.raises(ConnectionError):
            breaker.call(raise_connection_error)
        assert breaker.stats.failure_count == 1

    def test_circuit_breaker_decorator(self):
        """Test circuit breaker as a decorator."""
        config = CircuitBreakerConfig(failure_threshold=2)
        breaker = CircuitBreaker("test_service", config=config)

        @breaker
        def protected_function():
            raise ConnectionError("Connection failed")

        # Open circuit
        with pytest.raises(ConnectionError):
            protected_function()
        with pytest.raises(ConnectionError):
            protected_function()

        # Should now be open
        with pytest.raises(CircuitBreakerOpenError):
            protected_function()

    def test_circuit_breaker_stats(self):
        """Test circuit breaker statistics tracking."""
        config = CircuitBreakerConfig(failure_threshold=3)
        breaker = CircuitBreaker("test_service", config=config)

        def success_func():
            return "success"

        def failing_func():
            raise ConnectionError("Connection failed")

        # Successful call
        result = breaker.call(success_func)
        assert result == "success"
        assert breaker.stats.success_count == 1

        # Failing calls
        for _ in range(2):
            with pytest.raises(ConnectionError):
                breaker.call(failing_func)
        assert breaker.stats.failure_count == 2
        assert breaker.stats.total_requests == 3

    def test_circuit_breaker_manual_reset(self):
        """Test manual circuit breaker reset."""
        config = CircuitBreakerConfig(failure_threshold=2)
        breaker = CircuitBreaker("test_service", config=config)

        def failing_func():
            raise ConnectionError("Connection failed")

        # Open the circuit
        with pytest.raises(ConnectionError):
            breaker.call(failing_func)
        with pytest.raises(ConnectionError):
            breaker.call(failing_func)
        assert breaker.state == CircuitState.OPEN

        # Manual reset
        breaker.reset()
        assert breaker.state == CircuitState.CLOSED
        assert breaker.stats.failure_count == 0
        assert breaker.stats.opened_count == 0

    def test_circuit_breaker_get_stats_dict(self):
        """Test getting circuit breaker stats as dictionary."""
        breaker = CircuitBreaker("test_service")

        def success_func():
            return "success"

        breaker.call(success_func)

        stats = breaker.get_stats()
        assert stats["service_name"] == "test_service"
        assert stats["state"] == "closed"
        assert stats["success_count"] == 1
        assert stats["failure_count"] == 0
        assert "last_success_time" in stats


class TestRetryDecorator:
    """Test retry decorator with exponential backoff."""

    def test_retry_on_failure(self):
        """Test retry logic retries on failure."""
        config = RetryConfig(max_retries=3, base_delay=0.01)
        retry_decorator = RetryDecorator(
            config=config,
            exceptions=(ConnectionError,)
        )

        attempts = [0]

        @retry_decorator
        def flaky_function():
            attempts[0] += 1
            if attempts[0] < 3:
                raise ConnectionError("Temporary failure")
            return "success"

        result = flaky_function()
        assert result == "success"
        assert attempts[0] == 3  # Initial attempt + 2 retries

    def test_retry_exhausted(self):
        """Test retry gives up after max retries."""
        config = RetryConfig(max_retries=2, base_delay=0.01)
        retry_decorator = RetryDecorator(
            config=config,
            exceptions=(ConnectionError,)
        )

        @retry_decorator
        def always_failing_function():
            raise ConnectionError("Always fails")

        with pytest.raises(ConnectionError) as exc_info:
            always_failing_function()

        # Should be raised with original exception as cause
        assert exc_info.value.__cause__ is not None

    def test_retry_only_on_specified_exceptions(self):
        """Test retry only on specified exception types."""
        config = RetryConfig(max_retries=3, base_delay=0.01)
        retry_decorator = RetryDecorator(
            config=config,
            exceptions=(ConnectionError,)  # Only retry on ConnectionError
        )

        @retry_decorator
        def raise_value_error():
            raise ValueError("Should not retry")

        # Should not retry and raise immediately
        with pytest.raises(ValueError):
            raise_value_error()

    def test_retry_exponential_backoff(self):
        """Test exponential backoff delay calculation."""
        config = RetryConfig(
            base_delay=0.1,
            max_delay=10.0,
            exponential_base=2.0,
            jitter=False
        )
        retry_decorator = RetryDecorator(config=config)

        # Test delay progression
        delays = [retry_decorator._calculate_delay(i) for i in range(5)]
        assert delays[0] == pytest.approx(0.1, abs=0.01)
        assert delays[1] == pytest.approx(0.2, abs=0.01)
        assert delays[2] == pytest.approx(0.4, abs=0.01)
        assert delays[3] == pytest.approx(0.8, abs=0.01)

    def test_retry_with_jitter(self):
        """Test retry adds jitter to delays."""
        config = RetryConfig(
            base_delay=1.0,
            jitter=True,
            jitter_factor=0.5,
            exponential_base=2.0
        )
        retry_decorator = RetryDecorator(config=config)

        # Get multiple delay calculations
        delays = [retry_decorator._calculate_delay(1) for _ in range(10)]

        # Should have variation due to jitter
        # Base delay for attempt 1: 1.0 * 2.0 = 2.0
        # With 50% jitter: range [1.0, 3.0]
        assert min(delays) >= 1.0
        assert max(delays) <= 3.0
        assert len(set(delays)) > 1  # Should have variation

    def test_retry_async_function(self):
        """Test retry with async functions."""
        config = RetryConfig(max_retries=2, base_delay=0.01)
        retry_decorator = RetryDecorator(
            config=config,
            exceptions=(ConnectionError,)
        )

        attempts = [0]

        @retry_decorator
        async def async_flaky_function():
            attempts[0] += 1
            if attempts[0] < 2:
                raise ConnectionError("Async failure")
            return "async_success"

        result = asyncio.run(async_flaky_function())
        assert result == "async_success"
        assert attempts[0] == 2

    def test_retry_with_callback(self):
        """Test retry with on_retry callback."""
        callback_calls = []

        def on_retry_callback(attempt, exception):
            callback_calls.append((attempt, str(exception)))

        config = RetryConfig(max_retries=3, base_delay=0.01)
        retry_decorator = RetryDecorator(
            config=config,
            exceptions=(ConnectionError,),
            on_retry=on_retry_callback
        )

        attempts = [0]

        @retry_decorator
        def flaky_function():
            attempts[0] += 1
            raise ConnectionError(f"Failure {attempts[0]}")

        with pytest.raises(ConnectionError):
            flaky_function()

        # Should have called callback for each retry
        assert len(callback_calls) == 3
        assert callback_calls[0][0] == 1  # First retry
        assert callback_calls[1][0] == 2  # Second retry

    def test_retry_convenience_decorator(self):
        """Test convenience retry decorator."""
        attempts = [0]

        @retry(max_retries=2, base_delay=0.01, exceptions=(ValueError,))
        def function_with_retry():
            attempts[0] += 1
            if attempts[0] < 3:
                raise ValueError("Not yet")
            return "done"

        result = function_with_retry()
        assert result == "done"
        assert attempts[0] == 3


class TestTimeout:
    """Test timeout decorator."""

    def test_timeout_sync_function(self):
        """Test timeout with synchronous function."""
        @with_timeout(0.1)
        def slow_function():
            time.sleep(0.5)
            return "should not reach here"

        with pytest.raises(TimeoutError) as exc_info:
            slow_function()

        assert exc_info.value.details["timeout_seconds"] == 0.1

    def test_timeout_async_function(self):
        """Test timeout with async function."""
        @with_timeout(0.1)
        async def async_slow_function():
            await asyncio.sleep(0.5)
            return "should not reach here"

        with pytest.raises(TimeoutError):
            asyncio.run(async_slow_function())

    def test_timeout_not_exceeded(self):
        """Test function completes within timeout."""
        @with_timeout(1.0)
        def fast_function():
            return "quick result"

        result = fast_function()
        assert result == "quick result"

    def test_timeout_with_callback(self):
        """Test timeout with on_timeout callback."""
        callback_called = [False]

        def timeout_callback():
            callback_called[0] = True

        @with_timeout(0.1, on_timeout=timeout_callback)
        def slow_function():
            time.sleep(0.5)

        with pytest.raises(TimeoutError):
            slow_function()

        assert callback_called[0]


class TestGracefulDegradation:
    """Test graceful degradation strategies."""

    def test_fallback_to_cache(self):
        """Test falling back to cached results on failure."""
        cache = {
            "test_key": "cached_value"
        }

        def get_cache_key(*args, **kwargs):
            return "test_key"

        def primary_func():
            raise ConnectionError("Service unavailable")

        @GracefulDegradation.fallback_to_cache(
            primary_func,
            cache.get,
            get_cache_key
        )
        def protected_function(*args, **kwargs):
            return primary_func()

        result = protected_function()
        assert result == "cached_value"

    def test_fallback_to_cache_miss(self):
        """Test fallback to cache raises when cache miss."""
        cache = {}

        def primary_func():
            raise ConnectionError("Service unavailable")

        @GracefulDegradation.fallback_to_cache(
            primary_func,
            cache.get
        )
        def protected_function(*args, **kwargs):
            return primary_func()

        # Should re-raise original exception
        with pytest.raises(ConnectionError):
            protected_function()

    def test_return_partial_on_error(self):
        """Test returning partial results on error."""
        def partial_factory(error):
            return ["partial", "result"]

        @GracefulDegradation.return_partial_on_error(
            partial_value_factory=partial_factory
        )
        def failing_function():
            raise ValueError("Function failed")

        result = failing_function()
        assert result == ["partial", "result"]

    def test_return_none_on_error(self):
        """Test returning None on error when no factory provided."""
        @GracefulDegradation.return_partial_on_error()
        def failing_function():
            raise ValueError("Function failed")

        result = failing_function()
        assert result is None

    def test_continue_on_error_decorator(self):
        """Test continuing execution on error."""
        results = []

        @GracefulDegradation.continue_on_error(error_types=(ValueError,))
        def process_item(item):
            if item == "fail":
                raise ValueError(f"Failed to process {item}")
            results.append(item)
            return item

        # Should not raise, returns None on error
        assert process_item("success") == "success"
        assert process_item("fail") is None
        assert process_item("success2") == "success2"

        assert "success" in results
        assert "fail" not in results
        assert "success2" in results


class TestCombineResilience:
    """Test combining multiple resilience patterns."""

    def test_combine_circuit_breaker_and_retry(self):
        """Test combining circuit breaker with retry."""
        config = CircuitBreakerConfig(failure_threshold=3)
        breaker = CircuitBreaker("test_service", config=config)

        attempts = [0]

        @breaker
        @retry(max_retries=2, base_delay=0.01, exceptions=(ConnectionError,))
        def protected_function():
            attempts[0] += 1
            raise ConnectionError("Service unavailable")

        # Should retry and eventually open circuit
        for _ in range(3):
            with pytest.raises(ConnectionError):
                protected_function()

        # Circuit should now be open
        assert breaker.state == CircuitState.OPEN

    def test_combine_all_patterns(self):
        """Test combining circuit breaker, retry, and timeout."""
        config = CircuitBreakerConfig(failure_threshold=5)

        breaker = CircuitBreaker("test_service", config=config)

        @combine_resilience(
            breaker,
            retry(max_retries=2, base_delay=0.01, exceptions=(ConnectionError,)),
            with_timeout(1.0)
        )
        def fully_protected_function():
            raise ConnectionError("Service unavailable")

        # Should have retry and timeout protection
        with pytest.raises(ConnectionError):
            fully_protected_function()

    def test_combine_resilience_order(self):
        """Test that decorators are applied in correct order."""
        config = CircuitBreakerConfig(failure_threshold=3)
        breaker = CircuitBreaker("test_service", config=config)

        call_order = []

        def log_retry(func):
            def wrapper(*args, **kwargs):
                call_order.append("retry")
                return func(*args, **kwargs)
            return wrapper

        def log_timeout(func):
            def wrapper(*args, **kwargs):
                call_order.append("timeout")
                return func(*args, **kwargs)
            return wrapper

        @combine_resilience(log_retry, log_timeout)
        def test_function():
            call_order.append("function")
            return "result"

        result = test_function()
        assert result == "result"
        # Should apply timeout first, then retry (reversed order)
        assert call_order == ["timeout", "retry", "function"]


class TestResilienceIntegration:
    """Integration tests for combined resilience scenarios."""

    def test_embedding_service_with_resilience(self):
        """Test resilience patterns for embedding service."""
        # Simulate embedding service that fails temporarily
        call_count = [0]

        def embedding_service(text: str):
            call_count[0] += 1
            if call_count[0] <= 2:
                raise EmbeddingError(
                    "API rate limit exceeded",
                    provider="openai",
                    model="text-embedding-ada-002"
                )
            return [0.1] * 1536  # Return mock embedding

        # Apply retry logic
        @retry(max_retries=3, base_delay=0.01, exceptions=(EmbeddingError,))
        def get_embedding_with_retry(text: str):
            return embedding_service(text)

        result = get_embedding_with_retry("test query")
        assert result == [0.1] * 1536
        assert call_count[0] == 3  # 2 failures + 1 success

    def test_vector_store_with_circuit_breaker(self):
        """Test circuit breaker for vector store operations."""
        config = CircuitBreakerConfig(failure_threshold=2, timeout_seconds=0.1)
        breaker = CircuitBreaker("vector_store", config=config)

        failure_count = [0]

        @breaker
        def query_vectors(query_embedding: List[float]):
            failure_count[0] += 1
            if failure_count[0] <= 3:
                raise VectorStoreError(
                    "Database connection failed",
                    operation="query"
                )
            return ["result1", "result2"]

        # Should open circuit after 2 failures
        with pytest.raises(VectorStoreError):
            query_vectors([0.1] * 1536)
        with pytest.raises(VectorStoreError):
            query_vectors([0.1] * 1536)

        assert breaker.state == CircuitState.OPEN

        # Next call should be blocked by circuit breaker
        with pytest.raises(CircuitBreakerOpenError):
            query_vectors([0.1] * 1536)

    def test_end_to_end_resilience(self):
        """Test complete resilience stack for semantic search."""
        # Mock services
        embedding_calls = [0]
        vector_store_calls = [0]

        def get_embedding(query: str):
            embedding_calls[0] += 1
            if embedding_calls[0] == 1:
                raise EmbeddingError("Temporary API error", provider="openai")
            return [0.5] * 1536

        def search_store(embedding: List[float]):
            vector_store_calls[0] += 1
            if vector_store_calls[0] == 1:
                raise VectorStoreError("Database timeout", operation="query")
            return {"results": ["file1.py", "file2.py"], "scores": [0.9, 0.8]}

        # Apply resilience patterns
        @retry(max_retries=2, base_delay=0.01, exceptions=(EmbeddingError,))
        def resilient_get_embedding(query: str):
            return get_embedding(query)

        @retry(max_retries=2, base_delay=0.01, exceptions=(VectorStoreError,))
        @with_timeout(0.5)
        def resilient_search(embedding: List[float]):
            return search_store(embedding)

        # Execute search with resilience
        embedding = resilient_get_embedding("test query")
        results = resilient_search(embedding)

        assert results["results"] == ["file1.py", "file2.py"]
        assert embedding_calls[0] == 2  # 1 failure + 1 success
        assert vector_store_calls[0] == 2  # 1 failure + 1 success

    def test_batch_processing_with_continue_on_error(self):
        """Test batch processing that continues on individual failures."""
        items = ["item1", "item2", "bad_item", "item4", "bad_item2"]
        processed = []

        @GracefulDegradation.continue_on_error(error_types=(ValueError,))
        def process_item(item: str):
            if item.startswith("bad"):
                raise ValueError(f"Invalid item: {item}")
            processed.append(item)
            return f"processed_{item}"

        results = [process_item(item) for item in items]

        # Should have processed valid items and None for failed ones
        assert "item1" in processed
        assert "item2" in processed
        assert "item4" in processed
        assert results.count(None) == 2  # Two bad items

    def test_cascading_failure_prevention(self):
        """Test that circuit breaker prevents cascading failures."""
        # Service A depends on Service B
        service_b_failures = [0]
        service_a_calls = [0]

        breaker_b = CircuitBreaker(
            "service_b",
            config=CircuitBreakerConfig(failure_threshold=2)
        )

        @breaker_b
        def service_b():
            service_b_failures[0] += 1
            raise ConnectionError("Service B down")

        def service_a():
            service_a_calls[0] += 1
            # Service A calls Service B
            return service_b()

        # Service B should open circuit after 2 failures
        for _ in range(2):
            with pytest.raises(ConnectionError):
                service_a()

        assert breaker_b.state == CircuitState.OPEN
        initial_service_a_calls = service_a_calls[0]

        # Further calls should fail fast at circuit breaker
        # without calling Service B again
        for _ in range(3):
            with pytest.raises(CircuitBreakerOpenError):
                service_a()

        # Service A should not be called (blocked by circuit breaker)
        assert service_a_calls[0] == initial_service_a_calls


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
