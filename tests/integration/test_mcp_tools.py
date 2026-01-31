"""
Integration tests for MCP tools.

Tests the complete MCP tool implementations including:
- semantic_search tool
- reindex_codebase tool
- indexing_status resource
"""

import asyncio
from pathlib import Path
from typing import List
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from mcp.types import TextContent

from semantic_search.server.tools import (
    initialize_tools,
    handle_semantic_search,
    handle_reindex_codebase,
    handle_indexing_status,
    SearchResult,
    IndexingStatus,
    StatusResource,
    SemanticSearchParams,
    ReindexParams,
)
from semantic_search.storage.base import SearchResult as VectorSearchResult
from semantic_search.indexer.pipeline import IndexingStats


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_embeddings():
    """Mock embedding generator."""
    mock = AsyncMock()
    mock.embed_query = AsyncMock(return_value=[0.1, 0.2, 0.3, 0.4] * 384)  # 1536 dim
    mock.embed = AsyncMock(return_value=[0.1, 0.2, 0.3, 0.4] * 384)
    mock.embed_batch = AsyncMock(return_value=[[0.1, 0.2, 0.3, 0.4] * 384])
    mock.get_dimension = MagicMock(return_value=1536)
    return mock


@pytest.fixture
def mock_storage():
    """Mock vector store."""
    mock = AsyncMock()
    mock.count = AsyncMock(return_value=1250)

    # Mock search results
    def mock_search_fn(query_embedding, limit=10, filters=None):
        return [
            VectorSearchResult(
                id="src/auth/middleware.py:42-56",
                content="def authenticate(request):\n    # Verify JWT token\n    ...",
                score=0.92,
                metadata={
                    "file_path": "src/auth/middleware.py",
                    "start_line": 42,
                    "end_line": 56,
                    "language": "python",
                    "token_count": 128
                }
            ),
            VectorSearchResult(
                id="src/auth/jwt.py:10-25",
                content="class JWTValidator:\n    def validate(self, token):\n        ...",
                score=0.88,
                metadata={
                    "file_path": "src/auth/jwt.py",
                    "start_line": 10,
                    "end_line": 25,
                    "language": "python",
                    "token_count": 95
                }
            ),
        ]

    mock.search = AsyncMock(side_effect=mock_search_fn)
    return mock


@pytest.fixture
def mock_pipeline():
    """Mock indexing pipeline."""
    mock = AsyncMock()

    def mock_index_fn(force_reindex=False):
        return IndexingStats(
            files_processed=150,
            files_skipped=20,
            chunks_created=1250,
            total_tokens=45000,
            embeddings_generated=1250,
            errors=[],
            duration_seconds=15.5,
            merkle_root="abc123"
        )

    mock.index_repository = AsyncMock(side_effect=mock_index_fn)
    return mock


@pytest.fixture
def initialized_tools(mock_embeddings, mock_storage, mock_pipeline):
    """Initialize tool handlers with mocks."""
    initialize_tools(mock_pipeline, mock_embeddings, mock_storage)
    yield
    # Reset global state after each test
    from semantic_search.server.tools import _indexing_state
    _indexing_state.update({
        "status": "ready",
        "progress": 0.0,
        "current_file": None,
        "error": None
    })


# ============================================================================
# Pydantic Model Tests
# ============================================================================

class TestSearchResult:
    """Test SearchResult model validation."""

    def test_valid_search_result(self):
        """Test creating a valid SearchResult."""
        result = SearchResult(
            filepath="src/test.py",
            snippet="def test(): pass",
            score=0.85,
            line_numbers=(1, 10),
            metadata={"language": "python"}
        )
        assert result.filepath == "src/test.py"
        assert result.score == 0.85
        assert result.line_numbers == (1, 10)
        assert result.metadata["language"] == "python"

    def test_search_result_score_validation(self):
        """Test score validation (must be between 0 and 1)."""
        with pytest.raises(ValueError):
            SearchResult(
                filepath="src/test.py",
                snippet="def test(): pass",
                score=1.5,  # Invalid: > 1
                line_numbers=(1, 10)
            )

        with pytest.raises(ValueError):
            SearchResult(
                filepath="src/test.py",
                snippet="def test(): pass",
                score=-0.1,  # Invalid: < 0
                line_numbers=(1, 10)
            )

    def test_search_result_default_metadata(self):
        """Test default metadata is empty dict."""
        result = SearchResult(
            filepath="src/test.py",
            snippet="def test(): pass",
            score=0.85,
            line_numbers=(1, 10)
        )
        assert result.metadata == {}


