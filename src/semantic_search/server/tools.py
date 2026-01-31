"""
Tool implementations for the Semantic Codebase Search MCP server.

This module provides MCP tools for semantic search, codebase reindexing,
and monitoring indexing status with comprehensive security measures.
"""

import asyncio
import logging
from typing import Any, Optional
from pathlib import Path

from mcp.types import TextContent
from pydantic import BaseModel, Field, field_validator

from semantic_search.security import (
    InputValidator,
    PathValidator,
    check_log_for_secrets,
)
from semantic_search.security.errors import (
    SecurityError,
    InputValidationError as SecurityInputValidationError,
    PathTraversalError,
    UnsafePathError,
)

logger = logging.getLogger("semantic-code-search")

# Initialize global security validators
# These are configured with conservative defaults
_input_validator = InputValidator(
    max_query_length=1000,
    max_path_length=4096,
    max_filter_count=10,
    allow_html=False,
)

_path_validator = None  # Will be initialized with workspace root


def get_path_validator(allowed_dirs: list[str] | None = None) -> PathValidator:
    """Get or create a PathValidator instance."""
    global _path_validator
    if _path_validator is None and allowed_dirs is not None:
        _path_validator = PathValidator(
            allowed_dirs=allowed_dirs,
            allowed_extensions={
                ".py", ".js", ".ts", ".jsx", ".tsx", ".md",
                ".txt", ".json", ".yaml", ".yml", ".toml"
            },
            follow_symlinks=False,
        )
    return _path_validator


# ============================================================================
# Data Models
# ============================================================================

class SearchResult(BaseModel):
    """A single search result containing code snippet information."""

    filepath: str = Field(..., description="Path to the file containing the code")
    snippet: str = Field(..., description="The relevant code snippet")
    score: float = Field(..., description="Similarity score (0-1, higher is better)", ge=0.0, le=1.0)
    line_numbers: tuple[int, int] = Field(
        ..., description="Start and end line numbers (inclusive)"
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata (language, token_count, etc.)"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "filepath": "src/auth/middleware.py",
                "snippet": "def authenticate(request):\n    # Verify JWT token\n    ...",
                "score": 0.92,
                "line_numbers": (42, 56),
                "metadata": {"language": "python", "token_count": 128}
            }
        }
    }


class IndexingStatus(BaseModel):
    """Status of a triggered indexing operation."""

    status: str = Field(..., description="Current status: indexing, ready, or error")
    message: str = Field(..., description="Human-readable status message")
    progress_percentage: Optional[float] = Field(
        None, description="Progress percentage (0-100)", ge=0.0, le=100.0
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "status": "indexing",
                "message": "Indexing started for /home/user/project",
                "progress_percentage": 0.0,
            }
        }
    }


class StatusResource(BaseModel):
    """Real-time indexing status resource."""

    status: str = Field(
        ..., description="Overall status: indexing, ready, or error"
    )
    progress_percentage: float = Field(..., description="Progress percentage (0-100)", ge=0.0, le=100.0)
    current_file: Optional[str] = Field(
        None, description="Currently processing file (if indexing)"
    )
    vector_store_health: str = Field(
        ..., description="Vector store health status: ok, error, or degraded"
    )
    indexed_files_count: int = Field(
        ..., description="Total number of indexed files", ge=0
    )
    total_chunks_count: int = Field(
        ..., description="Total number of indexed code chunks", ge=0
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "status": "indexing",
                "progress_percentage": 45.5,
                "current_file": "src/main.py",
                "vector_store_health": "ok",
                "indexed_files_count": 150,
                "total_chunks_count": 1250,
            }
        }
    }


# ============================================================================
# Input Validation Models
# ============================================================================

