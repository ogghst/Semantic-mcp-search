"""
Metrics collection system with Prometheus-compatible format.

Provides:
- Counter: requests_total, errors_total
- Histogram: request_duration, indexing_duration
- Gauge: files_indexed, vector_count, cache_size
- Prometheus-compatible text format export
"""

import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

from ..config import get_settings
from .logger import get_logger


class Metric:
    """Base class for metrics."""

    def __init__(self, name: str, description: str, labels: Optional[List[str]] = None):
        """Initialize metric.

        Args:
            name: Metric name
            description: Metric description
            labels: Label names for this metric
        """
        self.name = name
        self.description = description
        self.labels = labels or []
        self.created_at = datetime.utcnow()

    def to_prometheus(self) -> str:
        """Convert to Prometheus text format."""
        lines = [
            f"# HELP {self.name} {self.description}",
            f"# TYPE {self.name} {self.metric_type()}",
        ]
        lines.extend(self._metric_lines())
        return "\n".join(lines)

    def metric_type(self) -> str:
        """Return Prometheus metric type."""
        raise NotImplementedError

    def _metric_lines(self) -> List[str]:
        """Return metric-specific lines."""
        raise NotImplementedError


class Counter(Metric):
    """Counter metric that only increases."""

    def __init__(
        self,
        name: str,
        description: str,
        labels: Optional[List[str]] = None,
    ):
        """Initialize counter."""
        super().__init__(name, description, labels)
        self._value = 0.0
        self._labeled_values: Dict[Tuple[str, ...], float] = defaultdict(float)

    def metric_type(self) -> str:
        """Return counter type."""
        return "counter"

    def inc(self, value: float = 1.0, labels: Optional[Dict[str, str]] = None) -> None:
        """Increment counter.

        Args:
            value: Amount to increment (default 1.0)
            labels: Label values for this increment
        """
        if labels:
            label_tuple = tuple(labels.get(k, "") for k in self.labels)
            self._labeled_values[label_tuple] += value
        else:
            self._value += value

    def get(self, labels: Optional[Dict[str, str]] = None) -> float:
        """Get current value.

        Args:
            labels: Label values to retrieve

        Returns:
            Current counter value
        """
        if labels:
            label_tuple = tuple(labels.get(k, "") for k in self.labels)
            return self._labeled_values.get(label_tuple, 0.0)
        return self._value

    def _metric_lines(self) -> List[str]:
        """Generate metric lines."""
        lines = []

        # Main value
        if self._value > 0:
            lines.append(f"{self.name} {self._value}")

        # Labeled values
        for label_tuple, value in self._labeled_values.items():
            if value > 0:
                label_str = ",".join(
                    f'{k}="{v}"' for k, v in zip(self.labels, label_tuple) if v
                )
                if label_str:
                    lines.append(f'{self.name}{{{label_str}}} {value}')
                else:
                    lines.append(f"{self.name} {value}")

        return lines


class Gauge(Metric):
    """Gauge metric that can go up or down."""

    def __init__(
        self,
        name: str,
        description: str,
        labels: Optional[List[str]] = None,
    ):
        """Initialize gauge."""
        super().__init__(name, description, labels)
        self._value = 0.0
        self._labeled_values: Dict[Tuple[str, ...], float] = defaultdict(float)

    def metric_type(self) -> str:
        """Return gauge type."""
        return "gauge"

    def set(self, value: float, labels: Optional[Dict[str, str]] = None) -> None:
        """Set gauge value.

        Args:
            value: New value
            labels: Label values for this set
        """
        if labels:
            label_tuple = tuple(labels.get(k, "") for k in self.labels)
            self._labeled_values[label_tuple] = value
        else:
            self._value = value

    def inc(self, value: float = 1.0, labels: Optional[Dict[str, str]] = None) -> None:
        """Increment gauge.

        Args:
            value: Amount to increment
            labels: Label values for this increment
        """
        if labels:
            label_tuple = tuple(labels.get(k, "") for k in self.labels)
            self._labeled_values[label_tuple] += value
        else:
            self._value += value

    def dec(self, value: float = 1.0, labels: Optional[Dict[str, str]] = None) -> None:
        """Decrement gauge.

        Args:
            value: Amount to decrement
            labels: Label values for this decrement
        """
        if labels:
            label_tuple = tuple(labels.get(k, "") for k in self.labels)
            self._labeled_values[label_tuple] -= value
        else:
            self._value -= value

    def get(self, labels: Optional[Dict[str, str]] = None) -> float:
        """Get current value.

        Args:
            labels: Label values to retrieve

        Returns:
            Current gauge value
        """
        if labels:
            label_tuple = tuple(labels.get(k, "") for k in self.labels)
            return self._labeled_values.get(label_tuple, 0.0)
        return self._value

    def _metric_lines(self) -> List[str]:
        """Generate metric lines."""
        lines = []

        # Main value
        lines.append(f"{self.name} {self._value}")

        # Labeled values
        for label_tuple, value in self._labeled_values.items():
            label_str = ",".join(
                f'{k}="{v}"' for k, v in zip(self.labels, label_tuple) if v
            )
            if label_str:
                lines.append(f'{self.name}{{{label_str}}} {value}')
            else:
                lines.append(f"{self.name} {value}")

        return lines


