"""
OpenTelemetry integration for distributed tracing.

This example shows how to integrate OpenTelemetry for advanced monitoring
with distributed tracing, metrics, and logs.
"""

import time
from contextlib import contextmanager
from typing import Optional

# Optional OpenTelemetry imports
try:
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry import metrics
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader, ConsoleMetricExporter
    from opentelemetry import logs
    from opentelemetry.sdk.logs import LoggerProvider
    from opentelemetry.sdk.logs.export import BatchLogRecordProcessor, ConsoleLogRecordExporter

    OPENTELEMETRY_AVAILABLE = True
except ImportError:
    OPENTELEMETRY_AVAILABLE = False
    print("OpenTelemetry not installed. Install with: pip install opentelemetry-api opentelemetry-sdk")


class OpenTelemetryIntegration:
    """OpenTelemetry integration for semantic search."""

    def __init__(
        self,
        service_name: str = "semantic-search",
        service_version: str = "1.0.0",
        enable_tracing: bool = True,
        enable_metrics: bool = True,
        enable_logging: bool = True,
        export_console: bool = True,
    ):
        """Initialize OpenTelemetry integration.

        Args:
            service_name: Service name for resource identification
            service_version: Service version
            enable_tracing: Enable distributed tracing
            enable_metrics: Enable metrics collection
            enable_logging: Enable logging integration
            export_console: Export to console (for development)
        """
        if not OPENTELEMETRY_AVAILABLE:
            raise ImportError("OpenTelemetry packages not installed")

        self.service_name = service_name
        self.service_version = service_version
        self.enable_tracing = enable_tracing
        self.enable_metrics = enable_metrics
        self.enable_logging = enable_logging

        # Create resource
        self.resource = Resource.create({
            "service.name": service_name,
            "service.version": service_version,
        })

        # Initialize components
        self._setup_tracing(export_console)
        self._setup_metrics(export_console)
        self._setup_logging(export_console)

    def _setup_tracing(self, export_console: bool):
        """Setup distributed tracing."""
        if not self.enable_tracing:
            self.tracer = None
            return

        # Create tracer provider
        tracer_provider = TracerProvider(resource=self.resource)

        if export_console:
            # Export to console for development
            span_processor = BatchSpanProcessor(ConsoleSpanExporter())
            tracer_provider.add_span_processor(span_processor)

        # Set global tracer provider
        trace.set_tracer_provider(tracer_provider)

        # Get tracer
        self.tracer = trace.get_tracer(__name__)

    def _setup_metrics(self, export_console: bool):
        """Setup metrics collection."""
        if not self.enable_metrics:
            self.meter = None
            return

        # Create meter provider
        if export_console:
            reader = PeriodicExportingMetricReader(ConsoleMetricExporter())
        else:
            # Use your preferred exporter (OTLP, Prometheus, etc.)
            from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
            from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
            reader = PeriodicExportingMetricReader(OTLPMetricExporter())

        meter_provider = MeterProvider(metric_readers=[reader], resource=self.resource)
        metrics.set_meter_provider(meter_provider)

        # Get meter
        self.meter = metrics.get_meter(__name__)

        # Create instruments
        self.request_counter = self.meter.create_counter(
            "semantic_search_requests_total",
            description="Total number of search requests"
        )

        self.request_duration = self.meter.create_histogram(
            "semantic_search_request_duration_ms",
            description="Search request duration in milliseconds"
        )

        self.indexing_duration = self.meter.create_histogram(
            "semantic_search_indexing_duration_ms",
            description="Indexing operation duration in milliseconds"
        )

    def _setup_logging(self, export_console: bool):
        """Setup logging integration."""
        if not self.enable_logging:
            self.logger_provider = None
            return

        # Create logger provider
        logger_provider = LoggerProvider(resource=self.resource)

        if export_console:
            # Export to console
            log_exporter = ConsoleLogRecordExporter()
            logger_provider.add_log_record_processor(BatchLogRecordProcessor(log_exporter))

        # Set global logger provider
        logs.set_logger_provider(logger_provider)

        self.logger_provider = logger_provider
        self.otel_logger = logs.get_logger(__name__)

    @contextmanager
    def trace_operation(self, operation_name: str, **attributes):
        """Context manager for tracing an operation.

        Args:
            operation_name: Name of the operation
            **attributes: Span attributes

        Example:
            with otel.trace_operation("index_file", file_path="test.py"):
                # Your code here
                ...
        """
        if not self.tracer:
            yield
            return

        with self.tracer.start_as_current_span(operation_name) as span:
            # Add attributes
            for key, value in attributes.items():
                span.set_attribute(key, str(value))

            # Record start time
            start_time = time.time()

            try:
                yield

            except Exception as e:
                # Record exception
                span.record_exception(e)
                span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
                raise

            finally:
                # Record duration
                duration_ms = (time.time() - start_time) * 1000
                span.set_attribute("duration_ms", duration_ms)

    def record_request(self, endpoint: str, method: str, duration_ms: float):
        """Record a request metric.

        Args:
            endpoint: API endpoint
            method: HTTP method
            duration_ms: Request duration in milliseconds
        """
        if self.request_counter:
            self.request_counter.add(1, {"endpoint": endpoint, "method": method})

        if self.request_duration:
            self.request_duration.record(duration_ms, {"endpoint": endpoint, "method": method})

    def record_indexing(self, operation: str, duration_ms: float):
        """Record an indexing operation metric.

        Args:
            operation: Operation name
            duration_ms: Duration in milliseconds
        """
        if self.indexing_duration:
            self.indexing_duration.record(duration_ms, {"operation": operation})

    def shutdown(self):
        """Shutdown OpenTelemetry SDK."""
        if self.tracer:
            trace.get_tracer_provider().shutdown()

        if self.meter:
            metrics.get_meter_provider().shutdown()

        if self.logger_provider:
            self.logger_provider.shutdown()


