"""
Google Drive MCP Server Configuration
Handles MCP client setup and tool loading for Google Drive integration.
Connects to locally built Node.js MCP server with service account authentication.
"""

import os
import sys
import asyncio
from typing import List, Any
from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_core.tools import StructuredTool
from langchain_core.pydantic_v1 import BaseModel, create_model
import boto3
from botocore.exceptions import BotoCoreError, ClientError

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
    Configure MCP client and retrieve tools for Google Drive operations.
    
    This function connects to the locally built Node.js MCP server that
    uses service account authentication for Google Drive access.
    
    Returns:
        List[StructuredTool]: List of sync-compatible MCP tools for Google Drive operations
    """
    
    def ensure_service_account_file(path: str) -> bool:
        """
        Ensure the service account file exists locally, fetching it from Secret Manager if needed.
        """
        if os.path.exists(path):
            return True

        secret_name = os.getenv(
            "GDRIVE_SERVICE_ACCOUNT_SECRET",
            "product-oracle/gdrive-service-account",
        )

        try:
            secrets_client = boto3.client("secretsmanager")
            response = secrets_client.get_secret_value(SecretId=secret_name)
            if "SecretString" in response:
                payload = response["SecretString"]
            else:
                payload = response["SecretBinary"].decode("utf-8")

            os.makedirs(os.path.dirname(path), exist_ok=True)

            with open(path, "w", encoding="utf-8") as credentials_file:
                credentials_file.write(payload)

            try:
                os.chmod(path, 0o600)
            except OSError:
                # Non-fatal on platforms that do not support chmod
                pass

            print(
                f"[Google Drive MCP] Downloaded service account credentials from AWS Secrets Manager '{secret_name}'."
            )
            return True
        except (BotoCoreError, ClientError) as exc:
            print(
                f"[Google Drive MCP] Failed to load service account secret '{secret_name}': {exc}"
            )
            sys.exit(1)
        except Exception as exc:
            print(
                f"[Google Drive MCP] Unexpected error loading service account secret '{secret_name}': {exc}"
            )
            sys.exit(1)

    # Path to service account credentials
    service_account_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "resources",
        "gdrive-service-account.json"
    )
    
    # Path to locally built MCP server
    mcp_server_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "resources",
        "mcp-gdrive-main",
        "dist",
        "index.js"
    )
    
    # Verify files exist
    if not ensure_service_account_file(service_account_path):
        return []
    
    if not os.path.exists(mcp_server_path):
        print(f"Warning: MCP server not found at {mcp_server_path}")
        return []
    
    # Configure MCP client with local Node.js server
    client = MultiServerMCPClient(
        {
            "gdrive": {
                "command": "node",
                "args": [mcp_server_path],
                "transport": "stdio",
                "env": {
                    "GOOGLE_SERVICE_ACCOUNT_JSON": service_account_path
                },
            }
        }
    )
    
    try:
        # Load the original async-only MCP tools
        async_mcp_tools = await client.get_tools()
        print(f"Successfully loaded {len(async_mcp_tools)} Google Drive MCP tools")
        
        # Wrap each tool to be sync-compatible
        sync_compatible_tools = []
        for tool in async_mcp_tools:
            wrapped_tool = create_sync_compatible_tool(tool)
            sync_compatible_tools.append(wrapped_tool)
        
        print(f"Wrapped {len(sync_compatible_tools)} tools for sync compatibility")
        
        # Print tool names for verification
        print("Available Google Drive tools:")
        for tool in sync_compatible_tools:
            print(f"  - {tool.name}")
        
        return sync_compatible_tools
        
    except Exception as e:
        print(f"Error loading Google Drive MCP tools: {e}")
        import traceback
        traceback.print_exc()
        # Return empty list as fallback - agent will work without tools but with limited functionality
        return []


def setup_mcp_tools_sync() -> List[StructuredTool]:
    """
    Synchronous wrapper for setup_mcp_tools that handles async context conflicts.
    
    This function can be called from contexts where an async event loop is already running
    (e.g., from within the supervisor's async handlers).
    
    Returns:
        List[StructuredTool]: List of sync-compatible MCP tools for Google Drive operations
    """
    try:
        # Try to get the current event loop
        loop = asyncio.get_running_loop()
        # We're in an async context - run in separate thread
        print("[Google Drive MCP] Running in existing event loop")
        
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
        print("[Google Drive MCP] No event loop detected - using asyncio.run()")
        return asyncio.run(setup_mcp_tools())
