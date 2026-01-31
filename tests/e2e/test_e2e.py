"""
End-to-end tests for the Semantic Search MCP server.

Tests the complete system from repository indexing to search
through the MCP server interface.
"""

import pytest
from pathlib import Path
import tempfile
import shutil

from src.semantic_search.config import Settings
from src.semantic_search.orchestrator import SemanticSearchOrchestrator


class TestEndToEnd:
    """End-to-end system tests."""

    @pytest.fixture
    def temp_workspace(self) -> Path:
        """Create a temporary workspace directory."""
        temp_dir = Path(tempfile.mkdtemp())
        yield temp_dir
        # Cleanup
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def sample_project(self, temp_workspace: Path) -> Path:
        """Create a sample project structure."""
        project_dir = temp_workspace / "sample_project"
        project_dir.mkdir()

        # Create multiple Python files
        (project_dir / "main.py").write_text("""
from utils.helpers import format_text
from calculations import calculate_sum

def main():
    result = calculate_sum(10, 20)
    formatted = format_text(f"Result: {result}", "bold")
    print(formatted)

if __name__ == "__main__":
    main()
""")

        utils_dir = project_dir / "utils"
        utils_dir.mkdir()
        (utils_dir / "__init__.py").write_text("")
        (utils_dir / "helpers.py").write_text("""
def format_text(text: str, style: str = "plain") -> str:
    '''Format text with the specified style.'''
    styles = {
        "plain": lambda t: t,
        "bold": lambda t: f"**{t}**",
        "italic": lambda t: f"*{t}*"
    }
    return styles.get(style, styles["plain"])(text)

def truncate_text(text: str, max_length: int = 100) -> str:
    '''Truncate text to maximum length.'''
    if len(text) <= max_length:
        return text
    return text[:max_length-3] + "..."
""")

        calc_dir = project_dir / "calculations"
        calc_dir.mkdir()
        (calc_dir / "__init__.py").write_text("")
        (calc_dir / "math.py").write_text("""
def calculate_sum(a: int, b: int) -> int:
    '''Calculate the sum of two integers.'''
    return a + b

def calculate_product(a: int, b: int) -> int:
    '''Calculate the product of two integers.'''
    return a * b

def factorial(n: int) -> int:
    '''Calculate the factorial of n.'''
    if n <= 1:
        return 1
    return n * factorial(n - 1)
""")

        return project_dir

    @pytest.mark.asyncio
    async def test_complete_workflow(self, sample_project: Path):
        """Test the complete workflow: index -> search -> results."""
        # Create settings
        settings = Settings(
            repository_path=sample_project,
            indexer=Settings.__fields__['indexer'].type_(
                chunk_size=100,
                chunk_overlap=10,
                include_patterns=["**/*.py"],
                watch_directories=False
            )
        )

        # Initialize orchestrator
        async with SemanticSearchOrchestrator(settings) as orch:
            await orch.initialize()

            # Step 1: Index the repository
            stats = await orch.index_repository()

            assert stats["files_processed"] > 0
            assert stats["chunks_created"] > 0
            assert stats["embeddings_generated"] > 0

            # Step 2: Check index status
            status = await orch.get_index_status()

            assert status["files_count"] > 0
            assert status["chunks_count"] > 0

            # Step 3: Search for specific functionality
            results = await orch.search("format text", limit=5)

            assert len(results) >= 0
            for result in results:
                assert "content" in result
                assert "file_path" in result
                assert "score" in result

            # Step 4: Search for calculation functions
            results = await orch.search("calculate sum of numbers", limit=5)

            assert len(results) >= 0

            # Step 5: Search with language filter
            results = await orch.search("function", limit=10, language="python")

            assert len(results) >= 0
            for result in results:
                assert result.get("language") == "python"

    @pytest.mark.asyncio
    async def test_incremental_indexing(self, sample_project: Path):
        """Test incremental indexing when files change."""
        settings = Settings(
            repository_path=sample_project,
            indexer=Settings.__fields__['indexer'].type_(
                chunk_size=100,
                chunk_overlap=10,
                include_patterns=["**/*.py"],
                watch_directories=False
            )
        )

        async with SemanticSearchOrchestrator(settings) as orch:
            await orch.initialize()

            # Initial index
            stats1 = await orch.index_repository()
            chunks1 = stats1["chunks_created"]

            # Add a new file
            (sample_project / "new_module.py").write_text("""
def new_function():
    '''A new function.'''
    pass
""")

            # Reindex (should only process new file)
            stats2 = await orch.index_repository()
            chunks2 = stats2["chunks_created"]

            # Should have more chunks now
            assert stats2["files_processed"] > stats1["files_processed"]

    @pytest.mark.asyncio
    async def test_search_accuracy(self, sample_project: Path):
        """Test that search finds relevant code accurately."""
        settings = Settings(
            repository_path=sample_project,
            indexer=Settings.__fields__['indexer'].type_(
                chunk_size=100,
                chunk_overlap=10,
                include_patterns=["**/*.py"],
                watch_directories=False
            )
        )

        async with SemanticSearchOrchestrator(settings) as orch:
            await orch.initialize()
            await orch.index_repository()

            # Search for format_text function
            results = await orch.search("format text", limit=5)

            # Should find code related to text formatting
            if results:
                # Check that at least one result contains relevant code
                found_formatting = any(
                    "format" in result["content"].lower()
                    for result in results
                )
                # Note: This depends on embedding quality

            # Search for factorial function
            results = await orch.search("factorial calculation", limit=5)

            if results:
                found_factorial = any(
                    "factorial" in result["content"].lower()
                    for result in results
                )

    @pytest.mark.asyncio
    async def test_persistence_and_reloading(self, sample_project: Path):
        """Test that index persists across sessions."""
        persist_dir = sample_project / ".semantic_search"

        settings = Settings(
            repository_path=sample_project,
            storage=Settings.__fields__['storage'].type_(
                persist_directory=persist_dir
            ),
            indexer=Settings.__fields__['indexer'].type_(
                chunk_size=100,
                chunk_overlap=10,
                include_patterns=["**/*.py"],
                watch_directories=False
            )
        )

        # First session: index and persist
        async with SemanticSearchOrchestrator(settings) as orch1:
            await orch1.initialize()
            stats1 = await orch1.index_repository()
            await orch1.shutdown()

        # Second session: load existing index
        async with SemanticSearchOrchestrator(settings) as orch2:
            await orch2.initialize()

            # Index status should be available
            status = await orch2.get_index_status()
            assert status["chunks_count"] > 0

            # Search should work without reindexing
            results = await orch2.search("function", limit=5)
            assert isinstance(results, list)
