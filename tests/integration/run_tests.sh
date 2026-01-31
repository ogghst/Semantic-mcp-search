#!/bin/bash
# Test runner script for MCP tools integration tests

set -e

echo "================================================"
echo "MCP Tools Integration Test Runner"
echo "================================================"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check Python version
echo "Checking Python version..."
python3 --version || {
    echo -e "${RED}Error: Python 3 not found${NC}"
    exit 1
}
echo ""

# Check if pytest is installed
echo "Checking pytest installation..."
if ! python3 -m pytest --version 2>/dev/null; then
    echo -e "${YELLOW}pytest not found. Attempting to install...${NC}"
    pip3 install pytest pytest-asyncio --user || {
        echo -e "${RED}Failed to install pytest. Please install manually:${NC}"
        echo "  pip install pytest pytest-asyncio"
        exit 1
    }
fi
echo ""

# Syntax check
echo "Running syntax checks..."
python3 -m py_compile src/semantic_search/server/tools.py && {
    echo -e "${GREEN}✓ tools.py syntax OK${NC}"
} || {
    echo -e "${RED}✗ tools.py syntax errors${NC}"
    exit 1
}

python3 -m py_compile tests/integration/test_mcp_tools.py && {
    echo -e "${GREEN}✓ test_mcp_tools.py syntax OK${NC}"
} || {
    echo -e "${RED}✗ test_mcp_tools.py syntax errors${NC}"
    exit 1
}
echo ""

# Run tests
echo "================================================"
echo "Running MCP Tools Integration Tests"
echo "================================================"
echo ""

python3 -m pytest tests/integration/test_mcp_tools.py \
    -v \
    --tb=short \
    --asyncio-mode=auto \
    "$@"

# Exit with appropriate code
if [ $? -eq 0 ]; then
    echo ""
    echo -e "${GREEN}================================================"
    echo "All tests passed!"
    echo "================================================${NC}"
    exit 0
else
    echo ""
    echo -e "${RED}================================================"
    echo "Some tests failed!"
    echo "================================================${NC}"
    exit 1
fi
