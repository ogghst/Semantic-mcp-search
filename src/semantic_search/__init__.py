"""
Semantic Codebase Search MCP Server

A Model Context Protocol server for semantic code search using embeddings
and vector storage.
"""

__version__ = "0.1.0"

from .main import main
from .config import Settings, get_settings
from .config_loader import ConfigLoader, setup_environment, print_current_config
from .validation import validate_configuration, get_validation_summary

__all__ = [
    "__version__",
    "main",
    "Settings",
    "get_settings",
    "ConfigLoader",
    "setup_environment",
    "print_current_config",
    "validate_configuration",
    "get_validation_summary",
]
