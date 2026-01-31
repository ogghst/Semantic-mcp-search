"""
Configuration management for Semantic Search MCP Server.

Uses Pydantic BaseSettings for environment variable loading with validation.
"""

import os
from pathlib import Path
from typing import List, Optional
from pydantic import BaseSettings, Field, validator
from functools import lru_cache


class MCPServerSettings(BaseSettings):
    """MCP Server configuration."""

    host: str = Field(default="localhost", description="MCP server host")
    port: int = Field(default=8000, description="MCP server port", ge=1, le=65535)
    transport: str = Field(default="stdio", description="MCP transport type (stdio/http)")

    # Additional server settings
    timeout: int = Field(default=30, description="Request timeout in seconds", ge=1, le=300)
    max_connections: int = Field(default=100, description="Maximum concurrent connections", ge=1, le=10000)

    @validator("transport")
    def validate_transport(cls, v):
        allowed_transports = {"stdio", "http"}
        if v not in allowed_transports:
            raise ValueError(f"Transport must be one of: {allowed_transports}")
        return v

    class Config:
        env_prefix = "MCP_"


class VectorStoreSettings(BaseSettings):
    """Vector store configuration."""

    type: str = Field(default="chroma", description="Vector store type")
    path: str = Field(default="./data/vectorstore", description="Vector store storage path")
    collection_name: str = Field(default="semantic_search", description="Vector collection name")

    # Vector store specific settings
    distance_metric: str = Field(default="cosine", description="Distance metric for similarity search")
    persist_directory: Optional[str] = Field(default=None, description="Override persist directory")

    @validator("type")
    def validate_vector_store_type(cls, v):
        allowed_types = {"chroma", "faiss", "milvus", "qdrant", "memory"}
        if v not in allowed_types:
            raise ValueError(f"Vector store type must be one of: {allowed_types}")
        return v

    @validator("path")
    def validate_path(cls, v):
        if v:
            Path(v).mkdir(parents=True, exist_ok=True)
        return v

    class Config:
        env_prefix = "VECTORSTORE_"


class EmbeddingsSettings(BaseSettings):
    """Embeddings configuration."""

    provider: str = Field(default="openai", description="Embeddings provider")
    model: str = Field(default="text-embedding-ada-002", description="Embeddings model")
    batch_size: int = Field(default=100, description="Batch size for processing", ge=1, le=1000)
    dimension: int = Field(default=1536, description="Embedding dimension", ge=1, le=4096)

    # Provider-specific settings
    api_key: Optional[str] = Field(default=None, description="API key for embeddings provider")
    base_url: Optional[str] = Field(default=None, description="Base URL for embeddings provider")
    timeout: int = Field(default=30, description="API timeout in seconds", ge=1, le=300)

    @validator("provider")
    def validate_provider(cls, v):
        allowed_providers = {"openai", "local", "sentence-transformers", "huggingface", "c2llm"}
        if v not in allowed_providers:
            raise ValueError(f"Embeddings provider must be one of: {allowed_providers}")
        return v

    @validator("model")
    def validate_model_for_provider(cls, v, values):
        provider = values.get("provider")
        if provider == "openai" and "text-embedding-3-" not in v:
            raise ValueError("OpenAI model must start with 'text-embedding-3-'")
        return v

    class Config:
        env_prefix = "EMBEDDINGS_"


class IndexingSettings(BaseSettings):
    """Document indexing configuration."""

    chunk_size: int = Field(default=1000, description="Document chunk size in characters", ge=100, le=10000)
    chunk_overlap: int = Field(default=200, description="Chunk overlap in characters", ge=0, le=1000)
    max_file_size_mb: int = Field(default=10, description="Maximum file size in MB", ge=1, le=100)

    # File patterns for inclusion/exclusion
    include_patterns: List[str] = Field(
        default=["**/*.py", "**/*.js", "**/*.ts", "**/*.md", "**/*.txt", "**/*.json", "**/*.yaml", "**/*.yml"],
        description="Glob patterns for files to include"
    )
    exclude_patterns: List[str] = Field(
        default=[
            "**/node_modules/**",
            "**/.git/**",
            "**/venv/**",
            "**/env/**",
            "**/__pycache__/**",
            "**/.pytest_cache/**",
            "**/dist/**",
            "**/build/**",
            "**/.DS_Store",
            "**/Thumbs.db"
        ],
        description="Glob patterns for files/directories to exclude"
    )

    # Indexing behavior
    recursive: bool = Field(default=True, description="Recursively search directories")
    follow_symlinks: bool = Field(default=False, description="Follow symbolic links")
    skip_hidden: bool = Field(default=True, description="Skip hidden files and directories")

    class Config:
        env_prefix = "INDEXING_"


class PerformanceSettings(BaseSettings):
    """Performance optimization settings."""

    worker_count: int = Field(default=4, description="Number of worker threads", ge=1, le=32)
    batch_size: int = Field(default=50, description="Processing batch size", ge=1, le=1000)
    cache_size: int = Field(default=1000, description="Cache size for embeddings", ge=0, le=10000)

    # Performance tuning
    max_concurrent_requests: int = Field(default=10, description="Max concurrent API requests", ge=1, le=100)
    request_timeout: int = Field(default=60, description="API request timeout in seconds", ge=1, le=300)
    enable_caching: bool = Field(default=True, description="Enable result caching")

    # Vector search settings
    search_limit: int = Field(default=10, description="Default search result limit", ge=1, le=100)
    search_threshold: float = Field(default=0.7, description="Similarity threshold", ge=0.0, le=1.0)

    class Config:
        env_prefix = "PERFORMANCE_"


