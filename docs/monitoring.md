# Monitoring Guide

This guide covers the monitoring and observability features of the Semantic Search MCP Server.

## Table of Contents

1. [Structured Logging](#structured-logging)
2. [Metrics Collection](#metrics-collection)
3. [Health Checks](#health-checks)
4. [Performance Profiling](#performance-profiling)
5. [Alerting](#alerting)
6. [Integration Examples](#integration-examples)

## Structured Logging

### Overview

The logging system provides JSON-formatted structured logs with contextual information, making it easy to parse and analyze logs programmatically.

### Features

- **JSON Format**: All logs are formatted as JSON for machine parsing
- **Log Levels**: DEBUG, INFO, WARNING, ERROR, CRITICAL
- **Contextual Logging**: Request ID, component, operation tracking
- **Performance Metrics**: Automatic duration and memory tracking
- **Sensitive Data Redaction**: Automatic redaction of API keys, tokens, passwords

### Basic Usage

```python
from semantic_search.monitoring import get_logger

# Get a logger instance
logger = get_logger("my_component", component="indexer")

# Log with context
logger.info(
    "Starting file indexing",
    operation="index_file",
    file_path="src/main.py",
    file_size=1024
)

# Log errors
logger.error(
    "Failed to parse file",
    operation="parse",
    file_path="src/main.py",
    error="Syntax error at line 42"
)
```

### Context Manager

```python
from semantic_search.monitoring import LoggerContext

with LoggerContext(
    logger,
    component="indexer",
    operation="index_file",
    enable_profiling=True
):
    # Your code here
    # Automatically logs:
    # - Operation start
    # - Duration and memory usage on completion
    # - Any exceptions with full context
    pass
```

### Log Decorator

```python
from semantic_search.monitoring import log_duration

@log_duration()
def my_function():
    # Automatically logs function execution time and memory
    pass
```

### Log Format

Each log entry includes:

```json
{
  "timestamp": "2025-01-31T12:34:56.789Z",
  "level": "INFO",
  "logger": "indexer",
  "message": "Starting file indexing",
  "module": "indexer",
  "function": "index_file",
  "line": 42,
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "component": "indexer",
  "operation": "index_file",
  "duration_ms": 123.45,
  "memory_mb": 2.34
}
```

### Configuration

Logging is configured via environment variables:

```bash
# Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
export LOG_LEVEL=INFO

# Logs directory
export PATHS_LOGS_DIR=./logs
```

### Sensitive Data Redaction

The system automatically redacts sensitive information:

- API keys
- Authentication tokens
- Passwords
- Secrets
- Bearer tokens

Example:
```python
logger.info("Connecting with api_key=sk-1234567890")
# Output: "Connecting with [REDACTED api_key]"
```

## Metrics Collection

### Overview

The metrics system provides Prometheus-compatible metrics for monitoring application performance and resource usage.

### Metric Types

#### Counter

Counters only increase and are used for counting events:

```python
from semantic_search.monitoring import get_metrics_collector

metrics = get_metrics_collector()

# Increment counter
metrics.counter("requests_total").inc(
    labels={"endpoint": "search", "method": "POST"}
)

# Increment by custom value
metrics.counter("errors_total").inc(
    value=5,
    labels={"component": "indexer", "error_type": "timeout"}
)
```

#### Gauge

Gauges can go up or down and are used for current values:

```python
# Set gauge value
metrics.gauge("files_indexed").set(
    1234,
    labels={"language": "python"}
)

# Increment/decrement
metrics.gauge("active_connections").inc()
metrics.gauge("active_connections").dec()
```

#### Histogram

Histograms track distributions of values:

```python
# Observe a value
metrics.histogram("request_duration_seconds").observe(0.123)

# Time a function
with metrics.histogram("indexing_duration_seconds").time(
    labels={"operation": "chunk"}
):
    # Your code here
    pass
```

### Available Metrics

#### Counters

- `requests_total` - Total number of requests (labels: endpoint, method)
- `errors_total` - Total number of errors (labels: component, operation, error_type)

#### Histograms

- `request_duration_seconds` - Request duration (labels: endpoint, method)
- `indexing_duration_seconds` - Indexing operation duration (labels: operation)
- `embedding_duration_seconds` - Embedding generation duration (labels: provider, model)
- `search_duration_seconds` - Search query duration (labels: query_type)

#### Gauges

- `files_indexed` - Number of files indexed (labels: language)
- `vectors_stored` - Number of vectors in storage
- `cache_size_mb` - Cache size in MB (labels: cache_type)
- `active_connections` - Number of active connections
- `queue_size` - Size of processing queues (labels: queue_name)
- `service_ready` - Service readiness status (1 = ready, 0 = not ready)

### Custom Metrics

Create custom metrics for your use cases:

```python
metrics = get_metrics_collector()

# Create custom counter
counter = metrics.counter(
    name="custom_operations_total",
    description="Total custom operations",
    labels=["operation_type", "status"]
)
counter.inc(labels={"operation_type": "sync", "status": "success"})

# Create custom histogram
histogram = metrics.histogram(
    name="custom_processing_seconds",
    description="Custom processing duration",
    buckets=(0.1, 0.5, 1.0, 5.0, 10.0),
    labels=["operation"]
)
histogram.observe(2.3, labels={"operation": "transform"})
```

### Prometheus Integration

#### 1. Add to Prometheus Configuration

```yaml
# prometheus.yml
scrape_configs:
  - job_name: 'semantic-search'
    static_configs:
      - targets: ['localhost:8000']
    metrics_path: '/__monitoring/metrics'
    scrape_interval: 15s
```

#### 2. Query Metrics

```promql
# Request rate
rate(requests_total[5m])

# Error rate
rate(errors_total[5m])

# P95 latency
histogram_quantile(0.95, rate(request_duration_seconds_bucket[5m]))

# Files indexed over time
files_indexed
```

#### 3. Example Grafana Dashboard

Create panels for:

- Request rate: `rate(requests_total[5m])`
- Error rate: `rate(errors_total[5m])`
- P95 latency: `histogram_quantile(0.95, rate(request_duration_seconds_bucket[5m]))`
- Files indexed: `files_indexed`
- Memory usage: `cache_size_mb{cache_type="embeddings"}`

## Health Checks

### Overview

Health checks provide liveness and readiness probes for container orchestration and monitoring systems.

### Endpoints

#### Liveness: `GET /__monitoring/health`

Simple liveness check - returns quickly if the service is alive.

```bash
curl http://localhost:8000/__monitoring/health
```

Response:
```json
{
  "status": "alive",
  "timestamp": "2025-01-31T12:34:56.789Z"
}
```

#### Readiness: `GET /__monitoring/ready`

Full readiness check - verifies all dependencies are available.

```bash
curl http://localhost:8000/__monitoring/ready
```

Response:
```json
{
  "status": "healthy",
  "ready": true,
  "timestamp": "2025-01-31T12:34:56.789Z",
  "checks": [
    {
      "status": "healthy",
      "component": "filesystem_vectorstore",
      "message": "Filesystem is accessible: ./data/vectorstore",
      "timestamp": "2025-01-31T12:34:56.789Z",
      "response_time_ms": 2.34,
      "details": {
        "path": "./data/vectorstore",
        "type": "directory"
      }
    },
    {
      "status": "healthy",
      "component": "filesystem_codebase",
      "message": "Filesystem is accessible: ./codebase",
      "timestamp": "2025-01-31T12:34:56.789Z",
      "response_time_ms": 1.23
    },
    {
      "status": "healthy",
      "component": "memory",
      "message": "Memory usage normal: 234.56 MB",
      "timestamp": "2025-01-31T12:34:56.789Z",
      "details": {
        "rss_mb": 234.56,
        "threshold_mb": 1000.0
      }
    }
  ]
}
```

#### Component Check: `GET /__monitoring/health/{component}`

Check a specific component:

```bash
curl http://localhost:8000/__monitoring/health/memory
```

### Custom Health Checks

Register custom health checks:

```python
from semantic_search.monitoring import get_health_checker
from semantic_search.monitoring.health import ComponentHealthCheck

checker = get_health_checker()

# Define check function
async def check_database():
    # Your database check logic here
    return True

# Register check
checker.register(
    ComponentHealthCheck(
        name="database",
        check_function=check_database,
        description="Database connectivity check"
    )
)
```

### Kubernetes Integration

#### Liveness Probe

```yaml
livenessProbe:
  httpGet:
    path: /__monitoring/health
    port: 8000
  initialDelaySeconds: 10
  periodSeconds: 10
  timeoutSeconds: 5
  failureThreshold: 3
```

#### Readiness Probe

```yaml
readinessProbe:
  httpGet:
    path: /__monitoring/ready
    port: 8000
  initialDelaySeconds: 5
  periodSeconds: 5
  timeoutSeconds: 3
  failureThreshold: 3
```

## Performance Profiling

### Overview

The profiling system helps identify performance bottlenecks through cProfile and memory profiling.

### Enabling Profiling

```python
from semantic_search.monitoring.profiler import get_profiler

profiler = get_profiler()
profiler.enable_profiling = True  # Enable profiling
profiler.slow_threshold_ms = 1000.0  # Log operations > 1s
```

### Function Profiling

```python
from semantic_search.monitoring import profile_function

@profile_function()
def my_function():
    # Function will be profiled
    pass
```

### Context Manager Profiling

```python
from semantic_search.monitoring import profile_context

with profile_context("indexing", labels={"language": "python"}):
    # Code to profile
    pass
```

### Memory Profiling

```python
from semantic_search.monitoring import profile_memory

@profile_memory()
def memory_intensive_function():
    # Memory usage will be tracked
    pass
```

### Profiling Results

When profiling is enabled, results are saved to the configured output directory:

```
.prof/
├── indexing_1234567890.prof      # Binary profiling data
├── indexing_1234567890.txt       # Human-readable stats
└── search_1234567891.prof
```

### Analyzing Results

```bash
# View profiling results
python -m pstats indexing_1234567890.prof

# Sort by cumulative time
>>> stats.strip_dirs()
>>> stats.sort_stats('cumulative')
>>> stats.print_stats(20)

# Generate snakeviz visualization
pip install snakeviz
snakeviz indexing_1234567890.prof
```

### Performance Monitoring

Track operation performance over time:

```python
from semantic_search.monitoring import get_performance_monitor

monitor = get_performance_monitor()

# Record operation duration
monitor.record("index_file", 234.5)

# Get statistics
stats = monitor.get_stats("index_file")
print(f"Mean: {stats['mean_ms']}ms")
print(f"P95: {stats['p95_ms']}ms")
```

## Alerting

### Recommended Alert Rules

#### High Error Rate

```yaml
# Prometheus alert
- alert: HighErrorRate
  expr: rate(errors_total[5m]) > 0.1
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "High error rate detected"
    description: "Error rate is {{ $value }} errors/sec"
```

#### High Latency

```yaml
- alert: HighLatency
  expr: histogram_quantile(0.95, rate(request_duration_seconds_bucket[5m])) > 2
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "High request latency"
    description: "P95 latency is {{ $value }} seconds"
```

#### Service Unhealthy

```yaml
- alert: ServiceUnhealthy
  expr: service_ready == 0
  for: 2m
  labels:
    severity: critical
  annotations:
    summary: "Service is not ready"
    description: "Service has been unhealthy for 2 minutes"
```

#### Memory Usage

```yaml
- alert: HighMemoryUsage
  expr: cache_size_mb{cache_type="embeddings"} > 1000
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "High memory usage"
    description: "Embedding cache is using {{ $value }} MB"
```

### Slow Query Alerts

```python
from semantic_search.monitoring.profiler import analyze_slow_queries

# Analyze slow queries
queries = [
    {"query": "semantic search", "duration_ms": 1500},
    {"query": "authentication flow", "duration_ms": 800},
]

slow_queries = analyze_slow_queries(queries, threshold_ms=1000)

# Log and alert
for query in slow_queries:
    logger.warning(
        "Slow query detected",
        query=query["query"],
        duration_ms=query["duration_ms"],
        excess_ms=query["excess_ms"]
    )
```

## Integration Examples

### FastAPI Integration

```python
from fastapi import FastAPI
from semantic_search.monitoring.endpoints import router

app = FastAPI()

# Add monitoring endpoints
app.include_router(router)

# Use middleware to track all requests
@app.middleware("http")
async def track_requests(request, call_next):
    metrics = get_metrics_collector()

    # Track request count
    metrics.counter("requests_total").inc(
        labels={"endpoint": request.url.path, "method": request.method}
    )

    # Track duration
    with metrics.histogram("request_duration_seconds").time(
        labels={"endpoint": request.url.path, "method": request.method}
    ):
        response = await call_next(request)

        # Track errors
        if response.status_code >= 400:
            metrics.counter("errors_total").inc(
                labels={
                    "component": "api",
                    "operation": request.url.path,
                    "error_type": str(response.status_code)
                }
            )

        return response
```

### Background Task Monitoring

```python
from semantic_search.monitoring import get_logger, LoggerContext

logger = get_logger("background_tasks")

async def index_files():
    with LoggerContext(
        logger,
        component="indexer",
        operation="batch_index",
        enable_profiling=True
    ):
        # Your indexing logic here
        pass

    # Update metrics
    metrics.gauge("files_indexed").set(
        total_files,
        labels={"language": "python"}
    )
```

### Database Health Check

```python
async def check_chromadb():
    try:
        client = get_chromadb_client()
        client.heartbeat()  # Test connection
        return True
    except Exception as e:
        logger.error(f"ChromaDB health check failed: {e}")
        return False

# Register health check
checker = get_health_checker()
checker.register(
    DatabaseHealthCheck("chromadb", check_chromadb)
)
```

### Logging Best Practices

1. **Use Structured Logging**
```python
# Good
logger.info("File indexed", operation="index", file_path="test.py", duration_ms=123)

# Bad
logger.info(f"File {file_path} indexed in {duration}ms")
```

2. **Add Context to Operations**
```python
with LoggerContext(logger, component="search", operation="semantic_search"):
    # All logs in this context will have component and operation
    pass
```

3. **Track Performance**
```python
# Automatic duration tracking
@log_duration()
def my_function():
    pass
```

4. **Monitor Errors**
```python
try:
    risky_operation()
except Exception as e:
    logger.exception("Operation failed", operation="risky_operation")
    # Automatically logs exception with traceback
```

## Configuration

### Environment Variables

```bash
# Logging
export LOG_LEVEL=INFO
export PATHS_LOGS_DIR=./logs

# Profiling
export PROFILING_ENABLED=false
export PROFILING_OUTPUT_DIR=./prof
export PROFILING_SLOW_THRESHOLD_MS=1000
```

### Python Configuration

```python
from semantic_search.config import Settings

settings = Settings(
    log_level="DEBUG",
    # ... other settings
)
```

## Troubleshooting

### Logs Not Appearing

1. Check log level: `export LOG_LEVEL=DEBUG`
2. Verify logs directory exists and is writable
3. Check file permissions

### Metrics Not Exporting

1. Verify metrics endpoint is accessible: `curl http://localhost:8000/__monitoring/metrics`
2. Check Prometheus configuration
3. Verify metrics are being created: check logs for "Created metric" messages

### Health Checks Failing

1. Check individual components: `curl http://localhost:8000/__monitoring/health/{component}`
2. Review logs for component-specific errors
3. Verify dependencies (database, filesystem) are accessible

### High Memory Usage

1. Enable memory profiling to identify sources
2. Check cache sizes: `curl http://localhost:8000/__monitoring/metrics | grep cache_size`
3. Consider reducing cache sizes in configuration

## Best Practices

1. **Always use structured logging** with context for better traceability
2. **Track metrics for all external operations** (API calls, database queries)
3. **Set up alerts for error rates and latency** before issues occur
4. **Regularly review slow query logs** to identify optimization opportunities
5. **Use profiling during development** to catch performance issues early
6. **Monitor resource usage** (memory, connections, queue sizes) to prevent exhaustion
7. **Test health checks** before deploying to production
8. **Keep metrics lightweight** - avoid high-cardinality labels

## Further Reading

- [Prometheus Best Practices](https://prometheus.io/docs/practices/naming/)
- [Kubernetes Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Python Logging Cookbook](https://docs.python.org/3/howto/logging-cookbook.html)
- [cProfile Documentation](https://docs.python.org/3/library/profile.html)