class SemanticSearchParams(BaseModel):
    """Input parameters for semantic_search tool."""

    query: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Natural language search query"
    )
    top_k: int = Field(
        default=10,
        ge=1,
        le=100,
        description="Maximum number of results to return"
    )
    filters: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional filters (e.g., path_filter, language)"
    )

    @field_validator("query")
    @classmethod
    def validate_query(cls, v: str) -> str:
        """Validate and sanitize search query."""
        # Use security validator for comprehensive checks
        try:
            return _input_validator.validate_query(v)
        except SecurityInputValidationError as e:
            # Re-raise as Pydantic ValidationError
            raise ValueError(str(e)) from e

    @field_validator("filters")
    @classmethod
    def validate_filters(cls, v: dict[str, Any]) -> dict[str, Any]:
        """Validate filter parameters."""
        # Use security validator for comprehensive filter validation
        try:
            return _input_validator.validate_filters(v)
        except SecurityInputValidationError as e:
            raise ValueError(str(e)) from e


class ReindexParams(BaseModel):
    """Input parameters for reindex_codebase tool."""

    force: bool = Field(
        default=False,
        description="Force full reindex even if files haven't changed"
    )
    path: str = Field(
        default=".",
        description="Root path to re-index (defaults to current workspace)"
    )

    @field_validator("path")
    @classmethod
    def validate_path(cls, v: str) -> str:
        """Validate path parameter with security checks."""
        if not v or not isinstance(v, str):
            raise ValueError("path must be a non-empty string")

        # Check for path traversal patterns
        dangerous_patterns = ["../", "..\\", "~", "${"]
        for pattern in dangerous_patterns:
            if pattern in v:
                raise ValueError(
                    f"Path contains potentially dangerous pattern: {pattern}"
                )

        return v


# ============================================================================
# MCP Tool Definitions
# ============================================================================

def get_semantic_search() -> Any:
    """
    Get the semantic_search tool definition.

    Returns:
        MCP Tool object for semantic search.
    """
    from mcp.types import Tool

    return Tool(
        name="semantic_search",
        description=(
            "Performs semantic search over the indexed codebase to find "
            "relevant code snippets using natural language queries."
        ),
        inputSchema=SemanticSearchParams.model_json_schema(),
    )


def get_reindex_codebase() -> Any:
    """
    Get the reindex_codebase tool definition.

    Returns:
        MCP Tool object for codebase reindexing.
    """
    from mcp.types import Tool

    return Tool(
        name="reindex_codebase",
        description=(
            "Manually triggers a full re-indexing of the specified path. "
            "Useful if automatic detection fails or for forcing updates."
        ),
        inputSchema=ReindexParams.model_json_schema(),
    )


def get_indexing_status() -> Any:
    """
    Get the indexing_status resource definition.

    Returns:
        MCP Resource object for indexing status.
    """
    from mcp.types import Resource

    return Resource(
        uri="indexing://status",
        name="Indexing Status",
        description="Real-time status of the indexing process",
        mimeType="application/json",
    )


# ============================================================================
# Tool Handlers
# ============================================================================

# Global state for tool handlers (initialized by server)
_pipeline: Optional["IndexingPipeline"] = None
_embeddings: Optional["EmbeddingGenerator"] = None
_storage: Optional["VectorStore"] = None
_indexing_state: dict[str, Any] = {
    "status": "ready",
    "progress": 0.0,
    "current_file": None,
    "error": None
}


def initialize_tools(
    pipeline: "IndexingPipeline",
    embeddings: "EmbeddingGenerator",
    storage: "VectorStore"
) -> None:
    """
    Initialize tool handlers with dependencies.

    Args:
        pipeline: Indexing pipeline instance
        embeddings: Embedding generator instance
        storage: Vector store instance
    """
    global _pipeline, _embeddings, _storage
    _pipeline = pipeline
    _embeddings = embeddings
    _storage = storage
    logger.info("Tool handlers initialized successfully")


