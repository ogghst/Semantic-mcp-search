#!/usr/bin/env python3
"""
MCP Client Example for Semantic Code Search

This example demonstrates how to use the Semantic Code Search server
as an MCP (Model Context Protocol) server.

Requirements:
    pip install mcp semantic-code-search

Usage:
    # 1. Start the MCP server
    semantic-search

    # 2. In another terminal, run this client
    python examples/mcp_client.py

Or use directly with Claude Desktop:
    Add to claude_desktop_config.json:
    {
      "mcpServers": {
        "semantic-search": {
          "command": "semantic-search",
          "args": ["--codebase-path", "/path/to/your/code"]
        }
      }
    }
"""

import asyncio
import json
from typing import Any

# Note: The MCP SDK is typically used by clients to connect to servers
# This example shows how to interact with the server


async def example_mcp_tools():
    """Example: List and use MCP tools."""

    print("=" * 70)
    print("MCP Server - Available Tools")
    print("=" * 70)

    # The semantic-search MCP server exposes these tools:

    tools = {
        "semantic_search": {
            "description": "Perform semantic search over indexed codebase",
            "parameters": {
                "query": {
                    "type": "string",
                    "description": "Natural language search query",
                    "required": True,
                },
                "top_k": {
                    "type": "integer",
                    "description": "Number of results to return (default: 10)",
                    "required": False,
                },
                "filters": {
                    "type": "object",
                    "description": "Optional metadata filters (e.g., {'language': 'python'})",
                    "required": False,
                },
            },
        },
        "reindex_codebase": {
            "description": "Trigger re-indexing of the codebase",
            "parameters": {
                "path": {
                    "type": "string",
                    "description": "Root path to re-index (default: current workspace)",
                    "required": False,
                },
            },
        },
    }

    print("\nAvailable tools:\n")
    for tool_name, tool_info in tools.items():
        print(f"📦 {tool_name}")
        print(f"   {tool_info['description']}")
        print(f"   Parameters:")
        for param_name, param_info in tool_info["parameters"].items():
            required = " (required)" if param_info.get("required") else ""
            print(f"     - {param_name}: {param_info['type']}{required}")
            if "description" in param_info:
                print(f"       {param_info['description']}")
        print()


async def example_semantic_search_call():
    """Example: Call semantic_search tool."""

    print("=" * 70)
    print("Example: Calling semantic_search Tool")
    print("=" * 70)

    # This is how you would call the semantic_search tool via MCP
    tool_call = {
        "tool": "semantic_search",
        "arguments": {
            "query": "How does authentication work?",
            "top_k": 5,
            "filters": {
                "language": "python",
            },
        },
    }

    print("\nTool call:")
    print(json.dumps(tool_call, indent=2))

    print("\nExpected response structure:")
    response_example = {
        "results": [
            {
                "content": "def authenticate_user(token): ...",
                "file_path": "src/auth.py",
                "start_line": 42,
                "end_line": 55,
                "score": 0.92,
                "metadata": {
                    "language": "python",
                    "node_type": "function_definition",
                    "function_name": "authenticate_user",
                },
                "highlights": [
                    "def authenticate_user(token):",
                    "    '''Authenticate user with JWT token'''",
                    "    if not validate_token(token):",
                ],
            },
            # ... more results
        ],
        "query": "How does authentication work?",
        "total_results": 5,
    }

    print(json.dumps(response_example, indent=2))


async def example_reindex_call():
    """Example: Call reindex_codebase tool."""

    print("\n" + "=" * 70)
    print("Example: Calling reindex_codebase Tool")
    print("=" * 70)

    tool_call = {
        "tool": "reindex_codebase",
        "arguments": {
            "path": "/path/to/codebase",
        },
    }

    print("\nTool call:")
    print(json.dumps(tool_call, indent=2))

    print("\nExpected response structure:")
    response_example = {
        "status": "indexing_started",
        "message": "Indexing job started for /path/to/codebase",
        "job_id": "index-123456",
    }

    print(json.dumps(response_example, indent=2))


