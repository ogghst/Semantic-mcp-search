# Monitoring System Quick Start

This guide will help you quickly set up monitoring for the Semantic Search MCP Server.

## Installation

### 1. Install Dependencies

```bash
# Core monitoring dependencies (already included)
pip install psutil memory-profiler

# Optional: Prometheus integration
pip install prometheus-client

# Optional: OpenTelemetry integration
pip install opentelemetry-api opentelemetry-sdk
```

### 2. Update Configuration

Add monitoring settings to your `.env` file:

```bash
# Logging
LOG_LEVEL=INFO
PATHS_LOGS_DIR=./logs

# Performance
PERFORMANCE_ENABLE_PROFILING=false
PERFORMANCE_PROFILING_OUTPUT_DIR=./prof
PERFORMANCE_PROFILING_SLOW_THRESHOLD_MS=1000
```

## Basic Usage

### 1. Import and Initialize

```python
from semantic_search.monitoring import (
    get_logger,
    LoggerContext,
    get_metrics_collector,
    get_health_checker,
)

# Get components
logger = get_logger("my_app", component="service")
metrics = get_metrics_collector()
health = get_health_checker()
```

### 2. Add Logging

```python
# Simple logging
logger.info("Processing file", file_path="test.py", size=1024)

# With context
with LoggerContext(logger, component="indexer", operation="process_file"):
    # Your code here
    # Automatically logs duration and memory
    pass
```

### 3. Track Metrics

```python
# Counter
metrics.counter("files_processed").inc(
    labels={"language": "python"}
)

# Gauge
metrics.gauge("queue_size").set(42)

# Histogram
with metrics.histogram("processing_duration_seconds").time():
    # Your code here
    pass
```

### 4. Health Checks

```python
# Register health check
async def check_database():
    # Your check logic
    return True

health.register(DatabaseHealthCheck("database", check_database))

# Check health
status = await health.check_readiness()
print(status)
```

## FastAPI Integration

```python
from fastapi import FastAPI
from semantic_search.monitoring.endpoints import router

app = FastAPI()

# Add monitoring endpoints
app.include_router(router)

# Now available:
# http://localhost:8000/__monitoring/health
# http://localhost:8000/__monitoring/ready
# http://localhost:8000/__monitoring/metrics
```

## Prometheus Setup

### 1. Configure Prometheus

Create `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'semantic-search'
    static_configs:
      - targets: ['localhost:8000']
    metrics_path: '/__monitoring/metrics'
```

### 2. Start Prometheus

```bash
docker run -p 9090:9090 \
  -v ./prometheus.yml:/etc/prometheus/prometheus.yml \
  -v ./config/prometheus-alerts.yaml:/etc/prometheus/alerts.yaml \
  prom/prometheus \
  --config.file=/etc/prometheus/prometheus.yml
```

### 3. Add Alert Rules

Include the provided alert rules:

```yaml
rule_files:
  - 'config/prometheus-alerts.yaml'
```

### 4. View Metrics

- Prometheus UI: http://localhost:9090
- Targets: http://localhost:9090/targets
- Alerts: http://localhost:9090/alerts

## Grafana Dashboard

### 1. Start Grafana

```bash
docker run -p 3000:3000 grafana/grafana
```

### 2. Add Prometheus Data Source

