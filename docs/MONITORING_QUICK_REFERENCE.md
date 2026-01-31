# Monitoring Quick Reference

## Import Components

```python
from semantic_search.monitoring import (
    get_logger,
    LoggerContext,
    get_metrics_collector,
    get_health_checker,
    profile_function,
    log_duration,
)
```

## Logging

### Get Logger
```python
logger = get_logger("component_name", component="service")
```

### Log Messages
```python
logger.debug("Debug info", key=value)
logger.info("Info message", key=value)
logger.warning("Warning message", key=value)
logger.error("Error message", key=value)
logger.critical("Critical message", key=value)
```

### Context Manager
```python
with LoggerContext(logger, component="indexer", operation="index_file"):
    # Your code
    pass
```

### Decorator
```python
@log_duration()
def my_function():
    pass
```

## Metrics

### Get Collector
```python
metrics = get_metrics_collector()
```

### Counter (monotonically increasing)
```python
counter = metrics.counter("name", "Description", labels=["label1"])
counter.inc(value=1.0, labels={"label1": "value"})
value = counter.get(labels={"label1": "value"})
```

### Gauge (can go up or down)
```python
gauge = metrics.gauge("name", "Description", labels=["label1"])
gauge.set(10.0, labels={"label1": "value"})
gauge.inc(5.0, labels={"label1": "value"})
gauge.dec(2.0, labels={"label1": "value"})
value = gauge.get(labels={"label1": "value"})
```

### Histogram (distributions)
```python
histogram = metrics.histogram("name", "Description", labels=["label1"])
histogram.observe(0.123, labels={"label1": "value"})

# Context manager
with histogram.time(labels={"label1": "value"}):
    # Your code
    pass
```

### Built-in Metrics
```python
# Counters
metrics.counter("requests_total").inc(labels={"endpoint": "search", "method": "POST"})
metrics.counter("errors_total").inc(labels={"component": "indexer", "operation": "index", "error_type": "timeout"})

# Histograms
metrics.histogram("request_duration_seconds").observe(0.123)
metrics.histogram("indexing_duration_seconds").observe(0.456)
metrics.histogram("embedding_duration_seconds").observe(0.789)
metrics.histogram("search_duration_seconds").observe(0.234)

# Gauges
metrics.gauge("files_indexed").set(1234, labels={"language": "python"})
metrics.gauge("vectors_stored").set(50000)
metrics.gauge("cache_size_mb").set(256.5, labels={"cache_type": "embeddings"})
metrics.gauge("active_connections").set(10)
metrics.gauge("queue_size").set(100, labels={"queue_name": "indexing"})
```

## Health Checks

### Get Checker
```python
health = get_health_checker()
```

### Built-in Checks
```python
# Liveness (fast)
status = await health.check_liveness()

# Readiness (full check)
status = await health.check_readiness()

# Component-specific
status = await health.check_component("memory")
```

### Custom Check
```python
from semantic_search.monitoring.health import ComponentHealthCheck

async def my_check():
    # Return True if healthy
    return True

health.register(
    ComponentHealthCheck("my_component", my_check, "Description")
)
```

## Profiling

### Decorator
```python
@profile_function()
def my_function():
    pass
```

### Context Manager
```python
from semantic_search.monitoring import profile_context

with profile_context("operation_name", labels={"key": "value"}):
    # Your code
    pass
```

### Enable Profiling
```python
from semantic_search.monitoring.profiler import get_profiler

profiler = get_profiler()
profiler.enable_profiling = True
profiler.slow_threshold_ms = 1000  # Log operations > 1s
```

## FastAPI Integration

### Add Monitoring Routes
```python
from semantic_search.monitoring.endpoints import router

app = FastAPI()
app.include_router(router)
```

### Endpoints Available
```
GET /__monitoring/health        - Liveness probe
GET /__monitoring/ready         - Readiness probe
GET /__monitoring/health/{name} - Component check
GET /__monitoring/metrics       - Prometheus metrics
GET /__monitoring/status        - Extended status
```

### Middleware Example
```python
@app.middleware("http")
async def monitor_requests(request, call_next):
    metrics = get_metrics_collector()

    metrics.counter("requests_total").inc(
        labels={"endpoint": request.url.path, "method": request.method}
    )

    with metrics.histogram("request_duration_seconds").time(
        labels={"endpoint": request.url.path, "method": request.method}
    ):
        response = await call_next(request)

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

## Prometheus Queries

### Request Rate
```promql
rate(requests_total[5m])
```

### Error Rate
```promql
rate(errors_total[5m])
```

### P95 Latency
```promql
histogram_quantile(0.95, rate(request_duration_seconds_bucket[5m]))
```

### Files Indexed
```promql
files_indexed
```

### Cache Size
```promql
cache_size_mb
```

## Common Patterns

### Track Database Query
```python
async def query_database():
    with metrics.histogram("db_query_duration_seconds").time(
        labels={"query": "select_users"}
    ):
        result = await db.execute("SELECT * FROM users")
        return result
