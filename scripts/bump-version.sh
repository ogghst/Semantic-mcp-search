#!/bin/bash
# Version bumping script for semantic-code-search

set -e

VERSION_FILE="src/semantic_search/__init__.py"
PYPROJECT_FILE="pyproject.toml"
CHANGELOG_FILE="CHANGELOG.md"

# Get current version
CURRENT_VERSION=$(grep '^__version__' "$VERSION_FILE" | sed 's/__version__ = "\(.*\)"/\1/')
echo "Current version: $CURRENT_VERSION"

# Prompt for new version
read -p "Enter new version (X.Y.Z): " NEW_VERSION

# Validate version format
if ! [[ "$NEW_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "Error: Invalid version format. Use X.Y.Z (e.g., 0.1.0)"
    exit 1
fi

echo "Bumping version to $NEW_VERSION"

# Update __init__.py
sed -i "s/__version__ = \".*\"/__version__ = \"$NEW_VERSION\"/" "$VERSION_FILE"
echo "✓ Updated $VERSION_FILE"

# Update pyproject.toml
sed -i "s/version = \".*\"/version = \"$NEW_VERSION\"/" "$PYPROJECT_FILE"
echo "✓ Updated $PYPROJECT_FILE"

# Update CHANGELOG.md
TEMP_FILE=$(mktemp)
DATE=$(date +%Y-%m-%d)

# Create new changelog entry
cat > "$TEMP_FILE" << EOF
## [$NEW_VERSION] - $DATE

### Added
-

### Changed
-

### Fixed
-

### Removed
-

EOF

# Append rest of changelog
tail -n +3 "$CHANGELOG_FILE" >> "$TEMP_FILE"

# Replace changelog
mv "$TEMP_FILE" "$CHANGELOG_FILE"

echo "✓ Updated $CHANGELOG_FILE"
echo "  Please add your changes to the changelog"

# Update unreleased section if it exists
sed -i "s/\[Unreleased\]/[Unreleased]\n\n## [$NEW_VERSION] - $DATE/" "$CHANGELOG_FILE"

echo ""
echo "Version bumped successfully!"
echo ""
echo "Next steps:"
echo "1. Add changes to CHANGELOG.md"
echo "2. Commit: git commit -am \"Bump version to $NEW_VERSION\""
echo "3. Build: ./scripts/build.sh"
echo "4. Test: pip install dist/*.whl"
echo "5. Tag: git tag -a v$NEW_VERSION -m \"Release $NEW_VERSION\""
echo "6. Publish: ./scripts/publish.sh"
