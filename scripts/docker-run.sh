#!/bin/bash
set -e

# Script to run the Semantic Search MCP Server Docker container
# Usage: ./scripts/docker-run.sh [version] [command]

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
IMAGE_NAME="${IMAGE_NAME:-semantic-search}"
DEFAULT_VERSION="${VERSION:-v0.1.0}"
VERSION="${1:-$DEFAULT_VERSION}"
COMMAND="${2:-start}"

# Container settings
CONTAINER_NAME="${CONTAINER_NAME:-semantic-search-mcp}"
HOST="${MCP_HOST:-0.0.0.0}"
PORT="${MCP_PORT:-8000}"
LOG_LEVEL="${LOG_LEVEL:-INFO}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Functions
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    log_error "Docker is not installed. Please install Docker first."
    exit 1
fi

# Check if image exists
if ! docker image inspect "${IMAGE_NAME}:${VERSION}" &> /dev/null; then
    log_error "Image ${IMAGE_NAME}:${VERSION} not found."
    log_info "Please build the image first: ./scripts/docker-build.sh ${VERSION}"
    exit 1
fi

# Prepare data directories
log_info "Preparing data directories..."
mkdir -p "$PROJECT_ROOT/data/vectorstore"
mkdir -p "$PROJECT_ROOT/logs"
mkdir -p "$PROJECT_ROOT/temp"

# Stop and remove existing container if it exists
if docker ps -a --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
    log_warn "Container ${CONTAINER_NAME} already exists. Stopping and removing..."
    docker stop "${CONTAINER_NAME}" &> /dev/null || true
    docker rm "${CONTAINER_NAME}" &> /dev/null || true
fi

# Run container
log_info "Starting container: ${CONTAINER_NAME}"
log_info "Image: ${IMAGE_NAME}:${VERSION}"
log_info "Command: ${COMMAND}"
log_info "Port: ${HOST}:${PORT}"

docker run -d \
    --name "${CONTAINER_NAME}" \
    -p "${PORT}:8000" \
    -e MCP_HOST="${HOST}" \
    -e MCP_PORT="8000" \
    -e LOG_LEVEL="${LOG_LEVEL}" \
    -e VECTORSTORE_PATH=/app/data/vectorstore \
    -v "${PROJECT_ROOT}/data/vectorstore:/app/data/vectorstore" \
    -v "${PROJECT_ROOT}/logs:/app/logs" \
    -v "${PROJECT_ROOT}/temp:/app/temp" \
    --restart unless-stopped \
    "${IMAGE_NAME}:${VERSION}" \
    ${COMMAND}

# Wait for container to start
sleep 2

# Check if container is running
if docker ps --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
    log_info "Container started successfully!"
    log_info "Container name: ${CONTAINER_NAME}"
    log_info "Access logs: docker logs -f ${CONTAINER_NAME}"
    log_info "Stop container: docker stop ${CONTAINER_NAME}"
    log_info "Remove container: docker rm ${CONTAINER_NAME}"

    # Show container status
    echo ""
    log_info "Container status:"
    docker ps --filter "name=${CONTAINER_NAME}" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
else
    log_error "Container failed to start!"
    log_info "Check logs: docker logs ${CONTAINER_NAME}"
    exit 1
fi
