#!/bin/bash
set -e

# Production PyPI publishing script for semantic-code-search package

echo "=== Publishing to PyPI ==="
echo -e "${RED}WARNING: This will publish to PRODUCTION PyPI!${NC}"
echo ""
read -p "Are you sure you want to continue? (yes/no): " confirm

if [ "$confirm" != "yes" ]; then
    echo "Aborting publish."
    exit 0
fi

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check version number
VERSION=$(grep '^version' pyproject.toml | sed 's/version = "\(.*\)"/\1/')
echo -e "${YELLOW}Publishing version $VERSION${NC}"
echo ""

# Check if .pypirc exists or API token is set
if [ -z "$PYPI_API_TOKEN" ] && ! grep -q "pypi" ~/.pypirc 2>/dev/null; then
    echo -e "${RED}Error: PyPI credentials not found${NC}"
    echo "Please either:"
    echo "1. Set PYPI_API_TOKEN environment variable"
    echo "2. Or configure ~/.pypirc with pypi section"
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

# Double check
echo ""
echo -e "${RED}Final confirmation: Publish version $VERSION to PRODUCTION PyPI?${NC}"
read -p "Type 'yes' to publish: " final_confirm

if [ "$final_confirm" != "yes" ]; then
    echo "Aborting publish."
    exit 0
fi

# Upload to PyPI
echo -e "${YELLOW}Uploading to PyPI...${NC}"

if [ -n "$PYPI_API_TOKEN" ]; then
    # Use token for authentication
    twine upload \
        --username __token__ \
        --password "$PYPI_API_TOKEN" \
        dist/*
else
    # Use .pypirc configuration
    twine upload dist/*
fi

echo -e "${GREEN}Successfully published to PyPI!${NC}"
echo ""
echo "Package will be available at:"
echo "https://pypi.org/project/semantic-code-search/"
echo ""
echo "Installation command:"
echo "pip install semantic-code-search"

# Optional: Create git tag
echo ""
read -p "Create git tag for this version? (yes/no): " create_tag
if [ "$create_tag" = "yes" ]; then
    git tag -a "v$VERSION" -m "Release version $VERSION"
    echo "Created tag v$VERSION"
    echo "Push with: git push origin v$VERSION"
fi
