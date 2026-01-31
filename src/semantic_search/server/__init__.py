"""
Server initialization and configuration for the Semantic Codebase Search MCP server.

This module handles the creation and configuration of the MCP server instance,
including tool and resource registration.
"""

import logging
from typing import Any

from mcp.server import Server
from mcp.types import Tool, Resource

from .tools import (
    get_indexing_status,
    get_reindex_codebase,
    get_semantic_search,
)

logger = logging.getLogger("semantic-code-search")


def create_server() -> Server:
    """
    Create and configure the MCP server instance.

    Returns:
        Server: Configured MCP server with tools and resources registered.

    Example:
        >>> server = create_server()
        >>> # Server can now be run with stdio transport
    """
    # Create server instance with metadata
    server = Server("semantic-code-search")

    # Register tools
    @server.list_tools()
    async def list_tools() -> list[Tool]:
        """
        List all available tools.

        Returns:
            List of available MCP tools.
        """
        return [
            get_semantic_search(),
            get_reindex_codebase(),
        ]

    # Register tool handlers
    @server.call_tool()
    async def call_tool(name: str, arguments: dict[str, Any]) -> list[Any]:
        """
        Handle tool calls.

        Args:
            name: The name of the tool to call.
            arguments: The arguments to pass to the tool.

        Returns:
            The result of the tool execution.

        Raises:
            ValueError: If the tool name is unknown.
        """
        if name == "semantic_search":
            return await handle_semantic_search(arguments)
        elif name == "reindex_codebase":
            return await handle_reindex_codebase(arguments)
        else:
            raise ValueError(f"Unknown tool: {name}")

    # Register resources
    @server.list_resources()
    async def list_resources() -> list[Any]:
        """
        List all available resources.

        Returns:
            List of available MCP resources.
        """
        return [
            get_indexing_status(),
        ]

    # Register resource handlers
    @server.read_resource()
    async def read_resource(uri: str) -> str:
        """
        Handle resource reads.

        Args:
            uri: The URI of the resource to read.

        Returns:
            The resource content.

        Raises:
            ValueError: If the resource URI is unknown.
        """
        if uri == "indexing://status":
            return await handle_indexing_status()
        else:
            raise ValueError(f"Unknown resource: {uri}")

    logger.info("Server configured with tools and resources")
    return server


# Import tool handlers after function definitions to avoid circular imports
from .tools import (
    handle_indexing_status,
    handle_reindex_codebase,
    handle_semantic_search,
)
