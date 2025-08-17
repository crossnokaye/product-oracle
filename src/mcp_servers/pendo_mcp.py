"""
Pendo MCP Server Configuration
Handles MCP client setup and tool loading for Pendo integration.
"""

import os
import asyncio
from typing import List, Any, Dict
from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_core.tools import StructuredTool
from langchain_core.pydantic_v1 import BaseModel, create_model

# Load environment variables
load_dotenv()


def create_sync_compatible_tool(async_tool) -> StructuredTool:
    """
    Wrap an async-only MCP tool to support both sync and async invocation.
    
    This wrapper makes MCP tools compatible with LangGraph's create_react_agent
    which expects tools that support synchronous invocation.
    
    Args:
        async_tool: The original async MCP tool
        
    Returns:
        StructuredTool: A wrapped tool that supports both sync and async invocation
    """
    
    # Create the sync wrapper function
    def sync_wrapper(**kwargs) -> Any:
        """Synchronous wrapper that internally runs the async tool."""
        try:
            # Run the async tool in a new event loop
            return asyncio.run(async_tool.ainvoke(kwargs))
        except RuntimeError as e:
            # If we're already in an event loop, use a different approach
            if "asyncio.run() cannot be called from a running event loop" in str(e):
                # Create a new thread to run the async function
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(asyncio.run, async_tool.ainvoke(kwargs))
                    return future.result(timeout=30)  # 30 second timeout
            raise
    
    # Create the async wrapper function (passthrough)
    async def async_wrapper(**kwargs) -> Any:
        """Async wrapper that directly calls the original async tool."""
        return await async_tool.ainvoke(kwargs)
    
    # Get the tool's input schema if available
    input_schema = getattr(async_tool, 'args_schema', None) or \
                   getattr(async_tool, 'input_schema', None) or \
                   create_model(f"{async_tool.name}Input", **{})
    
    # Create a new StructuredTool with both sync and async support
    wrapped_tool = StructuredTool(
        name=async_tool.name,
        description=async_tool.description,
        func=sync_wrapper,          # Sync function
        coroutine=async_wrapper,    # Async function
        args_schema=input_schema,
    )
    
    return wrapped_tool


async def setup_mcp_tools() -> List[StructuredTool]:
    """
    Configure MCP client and retrieve tools for Pendo operations.
    
    This function initializes the Pendo MCP server and returns
    a list of sync-compatible wrapped tools.
    
    Returns:
        List[StructuredTool]: List of sync-compatible MCP tools for Pendo operations
    """
    
    # Get Pendo integration key from environment
    pendo_key = os.getenv("PENDO_INTEGRATION_KEY")
    if not pendo_key:
        print("Warning: PENDO_INTEGRATION_KEY not found in environment")
        return []
    
    # Configure MCP client with Pendo server
    client = MultiServerMCPClient(
        {
            "pendo": {
                "command": "python3",
                "args": ["/Users/joshnelson/Desktop/pendo_mcp/pendo_mcp_server.py"],
                "transport": "stdio",
                "env": {"PENDO_INTEGRATION_KEY": pendo_key},
            }
        }
    )
    
    try:
        # Load the original async-only MCP tools
        async_mcp_tools = await client.get_tools()
        print(f"Successfully loaded {len(async_mcp_tools)} Pendo MCP tools")
        
        # Wrap each tool to be sync-compatible
        sync_compatible_tools = []
        for tool in async_mcp_tools:
            wrapped_tool = create_sync_compatible_tool(tool)
            sync_compatible_tools.append(wrapped_tool)
        
        print(f"Wrapped {len(sync_compatible_tools)} tools for sync compatibility")
        
        # Log tool names for debugging
        if sync_compatible_tools:
            print("Available Pendo tools:")
            for tool in sync_compatible_tools:
                print(f"  - {tool.name}: {tool.description[:60]}...")
        
        return sync_compatible_tools
        
    except Exception as e:
        print(f"Error loading Pendo MCP tools: {e}")
        # Return empty list as fallback - agent will work without tools but with limited functionality
        return []
