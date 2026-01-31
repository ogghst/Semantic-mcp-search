"""
Performance profiling utilities.

Provides:
- Optional profiling mode
- cProfile integration
- Memory profiling with memory_profiler
- Slow query logging (>1s)
"""

import cProfile
import io
import pstats
import time
from contextlib import contextmanager
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .logger import get_logger
from .metrics import get_metrics_collector


class Profiler:
    """Code profiler for performance analysis."""

    def __init__(
        self,
        enable_profiling: bool = False,
        slow_threshold_ms: float = 1000.0,
        output_dir: Optional[Path] = None,
    ):
        """Initialize profiler.

        Args:
            enable_profiling: Enable profiling mode
            slow_threshold_ms: Threshold for logging slow operations (ms)
            output_dir: Directory to save profiling results
        """
        self.enable_profiling = enable_profiling
        self.slow_threshold_ms = slow_threshold_ms
        self.output_dir = output_dir
        self.logger = get_logger("profiler")
        self.metrics = get_metrics_collector()

        if self.output_dir:
            self.output_dir.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def profile(self, name: str, labels: Optional[Dict[str, str]] = None):
        """Context manager for profiling code blocks.

        Args:
            name: Operation name
            labels: Optional labels for metrics

        Example:
            with profiler.profile("my_operation"):
                # Do work
                ...
        """
        start_time = time.time()
        profiler = None

        if self.enable_profiling:
            profiler = cProfile.Profile()
            profiler.enable()

        try:
            yield

        finally:
            duration_ms = (time.time() - start_time) * 1000

            # Log slow operations
            if duration_ms > self.slow_threshold_ms:
                self.logger.warning(
                    f"Slow operation detected: {name}",
                    operation=name,
                    duration_ms=round(duration_ms, 2),
                    threshold_ms=self.slow_threshold_ms,
                )

            # Record metrics
            if labels:
                histogram = self.metrics.histogram("operation_duration_seconds")
                histogram.observe(duration_ms / 1000.0, labels=labels)

            # Save profiling results
            if self.enable_profiling and profiler:
                profiler.disable()

                if self.output_dir:
                    output_path = self.output_dir / f"{name}_{int(time.time())}.prof"

                    # Save stats
                    stats = pstats.Stats(profiler)
                    stats.dump_stats(output_path)

                    # Also save readable version
                    text_path = self.output_dir / f"{name}_{int(time.time())}.txt"
                    with open(text_path, "w") as f:
                        stats.stream = f
                        stats.strip_dirs()
                        stats.sort_stats("cumulative")
                        stats.print_stats(20)  # Top 20 functions

                    self.logger.debug(
                        f"Saved profiling results: {output_path}",
                        operation=name,
                        duration_ms=round(duration_ms, 2),
                    )

    def profile_function(self, name: Optional[str] = None):
        """Decorator for profiling functions.

        Args:
            name: Operation name (defaults to function name)

        Example:
            @profiler.profile_function()
            def my_function():
                ...
        """
        def decorator(func: Callable) -> Callable:
            @wraps(func)
            def wrapper(*args, **kwargs):
                operation_name = name or f"{func.__module__}.{func.__name__}"

                labels = {
                    "module": func.__module__,
                    "function": func.__name__,
                }

                with self.profile(operation_name, labels=labels):
                    return func(*args, **kwargs)

            return wrapper
        return decorator

    def compare_functions(
        self,
        funcs: List[Tuple[str, Callable]],
        args: Tuple,
        kwargs: Optional[Dict] = None,
        iterations: int = 100,
    ) -> Dict[str, Dict[str, float]]:
        """Compare performance of multiple functions.

        Args:
            funcs: List of (name, function) tuples
            args: Arguments to pass to functions
            kwargs: Keyword arguments to pass to functions
            iterations: Number of iterations for each function

        Returns:
            Dictionary with timing statistics for each function
        """
        results = {}
        kwargs = kwargs or {}

        for name, func in funcs:
            times = []

            for _ in range(iterations):
                start = time.time()
                func(*args, **kwargs)
                times.append((time.time() - start) * 1000)

            results[name] = {
                "mean_ms": sum(times) / len(times),
                "min_ms": min(times),
                "max_ms": max(times),
                "total_ms": sum(times),
            }

        self.logger.info(
            f"Function comparison results",
            operation="compare_functions",
            results=results,
        )

        return results


# Global profiler instance
_profiler: Optional[Profiler] = None


def get_profiler() -> Profiler:
    """Get global profiler instance.

    Returns:
        Profiler instance
    """
    global _profiler
    if _profiler is None:
        settings = get_logger("profiler")
        _profiler = Profiler(
            enable_profiling=False,  # Disabled by default
            slow_threshold_ms=1000.0,
        )
    return _profiler


def profile_function(name: Optional[str] = None):
    """Decorator for profiling functions.

    Args:
        name: Operation name (defaults to function name)

    Example:
        @profile_function()
        def my_function():
            ...
    """
    profiler = get_profiler()
    return profiler.profile_function(name)


@contextmanager
def profile_context(name: str, labels: Optional[Dict[str, str]] = None):
    """Context manager for profiling code blocks.

    Args:
        name: Operation name
        labels: Optional labels for metrics

    Example:
        with profile_context("my_operation"):
            # Do work
            ...
    """
    profiler = get_profiler()
    with profiler.profile(name, labels=labels):
        yield


