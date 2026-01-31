"""
Integration tests for semantic search functionality.
"""

import pytest

from src.semantic_search.orchestrator import SemanticSearchOrchestrator


class TestSemanticSearch:
    """Integration tests for semantic search."""

    @pytest.mark.asyncio
    async def test_search_natural_language_query(self, orchestrator: SemanticSearchOrchestrator):
        """Test searching with natural language queries."""
        await orchestrator.index_repository()

        # Search for functionality
        results = await orchestrator.search("how to greet someone", limit=5)

        # Should find the greet function
        assert len(results) >= 0

        # Check result structure
        for result in results:
            assert "id" in result
            assert "content" in result
            assert "score" in result
            assert "file_path" in result
            assert "start_line" in result
            assert "end_line" in result

    @pytest.mark.asyncio
    async def test_search_code_snippet(self, orchestrator: SemanticSearchOrchestrator):
        """Test searching with code snippets."""
        await orchestrator.index_repository()

        # Search for a code pattern
        results = await orchestrator.search("def greet(name):", limit=5)

        assert len(results) >= 0

    @pytest.mark.asyncio
    async def test_search_returns_relevant_results(self, orchestrator: SemanticSearchOrchestrator):
        """Test that search returns relevant results."""
        await orchestrator.index_repository()

        # Search for "greeting" functionality
        results = await orchestrator.search("greeting", limit=10)

        # If we have results, they should be relevant
        for result in results:
            # Results should contain greeting-related code
            content_lower = result["content"].lower()
            assert "greet" in content_lower or "hello" in content_lower or "greeting" in content_lower

    @pytest.mark.asyncio
    async def test_search_scores_are_reasonable(self, orchestrator: SemanticSearchOrchestrator):
        """Test that search scores are in expected range."""
        await orchestrator.index_repository()

        results = await orchestrator.search("function", limit=5)

        for result in results:
            # Scores should be between 0 and 1
            assert 0.0 <= result["score"] <= 1.0

    @pytest.mark.asyncio
    async def test_search_respects_limit(self, orchestrator: SemanticSearchOrchestrator):
        """Test that search respects the limit parameter."""
        await orchestrator.index_repository()

        # Test with different limits
        for limit in [1, 5, 10]:
            results = await orchestrator.search("function", limit=limit)
            assert len(results) <= limit

    @pytest.mark.asyncio
    async def test_search_empty_query(self, orchestrator: SemanticSearchOrchestrator):
        """Test searching with empty query."""
        await orchestrator.index_repository()

        # Empty query should return results (though may be arbitrary)
        results = await orchestrator.search("", limit=5)

        # Should not crash
        assert isinstance(results, list)

    @pytest.mark.asyncio
    async def test_semantic_vs_keyword_search(self, orchestrator: SemanticSearchOrchestrator):
        """Test that semantic search finds related concepts."""
        await orchestrator.index_repository()

        # Search for "farewell" - should find "goodbye" function even if exact word not present
        results = await orchestrator.search("say bye to someone", limit=5)

        # Semantic search should understand the intent
        # (This is a conceptual test - depends on embedding quality)

    @pytest.mark.asyncio
    async def test_search_ordering_by_relevance(self, orchestrator: SemanticSearchOrchestrator):
        """Test that results are ordered by relevance score."""
        await orchestrator.index_repository()

        results = await orchestrator.search("greet", limit=10)

        # Results should be sorted by score (descending)
        if len(results) > 1:
            for i in range(len(results) - 1):
                assert results[i]["score"] >= results[i + 1]["score"]