async def example_claude_desktop_config():
    """Example: Claude Desktop configuration."""

    print("\n" + "=" * 70)
    print("Claude Desktop Configuration")
    print("=" * 70)

    print("\nTo use semantic-search with Claude Desktop,")
    print("add this to your claude_desktop_config.json:\n")

    config = {
        "mcpServers": {
            "semantic-search": {
                "command": "semantic-search",
                "args": [
                    "--codebase-path", "/absolute/path/to/your/codebase",
                    # Optional: "--config", "/path/to/config.yaml",
                ],
                "env": {
                    # Optional: Override default settings
                    # "EMBEDDING_PROVIDER": "c2llm",
                    # "EMBEDDING_DEVICE": "cuda",
                }
            }
        }
    }

    print(json.dumps(config, indent=2))

    print("\n" + "-" * 70)
    print("Config file locations:")
    print("  macOS:   ~/Library/Application Support/Claude/claude_desktop_config.json")
    print("  Windows: %APPDATA%\\Claude\\claude_desktop_config.json")
    print("  Linux:   ~/.config/Claude/claude_desktop_config.json")


async def example_claude_usage():
    """Example: How to use with Claude."""

    print("\n" + "=" * 70)
    print("Using Semantic Search with Claude")
    print("=" * 70)

    print("\nOnce configured, you can ask Claude:")
    print("\n  • 'Search for how authentication is implemented'")
    print("  • 'Find all database connection code'")
    print("  • 'Show me error handling patterns in the codebase'")
    print("  • 'Where is the API endpoint defined?'")
    print("  • 'Find examples of async functions'")

    print("\nClaude will automatically:")
    print("  1. Convert your question to a semantic search query")
    print("  2. Call the semantic_search tool")
    print("  3. Use the results to answer your question")
    print("  4. Reference specific files and line numbers")


async def example_programmatic_client():
    """Example: Programmatic MCP client (pseudo-code)."""

    print("\n" + "=" * 70)
    print("Programmatic MCP Client (Conceptual)")
    print("=" * 70)

    print("""
# Note: This is conceptual code showing how an MCP client works

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Create server parameters for semantic-search
server_params = StdioServerParameters(
    command="semantic-search",
    args=["--codebase-path", "/path/to/code"],
)

async def main():
    # Connect to server
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            # Initialize session
            await session.initialize()

            # List available tools
            tools = await session.list_tools()
            print("Available tools:", tools)

            # Call semantic_search tool
            result = await session.call_tool(
                "semantic_search",
                arguments={
                    "query": "authentication",
                    "top_k": 5,
                }
            )

            print("Search results:", result)

# Run client
asyncio.run(main())
""")


async def example_integration_workflow():
    """Example: Complete integration workflow."""

    print("\n" + "=" * 70)
    print("Complete Integration Workflow")
    print("=" * 70)

    steps = [
        ("1. Install", "pip install semantic-code-search"),
        ("2. Start Server", "semantic-search --codebase-path /path/to/code"),
        ("3. Configure Claude", "Add to claude_desktop_config.json"),
        ("4. Restart Claude", "Restart Claude Desktop to load MCP server"),
        ("5. Ask Questions", "Use natural language to search code"),
    ]

    print("\nStep-by-step guide:\n")
    for step, description in steps:
        print(f"{step}: {description}")

    print("\n" + "-" * 70)
    print("Testing the setup:")
    print("\n1. Verify server starts without errors")
    print("2. Check Claude Desktop recognizes the server")
    print("3. Try a simple search: 'Find the main function'")
    print("4. Verify results include file paths and line numbers")


async def main():
    """Run all MCP client examples."""

    try:
        await example_mcp_tools()
        await example_semantic_search_call()
        await example_reindex_call()
        await example_claude_desktop_config()
        await example_claude_usage()
        await example_programmatic_client()
        await example_integration_workflow()

        print("\n" + "=" * 70)
        print("MCP Client Examples Complete!")
        print("=" * 70)

        print("\nNext Steps:")
        print("  1. Install: pip install semantic-code-search")
        print("  2. Start: semantic-search --codebase-path /path/to/code")
        print("  3. Configure Claude Desktop")
        print("  4. Start searching!")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
