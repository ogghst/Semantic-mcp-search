"""
Main entry point for the Semantic Codebase Search MCP Server.

This module initializes and runs the MCP server using stdio transport.
"""

import asyncio
import logging
import signal
import sys
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    Resource,
    Tool,
)

from .server import create_server

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stderr),
    ],
)
logger = logging.getLogger("semantic-code-search")


class GracefulShutdown:
    """Handle graceful shutdown of the MCP server."""

    def __init__(self):
        self.shutdown = False
        self.server: Server | None = None

    def signal_handler(self, signum: int, frame: Any) -> None:
        """Handle shutdown signals."""
        logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self.shutdown = True


async def main() -> None:
    """
    Main entry point for the MCP server.

    Initializes the server with stdio transport and handles graceful shutdown.
    """
    shutdown_handler = GracefulShutdown()

    # Setup signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, shutdown_handler.signal_handler)
    signal.signal(signal.SIGTERM, shutdown_handler.signal_handler)

    # Create the MCP server instance
    server = create_server()
    shutdown_handler.server = server

    logger.info("Starting Semantic Codebase Search MCP server")
    logger.info(f"Server name: {server.name}")
    logger.info(f"Server version: 0.1.0")
    logger.info("Transport: stdio")

    # Create stdio transport
    async with stdio_server() as (read_stream, write_stream):
        logger.info("stdio transport established")

        # Run the server
        try:
            await server.run(
                read_stream,
                write_stream,
                server.create_initialization_options(),
            )
        except Exception as e:
            logger.error(f"Server error: {e}", exc_info=True)
            raise
        finally:
            logger.info("Server shutdown complete")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Server interrupted by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)
