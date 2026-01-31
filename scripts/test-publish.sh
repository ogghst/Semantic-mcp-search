#!/bin/bash
set -e

# Test PyPI publishing script for semantic-code-search package

echo "=== Publishing to TestPyPI ==="

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if .pypirc exists or API token is set
if [ -z "$TEST_PYPI_API_TOKEN" ] && ! grep -q "testpypi" ~/.pypirc 2>/dev/null; then
    echo -e "${RED}Error: TestPyPI credentials not found${NC}"
    echo "Please either:"
    echo "1. Set TEST_PYPI_API_TOKEN environment variable"
    echo "2. Or configure ~/.pypirc with testpypi section"
    exit 1
fi

# Build first
echo -e "${YELLOW}Building package...${NC}"
./scripts/build.sh

# Check if dist directory exists and has files
if [ ! -d "dist" ] || [ -z "$(ls -A dist)" ]; then
    echo -e "${RED}Error: No distribution files found. Build may have failed.${NC}"
    exit 1
fi

# Upload to TestPyPI
echo -e "${YELLOW}Uploading to TestPyPI...${NC}"

if [ -n "$TEST_PYPI_API_TOKEN" ]; then
    # Use token for authentication
    twine upload --repository testpypi \
        --username __token__ \
        --password "$TEST_PYPI_API_TOKEN" \
        dist/*
else
    # Use .pypirc configuration
    twine upload --repository testpypi dist/*
fi

echo -e "${GREEN}Successfully published to TestPyPI!${NC}"
echo ""
echo "Test installation with:"
echo "pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple semantic-code-search"
