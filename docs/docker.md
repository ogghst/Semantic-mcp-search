# Docker Deployment Guide

This guide covers deploying the Semantic Search MCP Server using Docker containers.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Building the Image](#building-the-image)
- [Running the Container](#running-the-container)
- [Docker Compose](#docker-compose)
- [Volume Management](#volume-management)
- [Networking](#networking)
- [Resource Management](#resource-management)
- [Monitoring and Logging](#monitoring-and-logging)
- [Troubleshooting](#troubleshooting)

## Prerequisites

- Docker Engine 20.10 or later
- Docker Compose 2.0 or later (for compose deployments)
- Minimum 2GB RAM available for Docker
- At least 1GB free disk space

## Quick Start

### 1. Build the Docker Image

```bash
# Build with default version (v0.1.0)
./scripts/docker-build.sh

# Build with specific version
./scripts/docker-build.sh v0.1.0

# Build with custom tag
./scripts/docker-build.sh v0.1.0 latest
```

### 2. Run the Container

```bash
# Run with default settings
./scripts/docker-run.sh

# Run with specific version
./scripts/docker-run.sh v0.1.0

# Run with custom command
./scripts/docker-run.sh v0.1.0 index
```

### 3. Test the Container

```bash
# Run comprehensive tests
./scripts/docker-test.sh
```

## Configuration

### Environment Variables

Configure the container using environment variables. Create a `.env` file in the project root:

```bash
# Application Settings
LOG_LEVEL=INFO
DEBUG=false

# MCP Server Settings
MCP_HOST=0.0.0.0
MCP_PORT=8000
MCP_TRANSPORT=stdio
MCP_TIMEOUT=30
MCP_MAX_CONNECTIONS=100

# Vector Store Settings
VECTORSTORE_TYPE=chroma
VECTORSTORE_PATH=/app/data/vectorstore
VECTORSTORE_COLLECTION_NAME=semantic_search
VECTORSTORE_DISTANCE_METRIC=cosine

# Embeddings Settings
EMBEDDINGS_PROVIDER=openai
EMBEDDINGS_MODEL=text-embedding-3-small
EMBEDDINGS_BATCH_SIZE=100
EMBEDDINGS_DIMENSION=1536
EMBEDDINGS_API_KEY=your_openai_api_key_here

# Indexing Settings
INDEXING_CHUNK_SIZE=1000
INDEXING_CHUNK_OVERLAP=200
INDEXING_MAX_FILE_SIZE=10485760
INDEXING_SUPPORTED_EXTENSIONS=.py,.js,.ts,.md,.txt,.json,.yaml,.yml
INDEXING_RECURSIVE=true

# Performance Settings
PERFORMANCE_WORKER_COUNT=4
PERFORMANCE_BATCH_SIZE=50
PERFORMANCE_CACHE_SIZE=1000
PERFORMANCE_MAX_CONCURRENT_REQUESTS=10
PERFORMANCE_REQUEST_TIMEOUT=60
PERFORMANCE_ENABLE_CACHING=true
```

### Using with docker-compose

The `docker-compose.yml` file automatically loads environment variables from `.env`:

```bash
# Start with docker-compose
docker-compose up -d

# Stop with docker-compose
docker-compose down

# View logs
docker-compose logs -f

# Restart service
docker-compose restart
```

## Building the Image

### Multi-Stage Build

The Dockerfile uses a multi-stage build for optimization:

**Stage 1: Builder**
- Installs build dependencies
- Builds the Python wheel package
- Size: ~600MB

**Stage 2: Runtime**
- Minimal Python 3.11-slim base
- Copies only necessary artifacts
- Installs runtime dependencies only
- Final size: ~200MB

### Build Options

```bash
# Build with build arguments
docker build \
  --build-arg VERSION=v0.1.0 \
  --build-arg PACKAGE_NAME=semantic-code-search \
  -t semantic-search:v0.1.0 \
  -f Dockerfile .

# Build without cache
docker build --no-cache -t semantic-search:v0.1.0 .

# Build with BuildKit (faster, better caching)
DOCKER_BUILDKIT=1 docker build -t semantic-search:v0.1.0 .
```

### Layer Caching

The Dockerfile is optimized for layer caching:

1. Base image layers are cached
2. Dependencies are installed separately from code
3. Only changed layers are rebuilt

**Best practices:**
- Don't modify `pyproject.toml` frequently
- Use `.dockerignore` to exclude unnecessary files
- Build frequently during development to warm the cache

## Running the Container

### Basic Usage

```bash
# Run with default settings
docker run -d \
  --name semantic-search \
  -p 8000:8000 \
  -e LOG_LEVEL=INFO \
  semantic-search:v0.1.0

# Run with custom environment
docker run -d \
  --name semantic-search \
  -p 8000:8000 \
  --env-file .env \
  -v $(pwd)/data/vectorstore:/app/data/vectorstore \
  semantic-search:v0.1.0

# Run with custom command
docker run -d \
  --name semantic-search \
  -p 8000:8000 \
  semantic-search:v0.1.0 \
  index --repo /app/codebase
```

### Container Commands

```bash
# Start the MCP server (default)
semantic-search start --host 0.0.0.0 --port 8000

# Index a repository
semantic-search index --repo /app/codebase

# Search code
semantic-search search --query "authentication function"

# Show help
semantic-search --help
```

### Container Options

| Option | Default | Description |
|--------|---------|-------------|
| `-d` | - | Run in detached mode (background) |
| `--name` | auto | Container name |
| `-p` | 8000:8000 | Port mapping |
| `-v` | - | Volume mounts |
| `--env-file` | - | Load environment from file |
| `-e` | - | Set environment variable |
| `--restart` | no | Restart policy |
| `--memory` | 2G | Memory limit |
| `--cpus` | 2.0 | CPU limit |

## Docker Compose

### Starting Services

```bash
# Start all services
docker-compose up -d

# Start specific service
docker-compose up -d semantic-search

# Start with build
docker-compose up -d --build

# Start with force rebuild
docker-compose up -d --build --force-recreate
```

### Service Management

```bash
# View running containers
docker-compose ps

# View logs
docker-compose logs -f semantic-search

# View logs with tail
docker-compose logs -f --tail=100 semantic-search

# Restart service
docker-compose restart semantic-search

# Stop services
docker-compose stop

# Stop and remove
docker-compose down

# Stop and remove with volumes
docker-compose down -v
```

### Scaling Services

```bash
# Scale service (if configured)
docker-compose up -d --scale semantic-search=3
```

## Volume Management

### Named Volumes

```bash
# Create named volume
docker volume create semantic-search-data

# Use named volume
docker run -d \
  --name semantic-search \
  -v semantic-search-data:/app/data/vectorstore \
  semantic-search:v0.1.0

# Inspect volume
docker volume inspect semantic-search-data

# Remove volume
docker volume rm semantic-search-data
```

### Bind Mounts

```bash
# Mount local directory
docker run -d \
  --name semantic-search \
  -v $(pwd)/data/vectorstore:/app/data/vectorstore \
  -v $(pwd)/logs:/app/logs \
  semantic-search:v0.1.0

# Mount codebase for indexing
docker run -d \
  --name semantic-search \
  -v $(pwd)/codebase:/app/codebase:ro \
  semantic-search:v0.1.0
```

### Volume Permissions

The container runs as non-root user `mcpuser`. Ensure proper permissions:

```bash
# Create directories with correct permissions
mkdir -p data/vectorstore logs temp
chown -R 1000:1000 data/vectorstore logs temp

# Or fix permissions after creation
sudo chown -R 1000:1000 data/vectorstore logs temp
```

## Networking

### Default Network

The container uses Docker's default bridge network:

```bash
# View container IP
docker inspect semantic-search | grep IPAddress

# Connect to container network
docker network connect bridge semantic-search
```

### Custom Network

```bash
# Create custom network
docker network create semantic-network

# Run container on custom network
docker run -d \
  --name semantic-search \
  --network semantic-network \
  -p 8000:8000 \
  semantic-search:v0.1.0

# Inspect network
docker network inspect semantic-network
```

### Docker Compose Networks

The `docker-compose.yml` creates a custom bridge network:

```yaml
networks:
  semantic-network:
    driver: bridge
    ipam:
      config:
        - subnet: 172.28.0.0/16
```

## Resource Management

### CPU and Memory Limits

```bash
# Set resource limits
docker run -d \
  --name semantic-search \
  --memory="2g" \
  --memory-reservation="512m" \
  --cpus="2.0" \
  --cpuset-cpus="0,1" \
  semantic-search:v0.1.0

# Set resource limits in docker-compose
deploy:
  resources:
    limits:
      cpus: '2.0'
      memory: 2G
    reservations:
      cpus: '0.5'
      memory: 512M
```

### Monitoring Resource Usage

```bash
# View container stats
docker stats semantic-search

# View stats with specific format
docker stats semantic-search --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}"

# View all container stats
docker stats
```

## Monitoring and Logging

### Viewing Logs

```bash
# View container logs
docker logs semantic-search

# Follow logs
docker logs -f semantic-search

# View last 100 lines
docker logs --tail=100 semantic-search

# View logs with timestamps
docker logs -t semantic-search

# View logs since specific time
docker logs --since=2024-01-01T00:00:00 semantic-search
```

### Log Aggregation

Configure log rotation in `docker-compose.yml`:

```yaml
logging:
  driver: "json-file"
  options:
    max-size: "10m"
    max-file: "3"
```

### Health Checks

The container includes a built-in health check:

```bash
# View health status
docker inspect --format='{{.State.Health.Status}}' semantic-search

# View health check log
docker inspect --format='{{json .State.Health}}' semantic-search | jq
```

Custom health check in `docker-compose.yml`:

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "import requests; requests.get('http://localhost:8000/health')"]
  interval: 30s
  timeout: 10s
  retries: 3
  start_period: 10s
```

### Metrics and Monitoring

```bash
# Export container metrics
docker stats semantic-search --no-stream

# View container process
docker top semantic-search

# Execute command in container
docker exec semantic-search ps aux
```

## Troubleshooting

### Container Won't Start

**Problem:** Container exits immediately

```bash
# Check logs
docker logs semantic-search

# Run in foreground to see output
docker run --rm -it semantic-search:v0.1.0

# Check entrypoint
docker inspect semantic-search | grep -A 10 Entrypoint
```

### Permission Issues

**Problem:** Cannot write to mounted volumes

```bash
# Fix volume permissions
sudo chown -R 1000:1000 data/vectorstore logs temp

# Or run as root (not recommended)
docker run --user root semantic-search:v0.1.0
```

### Port Already in Use

**Problem:** Port 8000 already bound

```bash
# Check what's using the port
lsof -i :8000
netstat -tulpn | grep 8000

# Use different port
docker run -d -p 8001:8000 semantic-search:v0.1.0
```

### Out of Memory

**Problem:** Container killed due to OOM

```bash
# Increase memory limit
docker run -d --memory="4g" semantic-search:v0.1.0

# Check memory usage
docker stats semantic-search
```

### Network Issues

**Problem:** Cannot connect to container

```bash
# Check if container is running
docker ps | grep semantic-search

# Check port mapping
docker port semantic-search

# Test connectivity
curl http://localhost:8000/health

# Check firewall
sudo ufw status
sudo iptables -L -n
```

### Debugging

```bash
# Run shell in container
docker exec -it semantic-search /bin/bash

# Run with verbose logging
docker run -d -e LOG_LEVEL=DEBUG semantic-search:v0.1.0

# Inspect container
docker inspect semantic-search

# View container events
docker events --filter container=semantic-search
```

### Common Solutions

| Issue | Solution |
|-------|----------|
| Container exits immediately | Check logs: `docker logs <container>` |
| Permission denied on volumes | `chown -R 1000:1000 data/` |
| Port already in use | Use different port: `-p 8001:8000` |
| Out of memory | Increase memory: `--memory="4g"` |
| Image not found | Build image: `./scripts/docker-build.sh` |
| Health check failing | Check container is accessible: `curl http://localhost:8000/health` |

## Security Best Practices

1. **Run as non-root**: The container runs as user `mcpuser` (UID 1000)
2. **Read-only filesystem**: Add `--read-only` flag for extra security
3. **Drop capabilities**: Use `--cap-drop=ALL` and `--cap-add=NET_BIND_SERVICE`
4. **Resource limits**: Always set CPU and memory limits
5. **Secrets management**: Use Docker secrets or environment files (`.env`)
6. **Network isolation**: Use custom networks instead of default bridge
7. **Image scanning**: Scan images for vulnerabilities: `docker scan semantic-search:v0.1.0`

## Production Deployment

### Example Production Run Command

```bash
docker run -d \
  --name semantic-search \
  --restart unless-stopped \
  --memory="2g" \
  --cpus="2.0" \
  -p 8000:8000 \
  --network semantic-network \
  --env-file /etc/semantic-search/.env \
  -v semantic-data:/app/data/vectorstore \
  -v /var/log/semantic-search:/app/logs \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  --read-only \
  --tmpfs /tmp \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  semantic-search:v0.1.0
```

### Using docker-compose in Production

1. Copy `.env.example` to `.env.production`
2. Update production values
3. Start with production config:

```bash
docker-compose --env-file .env.production up -d
```

## Additional Resources

- [Docker Documentation](https://docs.docker.com/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [Python Docker Best Practices](https://docs.docker.com/develop/develop-images/dockerfile_best-practices/)
- [Docker Security](https://docs.docker.com/engine/security/)