class PathsSettings(BaseSettings):
    """File system paths configuration."""

    codebase_path: str = Field(default="./codebase", description="Path to codebase directory")
    ignore_patterns: List[str] = Field(
        default=[
            "**/node_modules/**",
            "**/.git/**",
            "**/venv/**",
            "**/env/**",
            "**/__pycache__/**",
            "**/.pytest_cache/**",
            "**/dist/**",
            "**/build/**",
            "**/.DS_Store",
            "**/Thumbs.db"
        ],
        description="Patterns to ignore during indexing"
    )

    # Additional data paths
    temp_dir: str = Field(default="./temp", description="Temporary files directory")
    logs_dir: str = Field(default="./logs", description="Log files directory")

    @validator("codebase_path")
    def validate_codebase_path(cls, v):
        if not os.path.exists(v):
            raise ValueError(f"Codebase path does not exist: {v}")
        return os.path.abspath(v)

    @validator("ignore_patterns")
    def validate_ignore_patterns(cls, v):
        if not isinstance(v, list):
            raise ValueError("ignore_patterns must be a list")
        return v

    @validator(["temp_dir", "logs_dir"])
    def validate_directories(cls, v, values):
        Path(v).mkdir(parents=True, exist_ok=True)
        return os.path.abspath(v)

    class Config:
        env_prefix = "PATHS_"


class ResilienceSettings(BaseSettings):
    """Resilience and fault tolerance configuration."""

    # Retry configuration
    retry_max_attempts: int = Field(default=3, description="Maximum retry attempts", ge=0, le=10)
    retry_base_delay: float = Field(default=1.0, description="Base delay for exponential backoff (seconds)", ge=0.1, le=60)
    retry_max_delay: float = Field(default=60.0, description="Maximum delay between retries (seconds)", ge=1, le=300)
    retry_jitter: bool = Field(default=True, description="Add jitter to retry delays")
    retry_jitter_factor: float = Field(default=0.1, description="Jitter as percentage of delay", ge=0.0, le=1.0)

    # Circuit breaker configuration
    circuit_breaker_enabled: bool = Field(default=True, description="Enable circuit breaker pattern")
    circuit_breaker_failure_threshold: int = Field(default=5, description="Failures before opening circuit", ge=1, le=100)
    circuit_breaker_success_threshold: int = Field(default=2, description="Successes to close circuit", ge=1, le=10)
    circuit_breaker_timeout: float = Field(default=60.0, description="Seconds before attempting reset", ge=1, le=600)

    # Timeout configuration
    default_timeout: float = Field(default=30.0, description="Default operation timeout (seconds)", ge=1, le=300)
    embedding_timeout: float = Field(default=30.0, description="Embedding generation timeout (seconds)", ge=1, le=300)
    vector_store_timeout: float = Field(default=10.0, description="Vector store operation timeout (seconds)", ge=1, le=120)
    indexing_timeout: float = Field(default=300.0, description="Indexing operation timeout (seconds)", ge=10, le=3600)

    # Graceful degradation
    enable_graceful_degradation: bool = Field(default=True, description="Enable graceful degradation")
    fallback_to_cache: bool = Field(default=True, description="Fallback to cached results on failure")
    return_partial_results: bool = Field(default=False, description="Return partial results on error")

    # Failure handling
    continue_on_non_critical_errors: bool = Field(default=True, description="Continue on non-critical errors")
    log_all_failures: bool = Field(default=True, description="Log all failures for monitoring")

    class Config:
        env_prefix = "RESILIENCE_"


class Settings(BaseSettings):
    """Main settings class that combines all settings."""

    # Component settings
    mcp_server: MCPServerSettings = Field(default_factory=MCPServerSettings)
    vectorstore: VectorStoreSettings = Field(default_factory=VectorStoreSettings)
    embeddings: EmbeddingsSettings = Field(default_factory=EmbeddingsSettings)
    indexing: IndexingSettings = Field(default_factory=IndexingSettings)
    performance: PerformanceSettings = Field(default_factory=PerformanceSettings)
    paths: PathsSettings = Field(default_factory=PathsSettings)
    resilience: ResilienceSettings = Field(default_factory=ResilienceSettings)

    # Application settings
    debug: bool = Field(default=False, description="Enable debug mode")
    log_level: str = Field(default="INFO", description="Log level")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

    def validate_all(self) -> None:
        """Validate all settings and create necessary directories."""
        # Validate paths
        self.paths.validate_codebase_path(self.paths.codebase_path)

        # Create directories
        for path in [self.vectorstore.path, self.paths.temp_dir, self.paths.logs_dir]:
            Path(path).mkdir(parents=True, exist_ok=True)

    def get_vectorstore_path(self) -> Path:
        """Get the vector store path as a Path object."""
        return Path(self.vectorstore.path)

    def get_ignore_globs(self) -> List[str]:
        """Get ignore patterns as glob patterns."""
        return self.paths.ignore_patterns


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    settings = Settings()
    settings.validate_all()
    return settings