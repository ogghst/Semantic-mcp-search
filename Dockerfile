# Multi-stage Dockerfile for Semantic Search MCP Server
# Stage 1: Builder - Dependencies and wheel build
FROM python:3.11-slim AS builder

# Set build arguments
ARG VERSION=0.1.0
ARG PACKAGE_NAME=semantic-code-search

# Set environment variables for build
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    g++ \
    git \
    && rm -rf /var/lib/apt/lists/*

# Create virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy project files
WORKDIR /build
COPY . .

# Upgrade pip and install build tools
RUN pip install --upgrade pip setuptools wheel

# Build wheel from source
RUN pip install .
RUN pip find-links /build/semantic-code-search --no-index \
    && find /build -name "*.whl" -exec cp {} /tmp/ \;


# Stage 2: Runtime - Minimal production image
FROM python:3.11-slim AS runtime

# Set metadata
LABEL maintainer="your.email@example.com" \
      version="0.1.0" \
      description="Semantic Search MCP Server with vector embeddings"

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH="/app/src:$PYTHONPATH" \
    MCP_HOST=0.0.0.0 \
    MCP_PORT=8000 \
    LOG_LEVEL=INFO

# Install runtime dependencies only
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -r mcpuser && useradd -r -g mcpuser mcpuser

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv

# Create application directories
WORKDIR /app
RUN mkdir -p /app/data/vectorstore /app/logs /app/temp \
    && chown -R mcpuser:mcpuser /app

# Copy only necessary files
COPY --chown=mcpuser:mcpuser pyproject.toml README.md ./
COPY --chown=mcpuser:mcpuser src/ ./src/
COPY --chown=mcpuser:mcpuser config/ ./config/

# Switch to non-root user
USER mcpuser

# Create data directories for volumes
RUN mkdir -p /app/data/vectorstore /app/logs /app/temp

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get(f'http://{os.environ.get(\"MCP_HOST\", \"0.0.0.0\")}:{os.environ.get(\"MCP_PORT\", \"8000\")}/health', timeout=5)" || exit 1

# Expose port
EXPOSE 8000

# Set entrypoint and default command
ENTRYPOINT ["semantic-search"]
CMD ["start", "--host", "0.0.0.0", "--port", "8000"]