```

### Track Background Job
```python
async def process_batch():
    with LoggerContext(logger, component="worker", operation="batch_process"):
        for item in batch:
            with metrics.histogram("item_processing_duration_seconds").time():
                await process_item(item)

            metrics.counter("items_processed").inc()
```

### Track External API Call
```python
async def call_external_api():
    with metrics.histogram("external_api_duration_seconds").time(
        labels={"api": "openai", "endpoint": "/embeddings"}
    ):
        try:
            response = await httpx.get("https://api.openai.com/embeddings")
            return response
        except Exception as e:
            metrics.counter("external_api_errors").inc(
                labels={"api": "openai", "error_type": type(e).__name__}
            )
            raise
```

### Track Cache Hit/Miss
```python
def get_from_cache(key):
    value = cache.get(key)
    if value:
        metrics.counter("cache_hits").inc(labels={"cache": "embeddings"})
        return value
    else:
        metrics.counter("cache_misses").inc(labels={"cache": "embeddings"})
        return None
```

## Environment Variables

```bash
# Logging
LOG_LEVEL=INFO                    # DEBUG, INFO, WARNING, ERROR, CRITICAL
PATHS_LOGS_DIR=./logs             # Log directory

# Profiling
PERFORMANCE_ENABLE_PROFILING=false
PERFORMANCE_PROFILING_OUTPUT_DIR=./prof
PERFORMANCE_PROFILING_SLOW_THRESHOLD_MS=1000
```

## Health Check Status Values

- `healthy` - Component is functioning normally
- `degraded` - Component is working but performance is degraded
- `unhealthy` - Component is not functioning
- `unknown` - Component status cannot be determined

## Log Levels

- `DEBUG` - Detailed information for debugging
- `INFO` - General informational messages
- `WARNING` - Warning messages for potential issues
- `ERROR` - Error messages for failures
- `CRITICAL` - Critical errors requiring immediate attention

## Prometheus Alert Examples

### High Error Rate
```yaml
alert: HighErrorRate
expr: rate(errors_total[5m]) > 0.1
for: 5m
```

### High Latency
```yaml
alert: HighLatency
expr: histogram_quantile(0.95, rate(request_duration_seconds_bucket[5m])) > 2
for: 5m
```

### Service Down
```yaml
alert: ServiceDown
expr: service_ready == 0
for: 2m
```

## Kubernetes Probes

### Liveness
```yaml
livenessProbe:
  httpGet:
    path: /__monitoring/health
    port: 8000
  initialDelaySeconds: 10
  periodSeconds: 10
```

### Readiness
```yaml
readinessProbe:
  httpGet:
    path: /__monitoring/ready
    port: 8000
  initialDelaySeconds: 5
  periodSeconds: 5
```

## Testing Commands

### Check Endpoints
```bash
# Health
curl http://localhost:8000/__monitoring/health

# Readiness
curl http://localhost:8000/__monitoring/ready

# Metrics
curl http://localhost:8000/__monitoring/metrics

# Status
curl http://localhost:8000/__monitoring/status
```

### View Logs
```bash
# All logs
tail -f logs/*.jsonl

# Errors only
grep '"level": "ERROR"' logs/*.jsonl

# Slow operations
jq 'select(.duration_ms > 1000)' logs/*.jsonl
```

## Troubleshooting

### Metrics Not Showing
1. Check endpoint: `curl http://localhost:8000/__monitoring/metrics`
2. Verify Prometheus configuration
3. Check Prometheus targets page

### Health Checks Failing
1. Check individual components: `curl http://localhost:8000/__monitoring/health/{component}`
2. Review logs for errors
3. Verify dependencies are accessible

### High Memory Usage
1. Check cache sizes: `curl http://localhost:8000/__monitoring/metrics | grep cache_size`
2. Reduce cache in configuration
3. Enable memory profiling to identify sources

## Resources

- Full Guide: `docs/monitoring.md`
- Quick Start: `docs/monitoring-setup.md`
- Examples: `examples/monitoring_integration.py`
- Tests: `src/semantic_search/tests/test_monitoring.py`
