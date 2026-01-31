"""
Tests for the monitoring system.
"""

import asyncio
import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from semantic_search.monitoring import (
    get_logger,
    LoggerContext,
    get_metrics_collector,
    get_health_checker,
    profile_function,
)
from semantic_search.monitoring.health import (
    FileSystemHealthCheck,
    ComponentHealthCheck,
    HealthStatus,
)
from semantic_search.monitoring.metrics import Counter, Gauge, Histogram


class TestStructuredLogging:
    """Test structured logging functionality."""

    def test_get_logger(self):
        """Test logger creation."""
        logger = get_logger("test_component")
        assert logger is not None
        assert logger.logger.name == "test_component"

    def test_logger_context(self, caplog):
        """Test logger context manager."""
        logger = get_logger("test_context")

        with LoggerContext(
            logger,
            component="test",
            operation="test_operation",
            enable_profiling=False,
        ):
            pass

        # Context should complete without errors
        assert True

    def test_log_levels(self):
        """Test different log levels."""
        logger = get_logger("test_levels")

        # Should not raise exceptions
        logger.debug("Debug message")
        logger.info("Info message")
        logger.warning("Warning message")
        logger.error("Error message")


class TestMetricsCollection:
    """Test metrics collection functionality."""

    def test_counter(self):
        """Test counter metric."""
        collector = get_metrics_collector()
        counter = collector.counter("test_counter", "Test counter")

        counter.inc()
        assert counter.get() == 1.0

        counter.inc(5.0)
        assert counter.get() == 6.0

    def test_counter_with_labels(self):
        """Test counter with labels."""
        collector = get_metrics_collector()
        counter = collector.counter(
            "test_labeled_counter",
            "Test labeled counter",
            labels=["endpoint", "method"]
        )

        counter.inc(labels={"endpoint": "test", "method": "GET"})
        assert counter.get(labels={"endpoint": "test", "method": "GET"}) == 1.0

    def test_gauge(self):
        """Test gauge metric."""
        collector = get_metrics_collector()
        gauge = collector.gauge("test_gauge", "Test gauge")

        gauge.set(10.0)
        assert gauge.get() == 10.0

        gauge.inc(5.0)
        assert gauge.get() == 15.0

        gauge.dec(3.0)
        assert gauge.get() == 12.0

    def test_histogram(self):
        """Test histogram metric."""
        collector = get_metrics_collector()
        histogram = collector.histogram("test_histogram", "Test histogram")

        histogram.observe(0.5)
        histogram.observe(1.5)
        histogram.observe(2.5)

        assert histogram._count == 3
        assert histogram._sum == 4.5

    def test_histogram_timer(self):
        """Test histogram timer context manager."""
        collector = get_metrics_collector()
        histogram = collector.histogram("test_timer", "Test timer")

        with histogram.time():
            # Simulate some work
            pass

        assert histogram._count == 1

    def test_prometheus_export(self):
        """Test Prometheus format export."""
        collector = get_metrics_collector()

        # Add some data
        collector.counter("test_export").inc(5)
        collector.gauge("test_gauge_export").set(10)

        metrics_text = collector.export_prometheus()

        assert "# HELP test_export" in metrics_text
        assert "# TYPE test_export counter" in metrics_text
        assert "test_export 5" in metrics_text

    def test_metrics_summary(self):
        """Test metrics summary."""
        collector = get_metrics_collector()

        counter = collector.counter("test_summary_counter", "Test")
        counter.inc(10)

        gauge = collector.gauge("test_summary_gauge", "Test")
        gauge.set(25)

        summary = collector.get_metric_summary()

        assert "test_summary_counter" in summary
        assert summary["test_summary_counter"]["type"] == "counter"
        assert summary["test_summary_counter"]["value"] == 10

        assert "test_summary_gauge" in summary
        assert summary["test_summary_gauge"]["type"] == "gauge"
        assert summary["test_summary_gauge"]["value"] == 25


