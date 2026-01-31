"""
Example: Integrating monitoring into the semantic search server.

This demonstrates how to use the monitoring system in a real application.
"""

import asyncio
from pathlib import Path
from typing import List

from semantic_search.monitoring import (
    get_logger,
    LoggerContext,
    get_metrics_collector,
    get_health_checker,
    profile_function,
)
from semantic_search.monitoring.health import DatabaseHealthCheck, ComponentHealthCheck
from semantic_search.monitoring.endpoints import router


# Initialize monitoring components
logger = get_logger("semantic_search", component="server")
metrics = get_metrics_collector()
health_checker = get_health_checker()


class IndexingService:
    """Example indexing service with monitoring."""

    def __init__(self):
        self.logger = get_logger("indexing_service", component="indexer")
        self.metrics = get_metrics_collector()

    @profile_function()
    async def index_file(self, file_path: Path) -> dict:
        """Index a single file with monitoring."""

        with LoggerContext(
            self.logger,
            component="indexer",
            operation="index_file",
            enable_profiling=True,
        ):
            # Track indexing operation
            with self.metrics.histogram("indexing_duration_seconds").time(
                labels={"operation": "file"}
            ):
                try:
                    # Simulate indexing
                    await asyncio.sleep(0.1)

                    # Update metrics
                    self.metrics.gauge("files_indexed").inc(
                        labels={"language": file_path.suffix[1:]}
                    )

                    self.logger.info(
                        "File indexed successfully",
                        file_path=str(file_path),
                        operation="index_file",
                    )

                    return {"status": "success", "file": str(file_path)}

                except Exception as e:
                    # Track error
                    self.metrics.counter("errors_total").inc(
                        labels={
                            "component": "indexer",
                            "operation": "index_file",
                            "error_type": type(e).__name__,
                        }
                    )

                    self.logger.error(
                        "Failed to index file",
                        file_path=str(file_path),
                        error=str(e),
                    )
                    raise

    async def index_batch(self, files: List[Path]) -> dict:
        """Index multiple files."""

        with LoggerContext(
            self.logger,
            component="indexer",
            operation="batch_index",
        ):
            results = []

            for file_path in files:
                try:
                    result = await self.index_file(file_path)
                    results.append(result)
                except Exception:
                    # Continue with next file
                    pass

            return {
                "total": len(files),
                "successful": len(results),
                "failed": len(files) - len(results),
            }


class SearchService:
    """Example search service with monitoring."""

    def __init__(self):
        self.logger = get_logger("search_service", component="search")
        self.metrics = get_metrics_collector()

    @profile_function()
    async def semantic_search(self, query: str, limit: int = 10) -> List[dict]:
        """Perform semantic search with monitoring."""

        with LoggerContext(
            self.logger,
            component="search",
            operation="semantic_search",
        ):
            # Track request
            self.metrics.counter("requests_total").inc(
                labels={"endpoint": "search", "method": "POST"}
            )

            with self.metrics.histogram("search_duration_seconds").time(
                labels={"query_type": "semantic"}
            ):
                try:
                    # Simulate search
                    await asyncio.sleep(0.05)

                    results = [
                        {"file": "test.py", "score": 0.95, "snippet": "def hello():"},
                        {"file": "main.py", "score": 0.87, "snippet": "class App:"},
                    ]

                    self.logger.info(
                        "Search completed",
                        query=query,
                        results_count=len(results),
                        operation="semantic_search",
                    )

                    return results[:limit]

                except Exception as e:
                    # Track error
                    self.metrics.counter("errors_total").inc(
                        labels={
                            "component": "search",
                            "operation": "semantic_search",
                            "error_type": type(e).__name__,
                        }
                    )

                    self.logger.error(
                        "Search failed",
                        query=query,
                        error=str(e),
                    )
                    raise


async def setup_health_checks():
    """Setup custom health checks."""

    # Example: Check ChromaDB connection
    async def check_chromadb():
        try:
            # Simulate ChromaDB health check
            await asyncio.sleep(0.01)
            return True
        except Exception:
            return False

    health_checker.register(
        DatabaseHealthCheck("chromadb", check_chromadb)
    )

    # Example: Check embeddings service
    async def check_embeddings():
        try:
            # Simulate embeddings service check
            await asyncio.sleep(0.01)
            return True
        except Exception:
            return False

    health_checker.register(
        ComponentHealthCheck(
            "embeddings_service",
            check_embeddings,
            "Embeddings service availability"
        )
    )

    logger.info("Health checks registered")


async def main():
    """Example main function demonstrating monitoring."""

    # Setup health checks
    await setup_health_checks()

    # Initialize services
    indexer = IndexingService()
    searcher = SearchService()

    # Example: Index some files
    files = [
        Path("test1.py"),
        Path("test2.py"),
        Path("test3.py"),
    ]

    logger.info("Starting batch indexing", file_count=len(files))

    indexing_result = await indexer.index_batch(files)
    logger.info("Batch indexing completed", **indexing_result)

    # Example: Perform search
    results = await searcher.semantic_search("authentication", limit=5)
    logger.info(f"Search returned {len(results)} results")

    # Check system health
    health_status = await health_checker.check_readiness()
    logger.info("Health check completed", status=health_status["status"])

    # Display metrics summary
    metrics_summary = metrics.get_metric_summary()
    logger.info("Current metrics", metrics=metrics_summary)

    # Export Prometheus metrics
    prometheus_metrics = metrics.export_prometheus()
    print("\n=== Prometheus Metrics ===")
    print(prometheus_metrics)


# FastAPI integration example
"""
from fastapi import FastAPI
from semantic_search.monitoring.endpoints import router

app = FastAPI(title="Semantic Search MCP Server")

# Add monitoring endpoints
app.include_router(router)

@app.post("/search")
async def search_endpoint(query: str, limit: int = 10):
    searcher = SearchService()
    return await searcher.semantic_search(query, limit)


@app.middleware("http")
async def monitoring_middleware(request, call_next):
    metrics = get_metrics_collector()

    # Track request
    metrics.counter("requests_total").inc(
        labels={"endpoint": request.url.path, "method": request.method}
    )

    # Track duration
    with metrics.histogram("request_duration_seconds").time(
        labels={"endpoint": request.url.path, "method": request.method}
    ):
        response = await call_next(request)

        # Track errors
        if response.status_code >= 400:
            metrics.counter("errors_total").inc(
                labels={
                    "component": "api",
                    "operation": request.url.path,
                    "error_type": str(response.status_code)
                }
            )

        return response
"""


if __name__ == "__main__":
    # Run example
    asyncio.run(main())