class TestSemanticSearchParams:
    """Test SemanticSearchParams validation."""

    def test_valid_params(self):
        """Test valid search parameters."""
        params = SemanticSearchParams(
            query="authentication middleware",
            top_k=5,
            filters={"path_filter": "src/auth/*", "language": "python"}
        )
        assert params.query == "authentication middleware"
        assert params.top_k == 5
        assert params.filters["path_filter"] == "src/auth/*"

    def test_default_top_k(self):
        """Test default top_k value."""
        params = SemanticSearchParams(query="test")
        assert params.top_k == 10

    def test_query_validation(self):
        """Test query length validation."""
        with pytest.raises(ValueError):
            SemanticSearchParams(query="")  # Too short

        with pytest.raises(ValueError):
            SemanticSearchParams(query="x" * 1001)  # Too long

    def test_top_k_validation(self):
        """Test top_k range validation."""
        with pytest.raises(ValueError):
            SemanticSearchParams(query="test", top_k=0)  # Too small

        with pytest.raises(ValueError):
            SemanticSearchParams(query="test", top_k=101)  # Too large

    def test_filter_validation(self):
        """Test filter validation."""
        # Invalid path_filter type
        with pytest.raises(ValueError, match="path_filter must be a string"):
            SemanticSearchParams(
                query="test",
                filters={"path_filter": 123}
            )

        # Invalid language type
        with pytest.raises(ValueError, match="language must be a string"):
            SemanticSearchParams(
                query="test",
                filters={"language": ["python"]}
            )

        # Invalid min_score
        with pytest.raises(ValueError, match="min_score must be a number between 0 and 1"):
            SemanticSearchParams(
                query="test",
                filters={"min_score": 1.5}
            )


class TestReindexParams:
    """Test ReindexParams validation."""

    def test_valid_params(self):
        """Test valid reindex parameters."""
        params = ReindexParams(force=True, path=".")
        assert params.force is True
        assert params.path == "."

    def test_default_force(self):
        """Test default force value."""
        params = ReindexParams(path=".")
        assert params.force is False

    def test_path_validation_nonexistent(self, tmp_path):
        """Test path validation for nonexistent path."""
        nonexistent = tmp_path / "does_not_exist"
        with pytest.raises(ValueError, match="Path does not exist"):
            ReindexParams(path=str(nonexistent))


class TestStatusResource:
    """Test StatusResource model."""

    def test_valid_status_resource(self):
        """Test creating a valid StatusResource."""
        status = StatusResource(
            status="indexing",
            progress_percentage=45.5,
            current_file="src/main.py",
            vector_store_health="ok",
            indexed_files_count=150,
            total_chunks_count=1250
        )
        assert status.status == "indexing"
        assert status.progress_percentage == 45.5
        assert status.current_file == "src/main.py"

    def test_progress_validation(self):
        """Test progress percentage validation."""
        with pytest.raises(ValueError):
            StatusResource(
                status="indexing",
                progress_percentage=-1.0,  # Invalid
                vector_store_health="ok",
                indexed_files_count=0,
                total_chunks_count=0
            )

        with pytest.raises(ValueError):
            StatusResource(
                status="indexing",
                progress_percentage=101.0,  # Invalid
                vector_store_health="ok",
                indexed_files_count=0,
                total_chunks_count=0
            )


# ============================================================================
# Semantic Search Tool Tests
# ============================================================================

