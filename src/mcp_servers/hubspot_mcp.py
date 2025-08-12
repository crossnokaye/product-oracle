"""
HubSpot MCP Server Configuration
Handles MCP client setup and tool loading for HubSpot integration.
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
    Configure MCP client and retrieve tools for HubSpot operations.
    
    This function initializes the HubSpot MCP server with the appropriate
    authentication token and returns a list of sync-compatible wrapped tools.
    
    Returns:
        List[StructuredTool]: List of sync-compatible MCP tools for HubSpot operations
    """
    
    # Get HubSpot private app access token from environment
    hubspot_token = os.getenv("HUBSPOT_PRIVATE_APP_ACCESS_TOKEN")
    
    if not hubspot_token:
        print("Warning: HUBSPOT_PRIVATE_APP_ACCESS_TOKEN not found in environment")
        return []
    
    # Configure MCP client with HubSpot server
    client = MultiServerMCPClient(
        {
            "hubspot_server": {
                "command": "npx",
                "args": ["-y", "@hubspot/mcp-server"],
                "transport": "stdio",
                "env": {"PRIVATE_APP_ACCESS_TOKEN": hubspot_token},
            }
        }
    )
    
    try:
        # Load the original async-only MCP tools
        async_mcp_tools = await client.get_tools()
        print(f"Successfully loaded {len(async_mcp_tools)} HubSpot MCP tools")
        
        # Wrap each tool to be sync-compatible
        sync_compatible_tools = []
        for tool in async_mcp_tools:
            wrapped_tool = create_sync_compatible_tool(tool)
            sync_compatible_tools.append(wrapped_tool)
        
        print(f"Wrapped {len(sync_compatible_tools)} tools for sync compatibility")
        return sync_compatible_tools
        
    except Exception as e:
        print(f"Error loading HubSpot MCP tools: {e}")
        # Return empty list as fallback - agent will work without tools but with limited functionality
        return []


# Optional: Export specific tool information for documentation
HUBSPOT_MCP_TOOLS = [
    "hubspot-get-user-details",  # Check authentication and get account info
    "hubspot-list-objects",  # List CRM records (contacts, companies, deals, tickets)
    "hubspot-search-objects",  # Search CRM records with specific criteria
    "hubspot-batch-read-objects",  # Get multiple records by ID
    "hubspot-get-schemas",  # Get object type definitions
    "hubspot-list-properties",  # Get property definitions for objects
    "hubspot-get-property",  # Get specific property details
    "hubspot-get-link",  # Generate HubSpot UI links for records
]

# Pipeline configuration constants
PRODUCT_PIPELINE_ID = "689603079"
PRODUCT_PIPELINE_STAGES = {
    "1009718373": "Product Request",
    "1009718374": "Under Review",
    "1009718375": "In Development",
    "1009718376": "Released",
    "1009740647": "Not Planned",
}
