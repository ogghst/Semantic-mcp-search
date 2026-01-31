"""
CLI Commands

Command-line interface for the Semantic Search MCP server.
"""

import asyncio
import sys
from pathlib import Path
from typing import Optional

import click

from .config import Settings
from .orchestrator import SemanticSearchOrchestrator


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """Semantic Search MCP Server - CLI"""
    pass


@cli.command()
@click.option(
    "--config",
    "-c",
    type=click.Path(exists=True),
    help="Path to configuration file"
)
@click.option(
    "--repo",
    "-r",
    type=click.Path(exists=True),
    default=".",
    help="Path to repository to index"
)
@click.option(
    "--verbose",
    "-v",
    is_flag=True,
    help="Enable verbose output"
)
def index(config: Optional[str], repo: str, verbose: bool):
    """
    Index the repository for semantic search.

    Creates embeddings and builds the Merkle tree index for all
    matching files in the repository.
    """
    settings = Settings.load(config)

    # Override repo path
    settings.repository_path = Path(repo).resolve()

    if verbose:
        settings.log_level = "DEBUG"
        settings.debug = True

    async def _index():
        orchestrator = SemanticSearchOrchestrator(settings)
        await orchestrator.initialize()

        click.echo(f"Indexing repository: {settings.repository_path}")
        stats = await orchestrator.index_repository()

        click.echo("Indexing complete!")
        click.echo(f"Files processed: {stats['files_processed']}")
        click.echo(f"Chunks created: {stats['chunks_created']}")
        click.echo(f"Total tokens: {stats['total_tokens']}")
        click.echo(f"Indexing time: {stats['duration_seconds']:.2f}s")

        await orchestrator.shutdown()

    asyncio.run(_index())


@cli.command()
@click.option(
    "--config",
    "-c",
    type=click.Path(exists=True),
    help="Path to configuration file"
)
@click.option(
    "--repo",
    "-r",
    type=click.Path(exists=True),
    default=".",
    help="Path to repository"
)
@click.argument("query")
@click.option(
    "--limit",
    "-n",
    default=10,
    help="Maximum number of results"
)
def search(config: Optional[str], repo: str, query: str, limit: int):
    """
    Search the repository using semantic search.

    QUERY: The search query (natural language or code snippet)
    """
    settings = Settings.load(config)
    settings.repository_path = Path(repo).resolve()

    async def _search():
        orchestrator = SemanticSearchOrchestrator(settings)
        await orchestrator.initialize()

        results = await orchestrator.search(query, limit=limit)

        click.echo(f"\nFound {len(results)} results for: {query}\n")

        for i, result in enumerate(results, 1):
            click.echo(f"{i}. {result['file_path']}:{result['start_line']}-{result['end_line']}")
            click.echo(f"   Score: {result['score']:.4f}")
            click.echo(f"   {result['content'][:100]}...")
            click.echo()

        await orchestrator.shutdown()

    asyncio.run(_search())


@cli.command()
@click.option(
    "--config",
    "-c",
    type=click.Path(exists=True),
    help="Path to configuration file"
)
@click.option(
    "--repo",
    "-r",
    type=click.Path(exists=True),
    default=".",
    help="Path to repository"
)
def watch(config: Optional[str], repo: str):
    """
    Watch the repository for changes and auto-update index.

    Runs a continuous file watcher that detects changes and
    automatically updates the semantic search index.
    """
    settings = Settings.load(config)
    settings.repository_path = Path(repo).resolve()
    settings.indexer.watch_directories = True

    async def _watch():
        orchestrator = SemanticSearchOrchestrator(settings)
        await orchestrator.initialize()

        click.echo(f"Watching repository: {settings.repository_path}")
        click.echo("Press Ctrl+C to stop")

        try:
            await orchestrator.start_watcher()
        except KeyboardInterrupt:
            click.echo("\nStopping watcher...")
        finally:
            await orchestrator.shutdown()

    asyncio.run(_watch())


@cli.command()
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    default="semantic_search_config.json",
    help="Output configuration file path"
)
def init(output: str):
    """
    Initialize a new configuration file.

    Creates a default configuration file that can be customized
    for your specific needs.
    """
    settings = Settings()
    settings.save(output)

    click.echo(f"Created configuration file: {output}")
    click.echo("\nEdit this file to customize:")
    click.echo("  - Repository path")
    click.echo("  - Embedding provider and model")
    click.echo("  - File inclusion/exclusion patterns")
    click.echo("  - Chunking parameters")
    click.echo("\nThen run: semantic-search index -c <config>")


@cli.command()
@click.option(
    "--config",
    "-c",
    type=click.Path(exists=True),
    help="Path to configuration file"
)
@click.option(
    "--repo",
    "-r",
    type=click.Path(exists=True),
    default=".",
    help="Path to repository"
)
def status(config: Optional[str], repo: str):
    """
    Show the status of the semantic search index.

    Displays information about the indexed repository including
    file counts, chunk statistics, and Merkle tree state.
    """
    settings = Settings.load(config)
    settings.repository_path = Path(repo).resolve()

    async def _status():
        orchestrator = SemanticSearchOrchestrator(settings)
        await orchestrator.initialize()

        index_status = await orchestrator.get_index_status()

        click.echo(f"Repository: {index_status['repository_path']}")
        click.echo(f"Index version: {index_status['merkle_root'][:16]}...")
        click.echo(f"Files indexed: {index_status['files_count']}")
        click.echo(f"Total chunks: {index_status['chunks_count']}")
        click.echo(f"Last updated: {index_status['last_updated']}")

        await orchestrator.shutdown()

    asyncio.run(_status())


if __name__ == "__main__":
    cli()