@pytest.mark.asyncio
class TestSemanticSearchTool:
    """Test semantic_search tool handler."""

    async def test_successful_search(self, initialized_tools):
        """Test successful semantic search."""
        arguments = {
            "query": "authentication middleware",
            "top_k": 5,
            "filters": {"path_filter": "src/auth/*"}
        }

        result = await handle_semantic_search(arguments)

        assert len(result) == 1
        assert isinstance(result[0], TextContent)
        assert "def authenticate" in result[0].text
        assert "0.92" in result[0].text

    async def test_search_with_min_score_filter(self, initialized_tools):
        """Test search with min_score filter."""
        from semantic_search.server.tools import _storage

        # Setup: Create results with different scores
        _storage.search = AsyncMock(return_value=[
            VectorSearchResult(
                id="test1.py:1-10",
                content="low score result",
                score=0.5,
                metadata={"file_path": "test1.py", "start_line": 1, "end_line": 10}
            ),
            VectorSearchResult(
                id="test2.py:1-10",
                content="high score result",
                score=0.9,
                metadata={"file_path": "test2.py", "start_line": 1, "end_line": 10}
            ),
        ])

        arguments = {
            "query": "test query",
            "filters": {"min_score": 0.7}
        }

        result = await handle_semantic_search(arguments)

        # Should only include high score result
        assert "high score result" in result[0].text
        assert "low score result" not in result[0].text

    async def test_search_no_results(self, initialized_tools):
        """Test search with no matching results."""
        from semantic_search.server.tools import _storage

        _storage.search = AsyncMock(return_value=[])

        arguments = {"query": "nonexistent query"}

        result = await handle_semantic_search(arguments)

        assert len(result) == 1
        assert result[0].text == "No results found."

    async def test_search_invalid_parameters(self, initialized_tools):
        """Test search with invalid parameters."""
        arguments = {
            "query": "",  # Invalid: empty query
        }

        with pytest.raises(ValueError, match="Invalid search parameters"):
            await handle_semantic_search(arguments)

    async def test_search_not_initialized(self):
        """Test search when tools not initialized."""
        # Reset global state
        from semantic_search.server.tools import _embeddings, _storage
        _embeddings = None
        _storage = None

        arguments = {"query": "test query"}

        with pytest.raises(RuntimeError, match="Tool handlers not initialized"):
            await handle_semantic_search(arguments)


# ============================================================================
# Reindex Codebase Tool Tests
# ============================================================================

@pytest.mark.asyncio
class TestReindexCodebaseTool:
    """Test reindex_codebase tool handler."""

    async def test_successful_reindex(self, initialized_tools, tmp_path):
        """Test successful reindexing."""
        arguments = {
            "force": False,
            "path": str(tmp_path)
        }

        result = await handle_reindex_codebase(arguments)

        assert len(result) == 1
        assert isinstance(result[0], TextContent)
        assert "indexing" in result[0].text.lower()
        assert str(tmp_path) in result[0].text

    async def test_force_reindex(self, initialized_tools, tmp_path):
        """Test forced full reindex."""
        arguments = {
            "force": True,
            "path": str(tmp_path)
        }

        result = await handle_reindex_codebase(arguments)

        # Verify pipeline was called with force=True
        from semantic_search.server.tools import _pipeline
        _pipeline.index_repository.assert_called_once_with(force_reindex=True)

    async def test_reindex_invalid_path(self, initialized_tools):
        """Test reindex with invalid path."""
        arguments = {
            "path": "/nonexistent/path"
        }

        with pytest.raises(ValueError, match="Path does not exist"):
            await handle_reindex_codebase(arguments)

    async def test_reindex_already_indexing(self, initialized_tools, tmp_path):
        """Test reindex when already indexing."""
        from semantic_search.server.tools import _indexing_state

        # Set state to indexing
        _indexing_state["status"] = "indexing"

        arguments = {"path": str(tmp_path)}

        with pytest.raises(RuntimeError, match="Indexing already in progress"):
            await handle_reindex_codebase(arguments)

    async def test_reindex_not_initialized(self):
        """Test reindex when tools not initialized."""
        from semantic_search.server.tools import _pipeline
        _pipeline = None

        arguments = {"path": "."}

        with pytest.raises(RuntimeError, match="Tool handlers not initialized"):
            await handle_reindex_codebase(arguments)

    async def test_background_indexing_execution(self, initialized_tools, tmp_path):
        """Test that indexing runs in background."""
        arguments = {
            "force": False,
            "path": str(tmp_path)
        }

        # Call reindex (should return immediately)
        result = await handle_reindex_codebase(arguments)

        # Should return immediately with status
        assert "indexing started" in result[0].text.lower()

        # Give background task time to complete
        await asyncio.sleep(0.1)

        # Check state was updated
        from semantic_search.server.tools import _indexing_state
        assert _indexing_state["status"] in ["ready", "indexing"]


