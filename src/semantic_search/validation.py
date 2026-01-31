"""
Configuration validation utilities.
"""

import os
from pathlib import Path
from typing import List, Dict, Any
from .config import Settings


class ConfigValidationError(Exception):
    """Exception raised for configuration validation errors."""

    def __init__(self, message: str, field: str = None):
        self.field = field
        self.message = message
        super().__init__(message)


def validate_configuration(settings: Settings) -> Dict[str, List[str]]:
    """Validate configuration and return validation results."""
    errors: Dict[str, List[str]] = {}
    warnings: Dict[str, List[str]] = {}

    # Validate MCP Server settings
    try:
        _validate_mcp_server(settings.mcp_server, warnings)
    except ConfigValidationError as e:
        errors.setdefault("mcp_server", []).append(str(e))

    # Validate Vector Store settings
    try:
        _validate_vectorstore(settings.vectorstore, warnings)
    except ConfigValidationError as e:
        errors.setdefault("vectorstore", []).append(str(e))

    # Validate Embeddings settings
    try:
        _validate_embeddings(settings.embeddings, warnings)
    except ConfigValidationError as e:
        errors.setdefault("embeddings", []).append(str(e))

    # Validate Indexing settings
    try:
        _validate_indexing(settings.indexing, warnings)
    except ConfigValidationError as e:
        errors.setdefault("indexing", []).append(str(e))

    # Validate Performance settings
    try:
        _validate_performance(settings.performance, warnings)
    except ConfigValidationError as e:
        errors.setdefault("performance", []).append(str(e))

    # Validate Paths settings
    try:
        _validate_paths(settings.paths, settings.indexing, warnings)
    except ConfigValidationError as e:
        errors.setdefault("paths", []).append(str(e))

    return {
        "errors": errors,
        "warnings": warnings,
        "is_valid": len(errors) == 0
    }


def _validate_mcp_server(settings: Any, warnings: Dict[str, List[str]]) -> None:
    """Validate MCP Server settings."""
    if settings.port < 1024 and not settings.debug:
        warnings.setdefault("mcp_server", []).append(
            f"Port {settings.port} is below 1024, which requires root privileges. "
            "Consider using a port >= 1024 in production."
        )


def _validate_vectorstore(settings: Any, warnings: Dict[str, List[str]]) -> None:
    """Validate Vector Store settings."""
    # Check if path is writable
    try:
        path = Path(settings.path)
        if path.exists() and not os.access(path, os.W_OK):
            raise ConfigValidationError(f"Vector store path is not writable: {settings.path}")
    except PermissionError:
        raise ConfigValidationError(f"Permission denied for vector store path: {settings.path}")

    # Warn about production configurations
    if settings.type == "memory":
        warnings.setdefault("vectorstore", []).append(
            "Using memory vector store is not persistent. Data will be lost on restart."
        )


def _validate_embeddings(settings: Any, warnings: Dict[str, List[str]]) -> None:
    """Validate Embeddings settings."""
    # Check API key for cloud providers
    if settings.provider in ["openai"]:
        if not settings.api_key and not os.getenv("OPENAI_API_KEY"):
            raise ConfigValidationError(
                f"API key required for {settings.provider} provider"
            )

    # Warn about performance settings
    if settings.batch_size > 100 and not settings.debug:
        warnings.setdefault("embeddings", []).append(
            f"Large batch size {settings.batch_size} may increase memory usage."
        )

    # Warn about model compatibility
    if settings.provider == "openai" and settings.dimension not in [1536, 3072, 4096]:
        warnings.setdefault("embeddings", []).append(
            f"OpenAI embedding models typically support dimensions: 1536, 3072, 4096. "
            f"Using {settings.dimension} may cause issues."
        )


def _validate_indexing(settings: Any, warnings: Dict[str, List[str]]) -> None:
    """Validate Indexing settings."""
    # Check chunk size settings
    if settings.chunk_overlap >= settings.chunk_size:
        raise ConfigValidationError(
            "Chunk overlap must be smaller than chunk size"
        )

    # Warn about large file sizes
    if settings.max_file_size > 50 * 1024 * 1024:  # 50MB
        warnings.setdefault("indexing", []).append(
            f"Large maximum file size {settings.max_file_size} may impact performance."
        )

    # Check supported extensions
    if not settings.supported_extensions:
        raise ConfigValidationError(
            "At least one file extension must be supported"
        )


def _validate_performance(settings: Any, warnings: Dict[str, List[str]]) -> None:
    """Validate Performance settings."""
    # Check worker count against available CPUs
    import multiprocessing
    if settings.worker_count > multiprocessing.cpu_count() * 2:
        warnings.setdefault("performance", []).append(
            f"Worker count {settings.worker_count} exceeds available CPUs. "
            f"Consider reducing to avoid performance degradation."
        )

    # Check memory usage
    if settings.cache_size > 10000 and not settings.debug:
        warnings.setdefault("performance", []).append(
            f"Large cache size {settings.cache_size} may cause memory issues."
        )


def _validate_paths(settings: Any, indexing_settings: Any, warnings: Dict[str, List[str]]) -> None:
    """Validate Paths settings."""
    # Check codebase path
    codebase_path = Path(settings.codebase_path)
    if not codebase_path.exists():
        raise ConfigValidationError(
            f"Codebase path does not exist: {settings.codebase_path}"
        )

    if not codebase_path.is_dir():
        raise ConfigValidationError(
            f"Codebase path is not a directory: {settings.codebase_path}"
        )

    # Check if codebase contains any files to index
    has_files = any(
        (codebase_path / pattern).glob("*")
        for pattern in indexing_settings.supported_extensions
    )
    if not has_files:
        warnings.setdefault("paths", []).append(
            "No supported files found in codebase path. Check your file extensions."
        )

    # Check directory permissions
    if not os.access(codebase_path, os.R_OK):
        raise ConfigValidationError(
            f"Read permission denied for codebase path: {settings.codebase_path}"
        )


def get_validation_summary(validation_results: Dict[str, Any]) -> str:
    """Generate a human-readable validation summary."""
    if validation_results["is_valid"]:
        return "✅ Configuration is valid"

    lines = ["❌ Configuration validation failed:"]
    for section, errors in validation_results["errors"].items():
        lines.append(f"\n  {section.upper()}:")
        for error in errors:
            lines.append(f"    • {error}")

    if validation_results["warnings"]:
        lines.append("\n⚠️  Warnings:")
        for section, warnings in validation_results["warnings"].items():
            lines.append(f"\n  {section.upper()}:")
            for warning in warnings:
                lines.append(f"    • {warning}")

    return "\n".join(lines)