1. Login to Grafana (http://localhost:3000, admin/admin)
2. Configuration → Data Sources → Add data source
3. Select Prometheus
4. URL: http://localhost:9090
5. Save & Test

### 3. Import Dashboard

1. Dashboards → Import
2. Upload `config/grafana-dashboard.json`
3. Select Prometheus data source
4. Import

## Health Check Endpoints

### Liveness Probe

```bash
curl http://localhost:8000/__monitoring/health
```

Returns:
```json
{
  "status": "alive",
  "timestamp": "2025-01-31T12:34:56.789Z"
}
```

### Readiness Probe

```bash
curl http://localhost:8000/__monitoring/ready
```

Returns detailed health status for all components.

### Component Check

```bash
curl http://localhost:8000/__monitoring/health/memory
```

Returns health status for a specific component.

## Kubernetes Deployment

### 1. Add Probes to Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: semantic-search
spec:
  template:
    spec:
      containers:
      - name: semantic-search
        image: your-image:latest
        ports:
        - containerPort: 8000
        livenessProbe:
          httpGet:
            path: /__monitoring/health
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /__monitoring/ready
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
```

### 2. Create ServiceMonitor (for Prometheus Operator)

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: semantic-search
spec:
  selector:
    matchLabels:
      app: semantic-search
  endpoints:
  - port: http
    path: /__monitoring/metrics
    interval: 15s
```

## Common Monitoring Patterns

### 1. Track Request Duration

```python
from semantic_search.monitoring import track_request_duration

@track_request_duration("semantic_search", "POST")
async def search_handler(query: str):
    # Automatically tracks request count and duration
    return results
```

### 2. Monitor Background Jobs

```python
async def background_indexing():
    with LoggerContext(logger, component="indexer", operation="batch_index"):
        metrics.gauge("queue_size").set(queue.length())

        for item in queue:
            with metrics.histogram("indexing_duration_seconds").time():
                await process_item(item)

            metrics.counter("files_indexed").inc()
```

### 3. Track External API Calls

```python
async def call_external_api():
    with metrics.histogram("external_api_duration_seconds").time(
        labels={"api": "openai"}
    ):
        try:
            response = await httpx.get("https://api.example.com")
            return response
        except Exception as e:
            metrics.counter("external_api_errors").inc(
                labels={"api": "openai", "error_type": type(e).__name__}
            )
            raise
```

## Log Analysis

### View Logs

```bash
# View all logs
tail -f logs/semantic_search.jsonl

# Filter by component
grep '"component": "indexer"' logs/semantic_search.jsonl

# Filter errors
grep '"level": "ERROR"' logs/semantic_search.jsonl

# Filter slow operations
jq 'select(.duration_ms > 1000)' logs/semantic_search.jsonl
```

### Parse with jq

```bash
# Get all slow operations
jq 'select(.duration_ms > 1000) | {operation, duration_ms, file}' logs/*.jsonl

# Error rate per component
jq -r 'select(.level == "ERROR") | .component' logs/*.jsonl | sort | uniq -c

# Average duration by operation
jq -s 'group_by(.operation) | map({operation: .[0].operation, avg_duration: (map(.duration_ms) | add / length)})' logs/*.jsonl
```

## Performance Profiling

### Enable Profiling

```python
from semantic_search.monitoring.profiler import get_profiler

profiler = get_profiler()
profiler.enable_profiling = True
profiler.slow_threshold_ms = 1000  # Log operations > 1s
```

### Profile a Function

```python
from semantic_search.monitoring import profile_function

@profile_function()
def slow_function():
    # Results saved to .prof directory
    pass
```

### Analyze Results

```bash
# View profiling stats
python -m pstats .prof/indexing_*.prof

# Generate visualization
pip install snakeviz
snakeviz .prof/indexing_*.prof
```

## Troubleshooting

### Issue: Metrics Not Showing

1. Check endpoint is accessible:
   ```bash
   curl http://localhost:8000/__monitoring/metrics
   ```

2. Verify Prometheus configuration:
   ```bash
   promtool check config prometheus.yml
   ```

3. Check Prometheus targets:
   Visit http://localhost:9090/targets

### Issue: Health Checks Failing

1. Check individual components:
   ```bash
   curl http://localhost:8000/__monitoring/health/{component}
   ```

2. View logs for errors:
   ```bash
   grep '"level": "ERROR"' logs/*.jsonl
   ```

3. Verify dependencies are accessible:
   ```bash
   ls -la ./data/vectorstore
   ```

### Issue: High Memory Usage

1. Check current cache sizes:
   ```bash
   curl http://localhost:8000/__monitoring/metrics | grep cache_size
   ```

2. Enable memory profiling:
   ```python
   from semantic_search.monitoring import profile_memory

   @profile_memory()
   def memory_intensive_function():
       pass
   ```

3. Reduce cache sizes in configuration:
   ```bash
   export PERFORMANCE_CACHE_SIZE=500
   ```

## Next Steps

1. Read the full monitoring guide: `docs/monitoring.md`
2. Set up Prometheus and Grafana for production
3. Configure alerting for your needs
4. Review and customize the provided Grafana dashboard
5. Set up log aggregation (ELK, Loki, etc.) for centralized logging

## Resources

- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Documentation](https://grafana.com/docs/)
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/)
- [Python Logging Guide](https://docs.python.org/3/howto/logging.html)
