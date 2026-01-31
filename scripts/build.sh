#!/bin/bash
set -e

# Build script for semantic-code-search package
# Cleans previous builds and creates new distribution packages

echo "=== Building semantic-code-search package ==="

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if required tools are installed
echo -e "${YELLOW}Checking build dependencies...${NC}"
python -m pip --version || { echo "Error: pip not found"; exit 1;}
python -m build --version || { echo "Installing build..."; python -m pip install --upgrade build; }
twine --version || { echo "Installing twine..."; python -m pip install --upgrade twine; }

# Clean previous builds
echo -e "${YELLOW}Cleaning previous builds...${NC}"
rm -rf dist/ build/ *.egg-info
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find . -type f -name "*.pyc" -delete 2>/dev/null || true

# Run tests before building
echo -e "${YELLOW}Running tests...${NC}"
if [ -f "pytest.ini" ]; then
    python -m pytest tests/ -v --tb=short || { echo "Tests failed! Aborting build."; exit 1; }
else
    echo "No pytest.ini found, skipping tests"
fi

# Build the package
echo -e "${YELLOW}Building package...${NC}"
python -m build

# Check the package
echo -e "${YELLOW}Checking package with twine...${NC}"
twine check dist/*

# Show results
echo -e "${GREEN}Build completed successfully!${NC}"
echo ""
echo "Distribution files:"
ls -lh dist/

echo ""
echo -e "${GREEN}Next steps:${NC}"
echo "1. Test the package locally: pip install dist/*.whl"
echo "2. Upload to TestPyPI: ./scripts/test-publish.sh"
echo "3. Upload to PyPI: ./scripts/publish.sh"