# ============================================================================
# Indexing Status Resource Tests
# ============================================================================

@pytest.mark.asyncio
class TestIndexingStatusResource:
    """Test indexing_status resource handler."""

    async def test_get_status_ready(self, initialized_tools):
        """Test getting status when ready."""
        from semantic_search.server.tools import _indexing_state
        _indexing_state["status"] = "ready"
        _indexing_state["progress"] = 100.0

        status_json = await handle_indexing_status()

        assert '"status": "ready"' in status_json
        assert '"progress_percentage": 100.0' in status_json
        assert '"total_chunks_count": 1250' in status_json

    async def test_get_status_indexing(self, initialized_tools):
        """Test getting status during indexing."""
        from semantic_search.server.tools import _indexing_state
        _indexing_state["status"] = "indexing"
        _indexing_state["progress"] = 45.5
        _indexing_state["current_file"] = "src/main.py"

        status_json = await handle_indexing_status()

        assert '"status": "indexing"' in status_json
        assert '"progress_percentage": 45.5' in status_json
        assert '"current_file": "src/main.py"' in status_json

    async def test_get_status_degraded(self, initialized_tools):
        """Test getting status with degraded health (no chunks)."""
        from semantic_search.server.tools import _storage
        _storage.count = AsyncMock(return_value=0)

        from semantic_search.server.tools import _indexing_state
        _indexing_state["status"] = "ready"

        status_json = await handle_indexing_status()

        assert '"vector_store_health": "degraded"' in status_json

    async def test_get_status_error(self, initialized_tools):
        """Test getting status after error."""
        from semantic_search.server.tools import _storage
        # Simulate error by raising exception
        _storage.count = AsyncMock(side_effect=Exception("Database error"))

        status_json = await handle_indexing_status()

        assert '"status": "error"' in status_json
        assert '"vector_store_health": "error"' in status_json

    async def test_get_status_not_initialized(self):
        """Test getting status when tools not initialized."""
        from semantic_search.server.tools import _storage, _pipeline
        _storage = None
        _pipeline = None

        with pytest.raises(RuntimeError, match="Tool handlers not initialized"):
            await handle_indexing_status()


# ============================================================================
# Integration Tests
# ============================================================================

@pytest.mark.asyncio
class TestMCPToolsIntegration:
    """Integration tests for MCP tools workflow."""

    async def test_full_search_workflow(self, initialized_tools):
        """Test complete semantic search workflow."""
        # Step 1: Search for code
        search_args = {
            "query": "authentication implementation",
            "top_k": 10,
            "filters": {"language": "python"}
        }

        search_results = await handle_semantic_search(search_args)

        # Verify results
        assert len(search_results) == 1
        assert "authenticate" in search_results[0].text.lower()

        # Step 2: Check indexing status
        status_json = await handle_indexing_status()
        assert "ready" in status_json or "indexing" in status_json

    async def test_reindex_and_search_workflow(
        self, initialized_tools, tmp_path
    ):
        """Test reindexing followed by search."""
        # Step 1: Trigger reindex
        reindex_args = {
            "force": True,
            "path": str(tmp_path)
        }

        reindex_result = await handle_reindex_codebase(reindex_args)
        assert "indexing started" in reindex_result[0].text.lower()

        # Step 2: Wait for background indexing
        await asyncio.sleep(0.1)

        # Step 3: Check status
        status_json = await handle_indexing_status()
        # Status should be ready, indexing, or error
        assert '"status"' in status_json

    async def test_search_with_multiple_filters(self, initialized_tools):
        """Test search with multiple filters applied."""
        from semantic_search.server.tools import _storage

        # Create varied results
        _storage.search = AsyncMock(return_value=[
            VectorSearchResult(
                id="src/auth/auth.py:1-20",
                content="python auth code",
                score=0.95,
                metadata={
                    "file_path": "src/auth/auth.py",
                    "start_line": 1,
                    "end_line": 20,
                    "language": "python"
                }
            ),
            VectorSearchResult(
                id="src/auth/jwt.js:1-20",
                content="javascript auth code",
                score=0.85,
                metadata={
                    "file_path": "src/auth/jwt.js",
                    "start_line": 1,
                    "end_line": 20,
                    "language": "javascript"
                }
            ),
        ])

        arguments = {
            "query": "authentication",
            "filters": {
                "language": "python",
                "min_score": 0.9
            }
        }

        result = await handle_semantic_search(arguments)

        # Should only include Python result with high score
        assert "python auth code" in result[0].text
        assert "javascript auth code" not in result[0].text

    async def test_error_recovery_workflow(self, initialized_tools, tmp_path):
        """Test error recovery during indexing."""
        from semantic_search.server.tools import _pipeline, _indexing_state

        # Simulate indexing error
        _pipeline.index_repository = AsyncMock(
            side_effect=Exception("Simulated indexing failure")
        )

        # Trigger reindex
        reindex_args = {"path": str(tmp_path)}
        await handle_reindex_codebase(reindex_args)

        # Wait for background task
        await asyncio.sleep(0.1)

        # Check error state
        assert _indexing_state["status"] == "error"
        assert _indexing_state["error"] is not None

        # Verify status reflects error
        status_json = await handle_indexing_status()
        assert '"status": "error"' in status_json or "error" in status_json.lower()


