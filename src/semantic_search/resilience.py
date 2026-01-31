"""
Resilience patterns for Semantic Search MCP Server.

Implements:
- Retry logic with exponential backoff and jitter
- Circuit breaker pattern
- Timeout handling
- Graceful degradation strategies
"""

import asyncio
import time
import logging
from typing import (
    Callable,
    TypeVar,
    Optional,
    Type,
    Tuple,
    Any,
    Dict,
    List,
    Union,
    ParamSpec
)
from functools import wraps
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from semantic_search.errors import SemanticSearchError, CircuitBreakerOpenError

logger = logging.getLogger(__name__)

# Type variables for generic decorators
P = ParamSpec('P')
R = TypeVar('R')
T = TypeVar('T')


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if service recovered


@dataclass
class CircuitBreakerConfig:
    """Configuration for circuit breaker."""
    failure_threshold: int = 5  # Number of failures before opening
    success_threshold: int = 2  # Number of successes to close from half-open
    timeout_seconds: float = 60.0  # How long to stay open before trying again
    window_seconds: float = 60.0  # Time window for counting failures


@dataclass
class CircuitBreakerStats:
    """Statistics for circuit breaker."""
    failure_count: int = 0
    success_count: int = 0
    last_failure_time: Optional[datetime] = None
    last_success_time: Optional[datetime] = None
    opened_count: int = 0  # How many times circuit has opened
    total_requests: int = 0
    total_failures: int = 0


@dataclass
class RetryConfig:
    """Configuration for retry logic."""
    max_retries: int = 3
    base_delay: float = 1.0  # Initial delay in seconds
    max_delay: float = 60.0  # Maximum delay in seconds
    exponential_base: float = 2.0  # Exponential backoff base
    jitter: bool = True  # Add randomness to prevent thundering herd
    jitter_factor: float = 0.1  # Jitter as percentage of delay (0.1 = ±10%)


