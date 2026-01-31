#!/bin/bash
set -e

# Script to test the Semantic Search MCP Server Docker container
# Usage: ./scripts/docker-test.sh [version]

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
IMAGE_NAME="${IMAGE_NAME:-semantic-search}"
DEFAULT_VERSION="${VERSION:-v0.1.0}"
VERSION="${1:-$DEFAULT_VERSION}"
CONTAINER_NAME="${CONTAINER_NAME:-semantic-search-test}"
PORT="${TEST_PORT:-8001}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Test counters
TESTS_PASSED=0
TESTS_FAILED=0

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

log_test() {
    echo -e "${BLUE}[TEST]${NC} $1"
}

test_pass() {
    echo -e "${GREEN}[PASS]${NC} $1"
    ((TESTS_PASSED++))
}

test_fail() {
    echo -e "${RED}[FAIL]${NC} $1"
    ((TESTS_FAILED++))
}

# Cleanup function
cleanup() {
    log_info "Cleaning up..."
    docker stop "${CONTAINER_NAME}" &> /dev/null || true
    docker rm "${CONTAINER_NAME}" &> /dev/null || true
}

# Set trap for cleanup
trap cleanup EXIT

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

log_info "Starting Docker image tests for ${IMAGE_NAME}:${VERSION}"
echo ""

# Test 1: Image build verification
log_test "Test 1: Image build verification"
if docker image inspect "${IMAGE_NAME}:${VERSION}" &> /dev/null; then
    test_pass "Image exists and is valid"
else
    test_fail "Image not found or invalid"
    exit 1
fi

# Test 2: Check image metadata
log_test "Test 2: Image metadata"
LABELS=$(docker image inspect "${IMAGE_NAME}:${VERSION}" --format '{{.Config.Labels}}')
if echo "$LABELS" | grep -q "version"; then
    test_pass "Image has version label"
else
    test_fail "Image missing version label"
fi

# Test 3: Check non-root user
log_test "Test 3: Security - Non-root user"
USER=$(docker image inspect "${IMAGE_NAME}:${VERSION}" --format '{{.Config.User}}')
if [ "$USER" != "root" ] && [ -n "$USER" ]; then
    test_pass "Container runs as non-root user: ${USER}"
else
    test_fail "Container runs as root user"
fi

# Test 4: Run container with --help
log_test "Test 4: CLI --help command"
if docker run --rm "${IMAGE_NAME}:${VERSION}" --help &> /dev/null; then
    test_pass "CLI --help command works"
else
    test_fail "CLI --help command failed"
fi

# Test 5: Start container in background
log_test "Test 5: Container startup"
log_info "Starting container for testing..."
docker run -d \
    --name "${CONTAINER_NAME}" \
    -p "${PORT}:8000" \
    -e MCP_HOST=0.0.0.0 \
    -e MCP_PORT=8000 \
    -e LOG_LEVEL=INFO \
    "${IMAGE_NAME}:${VERSION}" &> /dev/null

if [ $? -eq 0 ]; then
    test_pass "Container started successfully"
else
    test_fail "Container failed to start"
    exit 1
fi

# Wait for container to be ready
sleep 3

# Test 6: Container health check
log_test "Test 6: Container health status"
HEALTH_STATUS=$(docker inspect --format='{{.State.Health.Status}}' "${CONTAINER_NAME}" 2>/dev/null || echo "unknown")
if [ "$HEALTH_STATUS" = "healthy" ] || [ "$HEALTH_STATUS" = "starting" ]; then
    test_pass "Container health check: ${HEALTH_STATUS}"
else
    test_fail "Container health check failed: ${HEALTH_STATUS}"
fi

# Test 7: Container is running
log_test "Test 7: Container runtime status"
RUNNING=$(docker ps --filter "name=${CONTAINER_NAME}" --format '{{.Status}}' | grep -c "Up" || echo "0")
if [ "$RUNNING" -gt 0 ]; then
    test_pass "Container is running"
else
    test_fail "Container is not running"
fi

# Test 8: Check container logs
log_test "Test 8: Container logs"
LOGS=$(docker logs "${CONTAINER_NAME}" 2>&1)
if [ -n "$LOGS" ]; then
    test_pass "Container has logs"
    log_info "Recent logs:"
    echo "$LOGS" | tail -5
else
    test_fail "Container has no logs"
fi

# Test 9: Volume mounts
log_test "Test 9: Volume mounts"
MOUNTS=$(docker inspect "${CONTAINER_NAME}" --format '{{json .Mounts}}')
if echo "$MOUNTS" | grep -q "Destination"; then
    test_pass "Container has volume mounts"
else
    log_warn "No volume mounts found (may be expected for some configurations)"
fi

# Test 10: Environment variables
log_test "Test 10: Environment variables"
ENV_VARS=$(docker exec "${CONTAINER_NAME}" env | grep -c "MCP_" || echo "0")
if [ "$ENV_VARS" -gt 0 ]; then
    test_pass "Environment variables set (${ENV_VARS} MCP_ variables found)"
else
    test_fail "Environment variables not set"
fi

# Test 11: Container resource limits
log_test "Test 11: Container resource usage"
STATS=$(docker stats "${CONTAINER_NAME}" --no-stream --format "{{.MemUsage}}" 2>/dev/null || echo "N/A")
if [ "$STATS" != "N/A" ]; then
    test_pass "Container stats accessible: ${STATS}"
else
    log_warn "Could not retrieve container stats"
fi

# Test 12: Clean container stop
log_test "Test 12: Container stop and cleanup"
if docker stop "${CONTAINER_NAME}" &> /dev/null; then
    test_pass "Container stopped successfully"
    sleep 1
    if docker rm "${CONTAINER_NAME}" &> /dev/null; then
        test_pass "Container removed successfully"
    else
        test_fail "Container removal failed"
    fi
else
    test_fail "Container stop failed"
fi

# Summary
echo ""
log_info "Test Summary:"
echo "================"
echo -e "${GREEN}Passed: ${TESTS_PASSED}${NC}"
echo -e "${RED}Failed: ${TESTS_FAILED}${NC}"
echo "Total:  $((TESTS_PASSED + TESTS_FAILED))"
echo ""

if [ $TESTS_FAILED -eq 0 ]; then
    log_info "All tests passed!"
    exit 0
else
    log_error "Some tests failed!"
    exit 1
fi