# ============================================================================
# Edge Cases and Error Handling
# ============================================================================

@pytest.mark.asyncio
class TestEdgeCases:
    """Test edge cases and error scenarios."""

    async def test_empty_query_string(self, initialized_tools):
        """Test search with empty query."""
        with pytest.raises(ValueError):
            await handle_semantic_search({"query": ""})

    async def test_very_long_query(self, initialized_tools):
        """Test search with very long query."""
        long_query = "test " * 500  # 2500+ characters
        with pytest.raises(ValueError):
            await handle_semantic_search({"query": long_query})

    async def test_top_k_boundary_values(self, initialized_tools):
        """Test top_k at boundary values."""
        # Minimum valid value
        result = await handle_semantic_search({"query": "test", "top_k": 1})
        assert result is not None

        # Maximum valid value
        result = await handle_semantic_search({"query": "test", "top_k": 100})
        assert result is not None

    async def test_concurrent_reindex_attempts(self, initialized_tools, tmp_path):
        """Test handling of concurrent reindex attempts."""
        from semantic_search.server.tools import _indexing_state

        # Start first reindex
        _indexing_state["status"] = "indexing"

        # Attempt second reindex
        with pytest.raises(RuntimeError, match="Indexing already in progress"):
            await handle_reindex_codebase({"path": str(tmp_path)})

    async def test_special_characters_in_query(self, initialized_tools):
        """Test search with special characters in query."""
        arguments = {
            "query": "authentication with @#$ special chars",
            "top_k": 5
        }

        result = await handle_semantic_search(arguments)
        assert result is not None

    async def test_unicode_in_query(self, initialized_tools):
        """Test search with Unicode characters."""
        arguments = {
            "query": "authentication 日本語 العربية",
            "top_k": 5
        }

        result = await handle_semantic_search(arguments)
        assert result is not None


# ============================================================================
# Performance Tests
# ============================================================================

@pytest.mark.asyncio
class TestPerformance:
    """Performance-related tests."""

    async def test_search_response_time(self, initialized_tools):
        """Test search response time is acceptable."""
        import time

        arguments = {
            "query": "authentication middleware",
            "top_k": 10
        }

        start = time.time()
        result = await handle_semantic_search(arguments)
        duration = time.time() - start

        # Should complete in reasonable time (< 1 second for mock)
        assert duration < 1.0
        assert result is not None

    async def test_status_response_time(self, initialized_tools):
        """Test status check response time."""
        import time

        start = time.time()
        status = await handle_indexing_status()
        duration = time.time() - start

        # Status check should be fast (< 100ms)
        assert duration < 0.1
        assert status is not None