async def handle_semantic_search(arguments: dict[str, Any]) -> list[TextContent]:
    """
    Handle semantic_search tool calls.

    Performs semantic search over the indexed codebase by:
    1. Validating input parameters
    2. Converting query to embedding vector
    3. Searching vector store with optional filters
    4. Formatting and returning results

    Args:
        arguments: Tool arguments containing query, top_k, and optional filters.

    Returns:
        List of search results as text content.

    Raises:
        ValueError: If query is invalid or search fails
        RuntimeError: If dependencies not initialized

    Example:
        >>> result = await handle_semantic_search({
        ...     "query": "how is authentication handled?",
        ...     "top_k": 5,
        ...     "filters": {"path_filter": "src/auth/*", "language": "python"}
        ... })
    """
    # Check dependencies
    if _embeddings is None or _storage is None:
        raise RuntimeError("Tool handlers not initialized. Call initialize_tools() first.")

    # Validate input
    try:
        params = SemanticSearchParams(**arguments)
    except Exception as e:
        raise ValueError(f"Invalid search parameters: {str(e)}") from e

    # Security: Check for secrets in query before logging
    is_query_safe, logged_query = check_log_for_secrets(params.query)
    if not is_query_safe:
        logger.warning(f"Potential secret detected in search query, using sanitized version")
    logger.info(f"Semantic search query: {logged_query}")
    logger.debug(f"Top K: {params.top_k}, Filters: {params.filters}")

    try:
        # Step 1: Convert query to embedding
        query_embedding = await _embeddings.embed_query(params.query)
        logger.debug(f"Generated query embedding with dimension {len(query_embedding)}")

        # Step 2: Prepare filters
        search_filters = {}
        if "path_filter" in params.filters:
            search_filters["file_path"] = params.filters["path_filter"]
        if "language" in params.filters:
            search_filters["language"] = params.filters["language"]

        # Step 3: Search vector store
        raw_results = await _storage.search(
            query_embedding=query_embedding,
            limit=params.top_k,
            filters=search_filters if search_filters else None
        )

        # Step 4: Apply min_score filter if specified
        if "min_score" in params.filters:
            min_score = params.filters["min_score"]
            raw_results = [r for r in raw_results if r.score >= min_score]

        # Step 5: Format results
        formatted_results = []
        for result in raw_results:
            search_result = SearchResult(
                filepath=result.metadata.get("file_path", result.id),
                snippet=result.content,
                score=float(result.score),
                line_numbers=(
                    result.metadata.get("start_line", 0),
                    result.metadata.get("end_line", 0)
                ),
                metadata={
                    "language": result.metadata.get("language", "unknown"),
                    "token_count": result.metadata.get("token_count", 0),
                    "id": result.id
                }
            )
            formatted_results.append(search_result.model_dump_json(indent=2))

        logger.info(f"Found {len(formatted_results)} results for query: {params.query}")

        # Return results as formatted JSON
        return [TextContent(
            type="text",
            text="\n\n".join(formatted_results) if formatted_results else "No results found."
        )]

    except Exception as e:
        logger.error(f"Search failed: {str(e)}", exc_info=True)
        raise RuntimeError(f"Semantic search failed: {str(e)}") from e