class CircuitBreaker:
    """
    Circuit Breaker pattern implementation.

    Prevents cascading failures by temporarily disabling
    failing services. Automatically recovers when service
    becomes available again.

    Usage:
        ```python
        breaker = CircuitBreaker(
            service_name="embedding_service",
            config=CircuitBreakerConfig(failure_threshold=5, timeout_seconds=60)
        )

        @breaker
        def call_api():
            # API call that might fail
            pass
        ```
    """

    def __init__(
        self,
        service_name: str,
        config: Optional[CircuitBreakerConfig] = None,
        exceptions: Tuple[Type[Exception], ...] = (Exception,)
    ):
        """
        Initialize circuit breaker.

        Args:
            service_name: Name of the service being protected
            config: Circuit breaker configuration
            exceptions: Tuple of exception types that trigger failures
        """
        self.service_name = service_name
        self.config = config or CircuitBreakerConfig()
        self.exceptions = exceptions

        self._state = CircuitState.CLOSED
        self._stats = CircuitBreakerStats()
        self._last_state_change = datetime.now()
        self._half_open_successes = 0

    @property
    def state(self) -> CircuitState:
        """Get current circuit state."""
        return self._state

    @property
    def stats(self) -> CircuitBreakerStats:
        """Get circuit breaker statistics."""
        return self._stats

    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset."""
        time_since_open = (datetime.now() - self._last_state_change).total_seconds()
        return time_since_open >= self.config.timeout_seconds

    def _record_success(self) -> None:
        """Record a successful operation."""
        self._stats.success_count += 1
        self._stats.last_success_time = datetime.now()
        self._stats.total_requests += 1

        if self._state == CircuitState.HALF_OPEN:
            self._half_open_successes += 1
            if self._half_open_successes >= self.config.success_threshold:
                self._state = CircuitState.CLOSED
                self._last_state_change = datetime.now()
                self._half_open_successes = 0
                logger.info(
                    f"Circuit breaker '{self.service_name}' closed after "
                    f"{self.config.success_threshold} consecutive successes"
                )
        elif self._state == CircuitState.OPEN:
            # Should not happen, but reset if we get success in OPEN state
            self._state = CircuitState.CLOSED
            self._last_state_change = datetime.now()

    def _record_failure(self) -> None:
        """Record a failed operation."""
        self._stats.failure_count += 1
        self._stats.last_failure_time = datetime.now()
        self._stats.total_failures += 1
        self._stats.total_requests += 1

        if self._state == CircuitState.CLOSED:
            # Check if we should open the circuit
            recent_failures = self._get_recent_failures()
            if recent_failures >= self.config.failure_threshold:
                self._open_circuit()
        elif self._state == CircuitState.HALF_OPEN:
            # Failure in half-open means reopen immediately
            self._open_circuit()

    def _get_recent_failures(self) -> int:
        """Get number of failures in the time window."""
        if self._stats.last_failure_time is None:
            return 0

        # Simple implementation: just use current failure count
        # In production, you'd want a sliding window
        return self._stats.failure_count

    def _open_circuit(self) -> None:
        """Open the circuit (block requests)."""
        self._state = CircuitState.OPEN
        self._last_state_change = datetime.now()
        self._stats.opened_count += 1
        self._half_open_successes = 0
        logger.warning(
            f"Circuit breaker '{self.service_name}' opened after "
            f"{self.config.failure_threshold} failures"
        )

    def _half_open_circuit(self) -> None:
        """Move to half-open state (allow test requests)."""
        self._state = CircuitState.HALF_OPEN
        self._last_state_change = datetime.now()
        self._half_open_successes = 0
        logger.info(f"Circuit breaker '{self.service_name}' moved to half-open")

    def call(self, func: Callable[P, R], *args: P.args, **kwargs: P.kwargs) -> R:
        """
        Execute a function through the circuit breaker.

        Args:
            func: Function to execute
            *args: Function arguments
            **kwargs: Function keyword arguments

        Returns:
            Function result

        Raises:
            CircuitBreakerOpenError: If circuit is open
            Exception: If function raises an exception
        """
        # Check state and handle accordingly
        if self._state == CircuitState.OPEN:
            if self._should_attempt_reset():
                self._half_open_circuit()
            else:
                retry_after = self.config.timeout_seconds - (
                    datetime.now() - self._last_state_change
                ).total_seconds()
                raise CircuitBreakerOpenError(
                    service=self.service_name,
                    retry_after=max(0, retry_after)
                )

        try:
            result = func(*args, **kwargs)
            self._record_success()
            return result
        except self.exceptions as e:
            self._record_failure()
            raise e

    def __call__(self, func: Callable[P, R]) -> Callable[P, R]:
        """
        Decorator to apply circuit breaker to a function.

        Args:
            func: Function to protect

        Returns:
            Wrapped function
        """
        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            return self.call(func, *args, **kwargs)

        return wrapper

    def reset(self) -> None:
        """Manually reset the circuit breaker to closed state."""
        self._state = CircuitState.CLOSED
        self._last_state_change = datetime.now()
        self._half_open_successes = 0
        self._stats = CircuitBreakerStats()
        logger.info(f"Circuit breaker '{self.service_name}' manually reset")

    def get_stats(self) -> Dict[str, Any]:
        """Get circuit breaker statistics as dictionary."""
        return {
            "service_name": self.service_name,
            "state": self._state.value,
            "failure_count": self._stats.failure_count,
            "success_count": self._stats.success_count,
            "opened_count": self._stats.opened_count,
            "total_requests": self._stats.total_requests,
            "total_failures": self._stats.total_failures,
            "last_failure_time": self._stats.last_failure_time.isoformat() if self._stats.last_failure_time else None,
            "last_success_time": self._stats.last_success_time.isoformat() if self._stats.last_success_time else None,
            "time_since_state_change": (datetime.now() - self._last_state_change).total_seconds()
        }


class RetryDecorator:
    """
    Retry decorator with exponential backoff and jitter.

    Usage:
        ```python
        retry = RetryDecorator(
            config=RetryConfig(max_retries=3),
            exceptions=(ConnectionError, TimeoutError)
        )

        @retry
        def fetch_data():
            # Might fail temporarily
            pass
        ```
    """

    def __init__(
        self,
        config: Optional[RetryConfig] = None,
        exceptions: Tuple[Type[Exception], ...] = (Exception,),
        on_retry: Optional[Callable[[int, Exception], None]] = None
    ):
        """
        Initialize retry decorator.

        Args:
            config: Retry configuration
            exceptions: Tuple of exception types to retry on
            on_retry: Optional callback called on each retry
        """
        self.config = config or RetryConfig()
        self.exceptions = exceptions
        self.on_retry = on_retry

    def _calculate_delay(self, attempt: int) -> float:
        """
        Calculate delay before next retry with exponential backoff and jitter.

        Args:
            attempt: Current attempt number (0-indexed)

        Returns:
            Delay in seconds
        """
        # Exponential backoff
        delay = min(
            self.config.base_delay * (self.config.exponential_base ** attempt),
            self.config.max_delay
        )

        # Add jitter to prevent thundering herd
        if self.config.jitter:
            jitter_range = delay * self.config.jitter_factor
            import random
            delay += random.uniform(-jitter_range, jitter_range)

        return max(0, delay)  # Ensure non-negative

    def __call__(self, func: Callable[P, R]) -> Callable[P, R]:
        """
        Apply retry logic to a function.

        Args:
            func: Function to retry

        Returns:
            Wrapped function
        """
        if asyncio.iscoroutinefunction(func):
            @wraps(func)
            async def async_wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
                last_exception = None
                for attempt in range(self.config.max_retries + 1):
                    try:
                        return await func(*args, **kwargs)
                    except self.exceptions as e:
                        last_exception = e

                        if attempt < self.config.max_retries:
                            delay = self._calculate_delay(attempt)
                            logger.warning(
                                f"Retry {attempt + 1}/{self.config.max_retries} "
                                f"after {delay:.2f}s for {func.__name__}: {str(e)}"
                            )

                            if self.on_retry:
                                self.on_retry(attempt + 1, e)

                            await asyncio.sleep(delay)
                        else:
                            logger.error(
                                f"All {self.config.max_retries} retries exhausted "
                                f"for {func.__name__}"
                            )
                            raise e from last_exception

                # Should never reach here
                raise last_exception  # type: ignore

            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
                last_exception = None
                for attempt in range(self.config.max_retries + 1):
                    try:
                        return func(*args, **kwargs)
                    except self.exceptions as e:
                        last_exception = e

                        if attempt < self.config.max_retries:
                            delay = self._calculate_delay(attempt)
                            logger.warning(
                                f"Retry {attempt + 1}/{self.config.max_retries} "
                                f"after {delay:.2f}s for {func.__name__}: {str(e)}"
                            )

                            if self.on_retry:
                                self.on_retry(attempt + 1, e)

                            time.sleep(delay)
                        else:
                            logger.error(
                                f"All {self.config.max_retries} retries exhausted "
                                f"for {func.__name__}"
                            )
                            raise e from last_exception

                # Should never reach here
                raise last_exception  # type: ignore

            return sync_wrapper


def retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    jitter: bool = True,
    exceptions: Tuple[Type[Exception], ...] = (Exception,)
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """
    Convenience decorator for retry logic.

    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Initial delay in seconds
        max_delay: Maximum delay in seconds
        exponential_base: Exponential backoff base
        jitter: Add randomness to prevent thundering herd
        exceptions: Tuple of exception types to retry on

    Returns:
        Decorator function

    Usage:
        ```python
        @retry(max_retries=3, exceptions=(ConnectionError,))
        def fetch_data():
            pass
        ```
    """
    config = RetryConfig(
        max_retries=max_retries,
        base_delay=base_delay,
        max_delay=max_delay,
        exponential_base=exponential_base,
        jitter=jitter
    )
    return RetryDecorator(config=config, exceptions=exceptions)


def with_timeout(
    timeout_seconds: float,
    on_timeout: Optional[Callable[[], None]] = None
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """
    Decorator to add timeout to functions.

    Args:
        timeout_seconds: Timeout in seconds
        on_timeout: Optional callback when timeout occurs

    Returns:
        Decorator function

    Usage:
        ```python
        @with_timeout(30)
        def slow_operation():
            pass
        ```
    """
    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        if asyncio.iscoroutinefunction(func):
            @wraps(func)
            async def async_wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
                try:
                    return await asyncio.wait_for(
                        func(*args, **kwargs),
                        timeout=timeout_seconds
                    )
                except asyncio.TimeoutError:
                    if on_timeout:
                        on_timeout()
                    from semantic_search.errors import TimeoutError
                    raise TimeoutError(
                        f"Operation {func.__name__} timed out after {timeout_seconds}s",
                        operation=func.__name__,
                        timeout_seconds=timeout_seconds
                    )
            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
                import signal
                import threading

                result = [None]
                exception = [None]

                def run():
                    try:
                        result[0] = func(*args, **kwargs)
                    except Exception as e:
                        exception[0] = e

                thread = threading.Thread(target=run)
                thread.start()
                thread.join(timeout=timeout_seconds)

                if thread.is_alive():
                    if on_timeout:
                        on_timeout()
                    from semantic_search.errors import TimeoutError as CustomTimeoutError
                    raise CustomTimeoutError(
                        f"Operation {func.__name__} timed out after {timeout_seconds}s",
                        operation=func.__name__,
                        timeout_seconds=timeout_seconds
                    )

                if exception[0]:
                    raise exception[0]

                return result[0]  # type: ignore

            return sync_wrapper

    return decorator


class GracefulDegradation:
    """
    Implements graceful degradation strategies.

    When services fail, fall back to simpler strategies
    that provide partial functionality rather than complete failure.
    """

    @staticmethod
    def fallback_to_cache(
        primary_func: Callable[P, R],
        cache_getter: Callable[[str], Optional[R]],
        cache_key_func: Optional[Callable[P, str]] = None
    ) -> Callable[P, R]:
        """
        Decorator to fall back to cached results on failure.

        Args:
            primary_func: Primary function to try
            cache_getter: Function to get cached value
            cache_key_func: Optional function to generate cache key from args

        Returns:
            Decorated function that falls back to cache
        """
        @wraps(primary_func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            try:
                return primary_func(*args, **kwargs)
            except Exception as e:
                logger.warning(f"Primary function failed: {e}, attempting cache fallback")

                # Generate cache key
                if cache_key_func:
                    cache_key = cache_key_func(*args, **kwargs)
                else:
                    # Default: use function name and args
                    cache_key = f"{primary_func.__name__}:{args}:{kwargs}"

                cached_value = cache_getter(cache_key)
                if cached_value is not None:
                    logger.info(f"Successfully fell back to cached value for {cache_key}")
                    return cached_value

                # If no cache, re-raise the original exception
                raise e

        return wrapper

    @staticmethod
    def return_partial_on_error(
        func: Callable[P, R],
        partial_value_factory: Optional[Callable[[Exception], R]] = None
    ) -> Callable[P, R]:
        """
        Decorator to return partial results on non-critical errors.

        Args:
            func: Function to execute
            partial_value_factory: Optional factory for partial results

        Returns:
            Decorated function
        """
        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            try:
                return func(*args, **kwargs)
            except Exception as e:
                if partial_value_factory:
                    logger.warning(f"Function failed, returning partial result: {e}")
                    return partial_value_factory(e)
                else:
                    # Default: return empty list or None
                    logger.warning(f"Function failed, returning default value: {e}")
                    return None  # type: ignore

        return wrapper

    @staticmethod
    def continue_on_error(error_types: Tuple[Type[Exception], ...] = (Exception,)) -> Callable[[Callable[P, R]], Callable[P, R]]:
        """
        Decorator to continue execution on specified errors.

        Useful for batch processing where individual item failures
        should not stop the entire batch.

        Args:
            error_types: Tuple of exception types to catch

        Returns:
            Decorator function
        """
        def decorator(func: Callable[P, R]) -> Callable[P, R]:
            @wraps(func)
            def wrapper(*args: P.args, **kwargs: P.kwargs) -> Optional[R]:
                try:
                    return func(*args, **kwargs)
                except error_types as e:
                    logger.error(f"Error in {func.__name__}, continuing: {e}")
                    return None

            return wrapper

        return decorator


def combine_resilience(
    *decorators: Callable[[Callable[P, R]], Callable[P, R]]
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """
    Combine multiple resilience decorators.

    Applies decorators from outermost (last) to innermost (first).
    Common pattern: combine(circuit_breaker, retry, timeout)

    Args:
        *decorators: Decorators to combine

    Returns:
        Combined decorator

    Usage:
        ```python
        @combine_resilience(
            circuit_breaker,
            retry(max_retries=3),
            with_timeout(30)
        )
        def my_function():
            pass
        ```
    """
    def combined(func: Callable[P, R]) -> Callable[P, R]:
        result = func
        for decorator in reversed(decorators):
            result = decorator(result)
        return result

    return combined
