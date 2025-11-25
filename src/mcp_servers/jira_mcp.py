"""
Jira MCP Server Configuration
Handles MCP client setup and tool loading for Jira/Atlassian integration.
"""

import os
import sys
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
    Configure MCP client and retrieve tools for Jira/Atlassian operations.
    
    This function initializes the Atlassian MCP server using API Token authentication
    via Docker container, which is suitable for autonomous applications.
    
    Returns:
        List[StructuredTool]: List of sync-compatible MCP tools for Jira operations
    """
    
    # Get Jira credentials from environment
    jira_url = os.getenv("JIRA_URL")
    jira_username = os.getenv("JIRA_USERNAME")
    jira_api_token = os.getenv("JIRA_API_TOKEN")
    
    # Validate required environment variables
    if not all([jira_url, jira_username, jira_api_token]):
        missing = []
        if not jira_url:
            missing.append("JIRA_URL")
        if not jira_username:
            missing.append("JIRA_USERNAME")
        if not jira_api_token:
            missing.append("JIRA_API_TOKEN")
        print(f"[Jira MCP] ERROR: Missing required environment variables: {', '.join(missing)}")
        return []
    
    env_vars = {
        "JIRA_URL": jira_url,
        "JIRA_USERNAME": jira_username,
        "JIRA_API_TOKEN": jira_api_token,
        "READ_ONLY_MODE": os.getenv("JIRA_READ_ONLY_MODE", "true"),
        "ENABLED_TOOLS": os.getenv(
            "JIRA_ENABLED_TOOLS", "jira_search,jira_get_issue,jira_get_all_projects,jira_get_project_issues,jira_get_worklog,jira_get_transitions,jira_search_fields,jira_get_agile_boards,jira_get_board_issues,jira_get_sprints_from_board,jira_get_sprint_issues,jira_get_issue_link_types,jira_batch_get_changelogs,jira_get_user_profile,jira_download_attachments,jira_get_project_versions"
        ),
    }

    confluence_url = os.getenv("CONFLUENCE_URL")
    if confluence_url:
        env_vars["CONFLUENCE_URL"] = confluence_url
    confluence_username = os.getenv("CONFLUENCE_USERNAME")
    if confluence_username:
        env_vars["CONFLUENCE_USERNAME"] = confluence_username
    confluence_token = os.getenv("CONFLUENCE_API_TOKEN")
    if confluence_token:
        env_vars["CONFLUENCE_API_TOKEN"] = confluence_token

    # Configure MCP client with Atlassian server using the Python package
    mcp_cli_path = os.path.join(os.path.dirname(sys.executable), "mcp-atlassian")
    command_path = mcp_cli_path if os.path.exists(mcp_cli_path) else "mcp-atlassian"

    client = MultiServerMCPClient(
        {
            "atlassian": {
                "command": command_path,
                "args": [],
                "transport": "stdio",
                "env": env_vars,
            }
        }
    )
    
    try:
        # Load the original async-only MCP tools
        async_mcp_tools = await client.get_tools()
        print(f"Successfully loaded {len(async_mcp_tools)} Jira/Atlassian MCP tools")
        
        # Wrap each tool to be sync-compatible
        sync_compatible_tools = []
        for tool in async_mcp_tools:
            wrapped_tool = create_sync_compatible_tool(tool)
            sync_compatible_tools.append(wrapped_tool)
        
        print(f"Wrapped {len(sync_compatible_tools)} tools for sync compatibility")
        return sync_compatible_tools
        
    except Exception as e:
        print(f"Error loading Jira/Atlassian MCP tools: {e}")
        # Return empty list as fallback - agent will work without tools but with limited functionality
        return []


def setup_mcp_tools_sync() -> List[StructuredTool]:
    """
    Synchronous wrapper for setup_mcp_tools that handles async context conflicts.
    
    This function can be called from contexts where an async event loop is already running
    (e.g., from within the Slackbot's async handlers).
    
    Returns:
        List[StructuredTool]: List of sync-compatible MCP tools for Jira operations
    """
    try:
        # Try to get the current event loop
        loop = asyncio.get_running_loop()
        # We're in an async context - create task and get result
        print("[Jira MCP] Running in existing event loop")
        
        # Create a coroutine and run it in the current loop
        # This is a workaround but may still have issues
        # Better to use threading to run in a separate thread
        import concurrent.futures
        import threading
        
        result = None
        exception = None
        
        def run_in_new_loop():
            nonlocal result, exception
            try:
                # Create a new event loop for this thread
                new_loop = asyncio.new_event_loop()
                asyncio.set_event_loop(new_loop)
                try:
                    result = new_loop.run_until_complete(setup_mcp_tools())
                finally:
                    new_loop.close()
            except Exception as e:
                exception = e
        
        # Run in a separate thread
        thread = threading.Thread(target=run_in_new_loop)
        thread.start()
        thread.join(timeout=30)  # 30 second timeout
        
        if exception:
            raise exception
        
        return result if result else []
        
    except RuntimeError:
        # No event loop running - safe to use asyncio.run()
        print("[Jira MCP] No event loop detected - using asyncio.run()")
        return asyncio.run(setup_mcp_tools())