async def handle_reindex_codebase(arguments: dict[str, Any]) -> list[TextContent]:
    """
    Handle reindex_codebase tool calls.

    Triggers a full or incremental reindexing of the codebase by:
    1. Validating input parameters and path
    2. Checking if indexing is already in progress
    3. Triggering the indexing pipeline
    4. Returning initial status

    Args:
        arguments: Tool arguments containing optional force and path parameters.

    Returns:
        Indexing status as text content.

    Raises:
        ValueError: If path is invalid or doesn't exist
        RuntimeError: If dependencies not initialized or indexing already in progress

    Example:
        >>> result = await handle_reindex_codebase({
        ...     "force": True,
        ...     "path": "/home/user/project"
        ... })
    """
    # Check dependencies
    if _pipeline is None:
        raise RuntimeError("Tool handlers not initialized. Call initialize_tools() first.")

    # Validate input
    try:
        params = ReindexParams(**arguments)
    except Exception as e:
        raise ValueError(f"Invalid reindex parameters: {str(e)}") from e

    # Check if already indexing
    if _indexing_state["status"] == "indexing":
        raise RuntimeError("Indexing already in progress. Please wait for current operation to complete.")

    logger.info(f"Re-indexing requested for path: {params.path} (force={params.force})")

    # Update indexing state
    _indexing_state["status"] = "indexing"
    _indexing_state["progress"] = 0.0
    _indexing_state["current_file"] = None
    _indexing_state["error"] = None

    try:
        # Run indexing in background to avoid blocking
        asyncio.create_task(_run_indexing(params.path, params.force))

        # Return initial status
        status = IndexingStatus(
            status="indexing",
            message=f"Indexing started for {params.path}",
            progress_percentage=0.0,
        ).model_dump_json(indent=2)

        return [TextContent(type="text", text=status)]

    except Exception as e:
        _indexing_state["status"] = "error"
        _indexing_state["error"] = str(e)
        logger.error(f"Failed to start indexing: {str(e)}", exc_info=True)
        raise RuntimeError(f"Failed to start indexing: {str(e)}") from e


async def _run_indexing(path: str, force: bool) -> None:
    """
    Run indexing pipeline in the background.

    Args:
        path: Root path to index
        force: Whether to force full reindex
    """
    global _indexing_state

    try:
        logger.info(f"Starting indexing pipeline for {path}")

        # Run the indexing pipeline
        stats = await _pipeline.index_repository(force_reindex=force)

        # Update state based on results
        if stats.errors:
            _indexing_state["status"] = "error"
            _indexing_state["error"] = f"Indexing completed with {len(stats.errors)} errors"
            logger.warning(f"Indexing completed with errors: {stats.errors}")
        else:
            _indexing_state["status"] = "ready"
            _indexing_state["progress"] = 100.0

        _indexing_state["current_file"] = None

        logger.info(
            f"Indexing completed: {stats.files_processed} files, "
            f"{stats.chunks_created} chunks, {stats.duration_seconds:.2f}s"
        )

    except Exception as e:
        _indexing_state["status"] = "error"
        _indexing_state["error"] = str(e)
        logger.error(f"Indexing pipeline failed: {str(e)}", exc_info=True)


async def handle_indexing_status() -> str:
    """
    Handle indexing_status resource reads.

    Returns current indexing status including:
    - Overall status (indexing, ready, error)
    - Progress percentage
    - Currently processing file
    - Vector store health
    - Indexed files and chunks count

    Returns:
        Current indexing status as JSON string.

    Raises:
        RuntimeError: If dependencies not initialized

    Example:
        >>> status_json = await handle_indexing_status()
    """
    # Check dependencies
    if _storage is None or _pipeline is None:
        raise RuntimeError("Tool handlers not initialized. Call initialize_tools() first.")

    logger.debug("Indexing status requested")

    try:
        # Get vector store stats
        total_chunks = await _storage.count()

        # Determine vector store health
        vector_store_health = "ok"
        if total_chunks == 0 and _indexing_state["status"] == "ready":
            vector_store_health = "degraded"

        # Build status response
        status = StatusResource(
            status=_indexing_state["status"],
            progress_percentage=_indexing_state["progress"],
            current_file=_indexing_state.get("current_file"),
            vector_store_health=vector_store_health,
            indexed_files_count=_indexing_state.get("indexed_files", 0),
            total_chunks_count=total_chunks,
        )

        return status.model_dump_json(indent=2)

    except Exception as e:
        logger.error(f"Failed to get indexing status: {str(e)}", exc_info=True)
        # Return error status
        error_status = StatusResource(
            status="error",
            progress_percentage=0.0,
            current_file=None,
            vector_store_health="error",
            indexed_files_count=0,
            total_chunks_count=0,
        )
        return error_status.model_dump_json(indent=2)
