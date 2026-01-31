"""
Configuration utilities for loading and merging YAML configurations.
"""

import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from .config import Settings


def load_yaml_config(config_path: str) -> Dict[str, Any]:
    """Load configuration from YAML file."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with open(path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def merge_configs(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively merge two configuration dictionaries."""
    result = base.copy()

    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_configs(result[key], value)
        else:
            result[key] = value

    return result


def create_settings_from_yaml(config_path: str, environment: str = "development") -> Settings:
    """Create Settings object from YAML configuration file."""
    # Load base config
    try:
        base_config = load_yaml_config(config_path)
    except FileNotFoundError:
        # Fallback to default settings
        return Settings()

    # Merge environment-specific config if available
    if environment != "default":
        env_config_path = Path(config_path).parent / f"{environment}.yaml"
        if env_config_path.exists():
            env_config = load_yaml_config(str(env_config_path))
            config = merge_configs(base_config, env_config)
        else:
            config = base_config
    else:
        config = base_config

    # Convert nested dictionaries to Pydantic models
    return _dict_to_settings(config)


def _dict_to_settings(config_dict: Dict[str, Any]) -> Settings:
    """Convert configuration dictionary to Settings object."""
    # Convert nested dictionaries to their respective models
    if "mcp_server" in config_dict:
        config_dict["mcp_server"] = config_dict["mcp_server"]

    if "vectorstore" in config_dict:
        config_dict["vectorstore"] = config_dict["vectorstore"]

    if "embeddings" in config_dict:
        config_dict["embeddings"] = config_dict["embeddings"]

    if "indexing" in config_dict:
        config_dict["indexing"] = config_dict["indexing"]

    if "performance" in config_dict:
        config_dict["performance"] = config_dict["performance"]

    if "paths" in config_dict:
        config_dict["paths"] = config_dict["paths"]

    return Settings(**config_dict)