class Histogram(Metric):
    """Histogram metric with configurable buckets."""

    DEFAULT_BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)

    def __init__(
        self,
        name: str,
        description: str,
        buckets: Optional[Tuple[float, ...]] = None,
        labels: Optional[List[str]] = None,
    ):
        """Initialize histogram.

        Args:
            name: Metric name
            description: Metric description
            buckets: Bucket boundaries (must be sorted)
            labels: Label names
        """
        super().__init__(name, description, labels)
        self.buckets = buckets or self.DEFAULT_BUCKETS
        self._sum = 0.0
        self._count = 0
        self._bucket_counts: List[float] = [0.0] * len(self.buckets)
        self._labeled_data: Dict[Tuple[str, ...], Dict[str, float]] = defaultdict(
            lambda: {
                "sum": 0.0,
                "count": 0,
                "buckets": [0.0] * len(self.buckets),
            }
        )

    def metric_type(self) -> str:
        """Return histogram type."""
        return "histogram"

    def observe(self, value: float, labels: Optional[Dict[str, str]] = None) -> None:
        """Observe a value.

        Args:
            value: Value to observe
            labels: Label values for this observation
        """
        if labels:
            label_tuple = tuple(labels.get(k, "") for k in self.labels)
            data = self._labeled_data[label_tuple]
            data["sum"] += value
            data["count"] += 1
            for i, bucket in enumerate(self.buckets):
                if value <= bucket:
                    data["buckets"][i] += 1
        else:
            self._sum += value
            self._count += 1
            for i, bucket in enumerate(self.buckets):
                if value <= bucket:
                    self._bucket_counts[i] += 1

    def time(self, labels: Optional[Dict[str, str]] = None):
        """Context manager for timing operations.

        Args:
            labels: Label values for this timing

        Example:
            with histogram.time():
                # Do work
                ...
        """
        return HistogramTimer(self, labels)

    def _metric_lines(self) -> List[str]:
        """Generate metric lines."""
        lines = []

        # Main histogram
        for i, bucket in enumerate(self.buckets):
            lines.append(f'{self.name}_bucket{{le="{bucket}"}} {self._bucket_counts[i]}')

        # +Inf bucket
        lines.append(f'{self.name}_bucket{{le="+Inf"}} {self._count}')
        lines.append(f"{self.name}_sum {self._sum}")
        lines.append(f"{self.name}_count {self._count}")

        # Labeled histograms
        for label_tuple, data in self._labeled_data.items():
            label_str = ",".join(
                f'{k}="{v}"' for k, v in zip(self.labels, label_tuple) if v
            )

            for i, bucket in enumerate(self.buckets):
                lines.append(
                    f'{self.name}_bucket{{{label_str},le="{bucket}"}} {data["buckets"][i]}'
                )

            lines.append(f'{self.name}_bucket{{{label_str},le="+Inf"}} {data["count"]}')
            lines.append(f"{self.name}_sum{{{label_str}}} {data['sum']}")
            lines.append(f"{self.name}_count{{{label_str}}} {data['count']}")

        return lines


