"""
Configuration tests.
"""

import os
import pytest
from pathlib import Path
from unittest.mock import patch

from ..config import Settings, MCPServerSettings, VectorStoreSettings
from ..validation import validate_configuration, get_validation_summary
from ..config_utils import create_settings_from_yaml


class TestMCPServerSettings:
    """Test MCP Server settings."""

    def test_default_settings(self):
        """Test default settings."""
        settings = MCPServerSettings()
        assert settings.host == "localhost"
        assert settings.port == 8000
        assert settings.transport == "stdio"

    def test_port_validation(self):
        """Test port validation."""
        with pytest.raises(ValueError):
            MCPServerSettings(port=0)

        with pytest.raises(ValueError):
            MCPServerSettings(port=65536)

    def test_transport_validation(self):
        """Test transport validation."""
        with pytest.raises(ValueError):
            MCPServerSettings(transport="invalid")

    def test_valid_transport(self):
        """Test valid transport types."""
        valid_transports = ["stdio", "http"]
        for transport in valid_transports:
            settings = MCPServerSettings(transport=transport)
            assert settings.transport == transport


class TestVectorStoreSettings:
    """Test Vector Store settings."""

    def test_default_settings(self):
        """Test default settings."""
        settings = VectorStoreSettings()
        assert settings.type == "chroma"
        assert settings.path == "./data/vectorstore"
        assert settings.collection_name == "semantic_search"

    def test_vector_store_validation(self):
        """Test vector store type validation."""
        with pytest.raises(ValueError):
            VectorStoreSettings(type="invalid")

    def test_valid_types(self):
        """Test valid vector store types."""
        valid_types = ["chroma", "faiss", "milvus", "qdrant", "memory"]
        for type_name in valid_types:
            settings = VectorStoreSettings(type=type_name)
            assert settings.type == type_name


class TestSettings:
    """Test main Settings class."""

    def test_default_settings(self):
        """Test default settings."""
        settings = Settings()
        assert settings.debug is False
        assert settings.log_level == "INFO"

    @patch.dict(os.environ, {"MCP_PORT": "9000", "DEBUG": "true"})
    def test_environment_variables(self):
        """Test environment variable loading."""
        settings = Settings()
        assert settings.mcp_server.port == 9000
        assert settings.debug is True

    def test_get_vectorstore_path(self):
        """Test vector store path method."""
        settings = Settings()
        path = settings.get_vectorstore_path()
        assert isinstance(path, Path)

    def test_get_ignore_globs(self):
        """Test ignore patterns method."""
        settings = Settings()
        patterns = settings.get_ignore_globs()
        assert isinstance(patterns, list)
        assert len(patterns) > 0


class TestValidation:
    """Test configuration validation."""

    def test_valid_configuration(self):
        """Test valid configuration."""
        settings = Settings()
        result = validate_configuration(settings)
        assert result["is_valid"] is True
        assert len(result["errors"]) == 0

    def test_invalid_vectorstore_path(self):
        """Test invalid vector store path."""
        settings = Settings()
        settings.vectorstore.path = "/nonexistent/path"

        with patch('os.access', return_value=False):
            result = validate_configuration(settings)
            assert result["is_valid"] is False
            assert "vectorstore" in result["errors"]

    def test_missing_api_key(self):
        """Test missing API key for cloud provider."""
        settings = Settings()
        settings.embeddings.provider = "openai"
        settings.embeddings.api_key = None
        with patch.dict(os.environ, {}, clear=True):
            result = validate_configuration(settings)
            assert result["is_valid"] is False
            assert "embeddings" in result["errors"]

    def test_validation_summary(self):
        """Test validation summary generation."""
        result = {
            "is_valid": False,
            "errors": {"mcp_server": ["Port must be between 1 and 65535"]},
            "warnings": {"vectorstore": ["Using memory store is not persistent"]}
        }
        summary = get_validation_summary(result)
        assert "❌ Configuration validation failed" in summary
        assert "⚠️  Warnings" in summary


class TestConfigUtils:
    """Test configuration utilities."""

    def test_create_settings_from_yaml(self):
        """Test creating settings from YAML."""
        config_path = str(Path(__file__).parent.parent.parent.parent / "config/development.yaml")

        if Path(config_path).exists():
            settings = create_settings_from_yaml(config_path)
            assert settings.debug is True
            assert settings.log_level == "DEBUG"
            assert settings.embeddings.provider == "local"

    def test_load_nonexistent_config(self):
        """Test loading non-existent YAML."""
        with pytest.raises(FileNotFoundError):
            create_settings_from_yaml("/nonexistent/config.yaml")

    def test_fallback_to_default(self):
        """Test fallback to default settings."""
        settings = create_settings_from_yaml("/nonexistent/config.yaml")
        assert isinstance(settings, Settings)