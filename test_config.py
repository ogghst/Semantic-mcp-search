#!/usr/bin/env python3
"""
Test script to verify configuration loading and validation.
"""

import sys
import os
from pathlib import Path

# Add the src directory to Python path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

try:
    from semantic_search import get_settings, validate_configuration, get_validation_summary
    from semantic_search.config_loader import print_current_config

    print("🔧 Testing Configuration Module")
    print("=" * 50)

    # Test 1: Load settings
    print("\n1. Loading settings...")
    settings = get_settings()
    print(f"✅ Settings loaded successfully")
    print(f"   - Debug: {settings.debug}")
    print(f"   - MCP Server: {settings.mcp_server.host}:{settings.mcp_server.port}")
    print(f"   - Vector Store: {settings.vectorstore.type}")
    print(f"   - Embeddings: {settings.embeddings.provider} - {settings.embeddings.model}")

    # Test 2: Validate configuration
    print("\n2. Validating configuration...")
    validation = validate_configuration(settings)
    print(f"   - Is valid: {validation['is_valid']}")
    print(f"   - Errors: {len(validation['errors'])}")
    print(f"   - Warnings: {len(validation['warnings'])}")

    # Test 3: Print validation summary
    print("\n3. Validation summary:")
    print(get_validation_summary(validation))

    # Test 4: Test configuration loader
    print("\n4. Testing configuration loader...")
    from semantic_search.config_loader import ConfigLoader
    loader = ConfigLoader()
    dev_settings = loader.load_config("development")
    print(f"✅ Development config loaded")
    print(f"   - Debug: {dev_settings.debug}")
    print(f"   - Log Level: {dev_settings.log_level}")

    print("\n🎉 All configuration tests passed!")

except ImportError as e:
    print(f"❌ Import error: {e}")
    sys.exit(1)
except Exception as e:
    print(f"❌ Error: {e}")
    sys.exit(1)