class HistogramTimer:
    """Timer for histogram observations."""

    def __init__(self, histogram: Histogram, labels: Optional[Dict[str, str]]):
        """Initialize timer.

        Args:
            histogram: Histogram to observe
            labels: Label values
        """
        self.histogram = histogram
        self.labels = labels
        self.start_time = None

    def __enter__(self):
        """Start timer."""
        self.start_time = time.time()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Stop timer and record observation."""
        if self.start_time is not None:
            duration = time.time() - self.start_time
            self.histogram.observe(duration, self.labels)


class MetricsCollector:
    """Centralized metrics collection."""

    def __init__(self):
        """Initialize metrics collector."""
        self.metrics: Dict[str, Metric] = {}
        self.logger = get_logger("metrics")

        # Initialize default metrics
        self._init_default_metrics()

    def _init_default_metrics(self):
        """Initialize default application metrics."""
        # Counters
        self.counter(
            "requests_total",
            "Total number of requests",
            labels=["endpoint", "method"]
        )
        self.counter(
            "errors_total",
            "Total number of errors",
            labels=["component", "operation", "error_type"]
        )

        # Histograms
        self.histogram(
            "request_duration_seconds",
            "Request duration in seconds",
            labels=["endpoint", "method"]
        )
        self.histogram(
            "indexing_duration_seconds",
            "Indexing operation duration in seconds",
            labels=["operation"]
        )
        self.histogram(
            "embedding_duration_seconds",
            "Embedding generation duration in seconds",
            labels=["provider", "model"]
        )
        self.histogram(
            "search_duration_seconds",
            "Search query duration in seconds",
            labels=["query_type"]
        )

        # Gauges
        self.gauge(
            "files_indexed",
            "Number of files currently indexed",
            labels=["language"]
        )
        self.gauge(
            "vectors_stored",
            "Number of vectors in storage",
        )
        self.gauge(
            "cache_size_mb",
            "Cache size in MB",
            labels=["cache_type"]
        )
        self.gauge(
            "active_connections",
            "Number of active connections",
        )
        self.gauge(
            "queue_size",
            "Size of processing queue",
            labels=["queue_name"]
        )

    def counter(self, name: str, description: str, labels: Optional[List[str]] = None) -> Counter:
        """Get or create a counter metric.

        Args:
            name: Metric name
            description: Metric description
            labels: Label names

        Returns:
            Counter instance
        """
        if name not in self.metrics:
            self.metrics[name] = Counter(name, description, labels)
            self.logger.debug(f"Created counter metric: {name}")
        return self.metrics[name]

    def gauge(self, name: str, description: str, labels: Optional[List[str]] = None) -> Gauge:
        """Get or create a gauge metric.

        Args:
            name: Metric name
            description: Metric description
            labels: Label names

        Returns:
            Gauge instance
        """
        if name not in self.metrics:
            self.metrics[name] = Gauge(name, description, labels)
            self.logger.debug(f"Created gauge metric: {name}")
        return self.metrics[name]

    def histogram(
        self,
        name: str,
        description: str,
        buckets: Optional[Tuple[float, ...]] = None,
        labels: Optional[List[str]] = None
    ) -> Histogram:
        """Get or create a histogram metric.

        Args:
            name: Metric name
            description: Metric description
            buckets: Bucket boundaries
            labels: Label names

        Returns:
            Histogram instance
        """
        if name not in self.metrics:
            self.metrics[name] = Histogram(name, description, buckets, labels)
            self.logger.debug(f"Created histogram metric: {name}")
        return self.metrics[name]

    def export_prometheus(self) -> str:
        """Export all metrics in Prometheus text format.

        Returns:
            Prometheus-formatted metrics string
        """
        lines = []
        for metric in self.metrics.values():
            lines.append(metric.to_prometheus())
            lines.append("")  # Empty line between metrics

        return "\n".join(lines)

    def reset(self):
        """Reset all metrics (useful for testing)."""
        self.metrics.clear()
        self._init_default_metrics()
        self.logger.info("Metrics reset")

    def get_metric_summary(self) -> Dict[str, Dict[str, Union[int, float]]]:
        """Get summary of all metrics.

        Returns:
            Dictionary with metric names and their values
        """
        summary = {}

        for name, metric in self.metrics.items():
            if isinstance(metric, Counter):
                summary[name] = {"value": metric.get(), "type": "counter"}
            elif isinstance(metric, Gauge):
                summary[name] = {"value": metric.get(), "type": "gauge"}
            elif isinstance(metric, Histogram):
                summary[name] = {
                    "count": metric._count,
                    "sum": metric._sum,
                    "type": "histogram"
                }

        return summary


# Global metrics collector instance
_metrics_collector: Optional[MetricsCollector] = None


def get_metrics_collector() -> MetricsCollector:
    """Get global metrics collector instance.

    Returns:
        MetricsCollector instance
    """
    global _metrics_collector
    if _metrics_collector is None:
        _metrics_collector = MetricsCollector()
    return _metrics_collector


def track_request_duration(endpoint: str, method: str = "GET"):
    """Decorator to track request duration.

    Args:
        endpoint: Endpoint name
        method: HTTP method

    Example:
        @track_request_duration("semantic_search", "POST")
        def search_handler(query):
            ...
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            collector = get_metrics_collector()

            # Increment request counter
            collector.counter("requests_total").inc(
                labels={"endpoint": endpoint, "method": method}
            )

            # Time the request
            histogram = collector.histogram("request_duration_seconds")
            with histogram.time(labels={"endpoint": endpoint, "method": method}):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    # Increment error counter
                    collector.counter("errors_total").inc(
                        labels={
                            "component": endpoint,
                            "operation": func.__name__,
                            "error_type": type(e).__name__
                        }
                    )
                    raise

        return wrapper
    return decorator
