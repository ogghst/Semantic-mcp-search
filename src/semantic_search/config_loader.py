"""
Configuration loader with environment support.
"""

import os
from pathlib import Path
from typing import Optional

from .config import get_settings, Settings
from .config_utils import create_settings_from_yaml
from .validation import validate_configuration, get_validation_summary


class ConfigLoader:
    """Configuration loader with environment support."""

    def __init__(self, config_dir: Optional[str] = None):
        """Initialize config loader."""
        self.config_dir = Path(config_dir) if config_dir else Path(__file__).parent.parent / "config"

    def load_config(self, environment: str = "development") -> Settings:
        """Load configuration for the specified environment."""
        config_file = self.config_dir / "base.yaml"

        # Try to load base config first
        if config_file.exists():
            settings = create_settings_from_yaml(str(config_file), environment)
        else:
            # Fallback to environment variables
            settings = get_settings()

        # Override with environment-specific settings
        env_config = self.config_dir / f"{environment}.yaml"
        if env_config.exists():
            env_settings = create_settings_from_yaml(str(env_config))
            settings._set_config_values(env_settings.dict())

        return settings

    def validate_config(self, settings: Settings = None) -> dict:
        """Validate configuration and return results."""
        if settings is None:
            settings = self.load_config()

        return validate_configuration(settings)

    def print_config_summary(self, environment: str = "development") -> None:
        """Print configuration summary and validation results."""
        settings = self.load_config(environment)
        validation = self.validate_config(settings)

        print(f"\n🔧 Configuration Summary ({environment.upper()}):")
        print("=" * 50)
        print(f"Debug Mode: {'✅' if settings.debug else '❌'}")
        print(f"Log Level: {settings.log_level}")
        print(f"MCP Server: {settings.mcp_server.host}:{settings.mcp_server.port} ({settings.mcp_server.transport})")
        print(f"Vector Store: {settings.vectorstore.type} → {settings.vectorstore.path}")
        print(f"Embeddings: {settings.embeddings.provider} - {settings.embeddings.model}")
        print(f"Codebase: {settings.paths.codebase_path}")
        print(f"Workers: {settings.performance.worker_count}")

        print(f"\n📋 Validation Results:")
        print(get_validation_summary(validation))

        if validation["is_valid"]:
            print("\n✅ Configuration is ready to use!")
        else:
            print("\n⚠️  Please fix configuration errors before proceeding.")


def get_environment() -> str:
    """Get current environment from environment variable."""
    return os.getenv("ENVIRONMENT", "development").lower()


# CLI helper functions
def setup_environment(env_name: str = None):
    """Setup environment for development/testing."""
    if env_name is None:
        env_name = get_environment()

    loader = ConfigLoader()
    settings = loader.load_config(env_name)

    # Set environment variables for subprocesses
    os.environ["ENVIRONMENT"] = env_name
    os.environ["DEBUG"] = str(settings.debug).lower()

    return settings


def print_current_config():
    """Print current configuration summary."""
    env = get_environment()
    loader = ConfigLoader()
    loader.print_config_summary(env)