class TestHealthChecks:
    """Test health check functionality."""

    @pytest.mark.asyncio
    async def test_filesystem_health_check(self):
        """Test filesystem health check."""
        # Use temp directory for testing
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            check = FileSystemHealthCheck(Path(tmpdir), "Test filesystem")
            result = await check.check()

            assert result.status == HealthStatus.HEALTHY
            assert "accessible" in result.message.lower()

    @pytest.mark.asyncio
    async def test_component_health_check_success(self):
        """Test component health check with successful check."""
        async def success_check():
            return True

        check = ComponentHealthCheck("test_component", success_check)
        result = await check.check()

        assert result.status == HealthStatus.HEALTHY
        assert "healthy" in result.message.lower()

    @pytest.mark.asyncio
    async def test_component_health_check_failure(self):
        """Test component health check with failed check."""
        async def failure_check():
            return False

        check = ComponentHealthCheck("test_component", failure_check)
        result = await check.check()

        assert result.status == HealthStatus.UNHEALTHY

    @pytest.mark.asyncio
    async def test_liveness_check(self):
        """Test liveness endpoint."""
        checker = get_health_checker()
        result = await checker.check_liveness()

        assert result["status"] == "alive"
        assert "timestamp" in result

    @pytest.mark.asyncio
    async def test_readiness_check(self):
        """Test readiness endpoint."""
        checker = get_health_checker()

        # Add a simple check
        async def simple_check():
            return True

        checker.register(
            ComponentHealthCheck("simple", simple_check, "Simple check")
        )

        result = await checker.check_readiness()

        assert "status" in result
        assert "ready" in result
        assert "checks" in result
        assert isinstance(result["checks"], list)

    def test_register_unregister(self):
        """Test registering and unregistering health checks."""
        checker = get_health_checker()

        async def dummy_check():
            return True

        check = ComponentHealthCheck("dummy", dummy_check)

        # Register
        checker.register(check)
        assert "dummy" in checker.list_checks()

        # Unregister
        checker.unregister("dummy")
        assert "dummy" not in checker.list_checks()


class TestProfiling:
    """Test profiling functionality."""

    def test_profile_function_decorator(self):
        """Test function profiling decorator."""
        @profile_function("test_operation")
        def test_function():
            return 42

        result = test_function()
        assert result == 42

    def test_slow_operation_detection(self):
        """Test slow operation detection."""
        from semantic_search.monitoring.profiler import analyze_slow_queries

        queries = [
            {"query": "fast", "duration_ms": 100},
            {"query": "slow", "duration_ms": 1500},
            {"query": "very slow", "duration_ms": 2000},
        ]

        slow = analyze_slow_queries(queries, threshold_ms=1000)

        assert len(slow) == 2
        assert slow[0]["query"] == "slow"
        assert slow[0]["excess_ms"] == 500


class TestIntegration:
    """Integration tests for monitoring system."""

    @pytest.mark.asyncio
    async def test_end_to_end_monitoring(self):
        """Test end-to-end monitoring flow."""
        # Get components
        logger = get_logger("integration_test")
        metrics = get_metrics_collector()
        health = get_health_checker()

        # Log with context
        with LoggerContext(logger, component="test", operation="integration"):
            # Track metrics
            metrics.counter("integration_operations").inc()
            metrics.gauge("integration_status").set(1)

            with metrics.histogram("integration_duration").time():
                await asyncio.sleep(0.01)

        # Check health
        liveness = await health.check_liveness()
        assert liveness["status"] == "alive"

    def test_sensitive_data_redaction(self):
        """Test that sensitive data is redacted in logs."""
        from semantic_search.monitoring.logger import SensitiveDataFilter

        message = "Connecting with api_key=sk-1234567890 and token=abc123"

        redacted = SensitiveDataFilter.redact(message)

        assert "sk-1234567890" not in redacted
        assert "[REDACTED api_key]" in redacted or "[REDACTED token]" in redacted


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