def analyze_slow_queries(
    queries: List[Dict[str, Any]],
    threshold_ms: float = 1000.0,
) -> List[Dict[str, Any]]:
    """Analyze and report slow queries.

    Args:
        queries: List of query dictionaries with 'duration_ms' and 'query' keys
        threshold_ms: Threshold for slow queries

    Returns:
        List of slow queries with analysis
    """
    slow_queries = [
        {
            **query,
            "excess_ms": query["duration_ms"] - threshold_ms,
        }
        for query in queries
        if query.get("duration_ms", 0) > threshold_ms
    ]

    if slow_queries:
        logger = get_logger("profiler")
        logger.warning(
            f"Detected {len(slow_queries)} slow queries",
            operation="analyze_slow_queries",
            slow_queries=slow_queries,
        )

    return slow_queries


class MemoryProfiler:
    """Memory profiling utilities."""

    def __init__(self, enabled: bool = False):
        """Initialize memory profiler.

        Args:
            enabled: Enable memory profiling
        """
        self.enabled = enabled
        self.logger = get_logger("memory_profiler")

    @contextmanager
    def profile(self, name: str):
        """Context manager for memory profiling.

        Args:
            name: Operation name

        Example:
            with profiler.profile("my_operation"):
                # Do work
                ...
        """
        if not self.enabled:
            yield
            return

        try:
            from memory_profiler import memory_usage

            # Measure initial memory
            initial_memory = memory_usage(-1, interval=0.1, timeout=1)[0]

            start_time = time.time()
            yield

            # Measure final memory
            final_memory = memory_usage(-1, interval=0.1, timeout=1)[0]
            duration_ms = (time.time() - start_time) * 1000

            memory_delta_mb = final_memory - initial_memory

            # Log results
            self.logger.info(
                f"Memory profile: {name}",
                operation=name,
                duration_ms=round(duration_ms, 2),
                memory_initial_mb=round(initial_memory, 2),
                memory_final_mb=round(final_memory, 2),
                memory_delta_mb=round(memory_delta_mb, 2),
            )

            # Record metrics
            metrics = get_metrics_collector()
            metrics.gauge("memory_operation_mb").set(
                memory_delta_mb,
                labels={"operation": name}
            )

        except ImportError:
            self.logger.warning("memory_profiler not installed, skipping memory profiling")
            yield

        except Exception as e:
            self.logger.error(f"Memory profiling error: {str(e)}", operation=name)
            yield


def profile_memory(name: Optional[str] = None):
    """Decorator for memory profiling functions.

    Args:
        name: Operation name (defaults to function name)

    Example:
        @profile_memory()
        def my_function():
            ...
    """
    profiler = MemoryProfiler(enabled=True)

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            operation_name = name or f"{func.__module__}.{func.__name__}"

            with profiler.profile(operation_name):
                return func(*args, **kwargs)

        return wrapper
    return decorator


class PerformanceMonitor:
    """Monitor and track performance metrics."""

    def __init__(self, window_size: int = 100):
        """Initialize performance monitor.

        Args:
            window_size: Number of operations to keep in rolling window
        """
        self.window_size = window_size
        self.operations: Dict[str, List[float]] = {}
        self.logger = get_logger("performance_monitor")
        self.metrics = get_metrics_collector()

    def record(self, operation: str, duration_ms: float) -> None:
        """Record operation duration.

        Args:
            operation: Operation name
            duration_ms: Duration in milliseconds
        """
        if operation not in self.operations:
            self.operations[operation] = []

        self.operations[operation].append(duration_ms)

        # Keep only last N operations
        if len(self.operations[operation]) > self.window_size:
            self.operations[operation] = self.operations[operation][-self.window_size :]

        # Update metrics
        self.metrics.histogram("operation_duration_seconds").observe(
            duration_ms / 1000.0,
            labels={"operation": operation}
        )

    def get_stats(self, operation: str) -> Dict[str, float]:
        """Get statistics for an operation.

        Args:
            operation: Operation name

        Returns:
            Dictionary with statistics
        """
        if operation not in self.operations or not self.operations[operation]:
            return {
                "count": 0,
                "mean_ms": 0.0,
                "min_ms": 0.0,
                "max_ms": 0.0,
                "p50_ms": 0.0,
                "p95_ms": 0.0,
                "p99_ms": 0.0,
            }

        times = sorted(self.operations[operation])
        count = len(times)

        return {
            "count": count,
            "mean_ms": sum(times) / count,
            "min_ms": times[0],
            "max_ms": times[-1],
            "p50_ms": times[int(count * 0.5)],
            "p95_ms": times[int(count * 0.95)],
            "p99_ms": times[int(count * 0.99)],
        }

    def get_all_stats(self) -> Dict[str, Dict[str, float]]:
        """Get statistics for all operations.

        Returns:
            Dictionary mapping operation names to statistics
        """
        return {op: self.get_stats(op) for op in self.operations}


# Global performance monitor instance
_performance_monitor: Optional[PerformanceMonitor] = None


def get_performance_monitor() -> PerformanceMonitor:
    """Get global performance monitor instance.

    Returns:
        PerformanceMonitor instance
    """
    global _performance_monitor
    if _performance_monitor is None:
        _performance_monitor = PerformanceMonitor()
    return _performance_monitor
