#!/bin/bash
set -e

# Script to build the Docker image for Semantic Search MCP Server
# Usage: ./scripts/docker-build.sh [version] [tag]

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
IMAGE_NAME="${IMAGE_NAME:-semantic-search}"
DEFAULT_VERSION="${VERSION:-v0.1.0}"
VERSION="${1:-$DEFAULT_VERSION}"
TAG="${2:-latest}"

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

# Check if Docker daemon is running
if ! docker info &> /dev/null; then
    log_error "Docker daemon is not running. Please start Docker."
    exit 1
fi

# Change to project root
cd "$PROJECT_ROOT"

# Prepare build context
log_info "Preparing build context..."
if [ ! -f "pyproject.toml" ]; then
    log_error "pyproject.toml not found. Are you in the project root?"
    exit 1
fi

# Create necessary directories
mkdir -p data/vectorstore logs temp

# Build arguments
BUILD_ARGS="--build-arg VERSION=${VERSION} --build-arg PACKAGE_NAME=semantic-code-search"

# Build image
log_info "Building Docker image: ${IMAGE_NAME}:${VERSION}"
log_info "Build args: ${BUILD_ARGS}"

if docker build ${BUILD_ARGS} -t "${IMAGE_NAME}:${VERSION}" -t "${IMAGE_NAME}:${TAG}" .; then
    log_info "Build successful!"
    log_info "Image tags:"
    log_info "  - ${IMAGE_NAME}:${VERSION}"
    log_info "  - ${IMAGE_NAME}:${TAG}"

    # Show image size
    IMAGE_SIZE=$(docker images "${IMAGE_NAME}:${VERSION}" --format "{{.Size}}")
    log_info "Image size: ${IMAGE_SIZE}"

    # Verify image
    log_info "Verifying image..."
    if docker image inspect "${IMAGE_NAME}:${VERSION}" &> /dev/null; then
        log_info "Image verification passed!"
    else
        log_error "Image verification failed!"
        exit 1
    fi
else
    log_error "Build failed!"
    exit 1
fi

# Optional: Tag as latest if VERSION is not latest
if [ "$VERSION" != "latest" ]; then
    log_info "Tagging ${IMAGE_NAME}:${VERSION} as ${IMAGE_NAME}:latest..."
    docker tag "${IMAGE_NAME}:${VERSION}" "${IMAGE_NAME}:latest"
fi

log_info "Build complete! Use 'docker run ${IMAGE_NAME}:${VERSION} --help' to test."