class TracedService:
    """Example service with OpenTelemetry tracing."""

    def __init__(self, otel: Optional[OpenTelemetryIntegration] = None):
        """Initialize traced service.

        Args:
            otel: OpenTelemetry integration instance
        """
        self.otel = otel

    async def index_file(self, file_path: str):
        """Index a file with tracing."""
        with self.otel.trace_operation("index_file", file_path=file_path):
            # Simulate work
            await asyncio.sleep(0.1)

            # Record metric
            self.otel.record_indexing("index_file", 100)

            return {"status": "success", "file": file_path}

    async def search(self, query: str):
        """Search with tracing."""
        with self.otel.trace_operation("semantic_search", query=query):
            # Simulate work
            await asyncio.sleep(0.05)

            # Record metric
            self.otel.record_request("/search", "POST", 50)

            return {"results": [], "count": 0}


async def main():
    """Example usage."""

    if not OPENTELEMETRY_AVAILABLE:
        print("OpenTelemetry not available. Install with:")
        print("pip install opentelemetry-api opentelemetry-sdk")
        return

    # Initialize OpenTelemetry
    otel = OpenTelemetryIntegration(
        service_name="semantic-search",
        service_version="1.0.0",
        export_console=True,  # Export to console for demo
    )

    # Create traced service
    service = TracedService(otel)

    # Perform operations
    await service.index_file("test.py")
    await service.search("authentication")

    # Shutdown
    otel.shutdown()


# Integration with existing monitoring
"""
from semantic_search.monitoring import get_logger, get_metrics_collector
from opentelemetry_integration import OpenTelemetryIntegration

# Initialize both monitoring systems
logger = get_logger("semantic_search")
metrics = get_metrics_collector()
otel = OpenTelemetryIntegration()

# Use together
async def monitored_operation():
    with otel.trace_operation("complex_operation", user_id="123"):
        # OpenTelemetry trace

        with LoggerContext(logger, component="service", operation="complex_operation"):
            # Structured logging

            with metrics.histogram("operation_duration_seconds").time():
                # Metrics collection

                # Your code here
                pass

# This gives you:
# - Distributed traces (OpenTelemetry)
# - Structured logs (JSON to files/console)
# - Prometheus metrics (for scraping)
"""


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
