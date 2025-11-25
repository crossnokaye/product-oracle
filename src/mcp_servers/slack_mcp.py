"""
Slack MCP Server Configuration with Cache Bypass
Handles MCP client setup and tool loading for Slack integration using cache bypass strategy.
"""

import os
import json
import subprocess
import asyncio
import threading
import queue
from typing import List, Any, Dict, Optional
from dotenv import load_dotenv
from langchain_core.tools import StructuredTool
from langchain_core.pydantic_v1 import BaseModel, Field, create_model

# Load environment variables
load_dotenv()


# ============================================================================
# Cache Manager - Reads existing cache files
# ============================================================================

class SlackCacheManager:
    """Manages channel and user cache mappings from existing cache files."""
    
    def __init__(self):
        self.channel_map = {}  # name -> id
        self.user_map = {}     # name -> id
        self.channel_info = {} # id -> full info
        self.channels_list = []  # List of channel objects
        self._load_caches()
    
    def _load_caches(self):
        """Load and parse existing cache files."""
        # Load channels cache
        channels_cache_path = ".channels_cache.json"
        if os.path.exists(channels_cache_path):
            try:
                with open(channels_cache_path, 'r') as f:
                    channels_data = json.load(f)
                    print(f"📁 Slack MCP: Found channels cache with {len(channels_data)} entries")
                    
                    # Store the raw channel list
                    self.channels_list = channels_data
                    
                    # Extract channel mappings from list
                    for channel_info in channels_data:
                        if isinstance(channel_info, dict):
                            channel_id = channel_info.get('id', '')
                            name = channel_info.get('name', '')
                            if channel_id and name:
                                # Skip MPIM (multi-person instant messages) for simplicity
                                if not channel_info.get('mpim', False):
                                    self.channel_map[f"#{name}"] = channel_id
                                    self.channel_map[name] = channel_id
                                    self.channel_info[channel_id] = channel_info
                    
                    print(f"✅ Slack MCP: Loaded {len(self.channel_map)} channel mappings")
                        
            except Exception as e:
                print(f"⚠️ Slack MCP: Error loading channels cache: {e}")
        
        # Load users cache (limited to prevent memory issues)
        users_cache_path = ".users_cache.json"
        if os.path.exists(users_cache_path):
            try:
                with open(users_cache_path, 'r') as f:
                    users_data = json.load(f)
                    print(f"📁 Slack MCP: Found users cache with {len(users_data)} entries")
                    
                    # Extract user mappings from list (limit to first 100)
                    count = 0
                    for user_info in users_data:
                        if count >= 100:  # Limit to prevent memory issues
                            break
                        if isinstance(user_info, dict):
                            user_id = user_info.get('id', '')
                            name = user_info.get('name', '')
                            real_name = user_info.get('real_name', '')
                            if user_id and name:
                                self.user_map[f"@{name}"] = user_id
                                self.user_map[name] = user_id
                            if user_id and real_name and real_name != name:
                                self.user_map[real_name] = user_id
                        count += 1
                    
                    print(f"✅ Slack MCP: Loaded {len(self.user_map)} user mappings")
            except Exception as e:
                print(f"⚠️ Slack MCP: Error loading users cache: {e}")
    
    def get_channel_id(self, channel_name: str) -> Optional[str]:
        """Get channel ID from name."""
        # Try direct lookup
        if channel_name in self.channel_map:
            return self.channel_map[channel_name]
        
        # Try with # prefix
        if not channel_name.startswith('#'):
            prefixed = f"#{channel_name}"
            if prefixed in self.channel_map:
                return self.channel_map[prefixed]
        
        # Try without # prefix
        if channel_name.startswith('#'):
            unprefixed = channel_name[1:]
            if unprefixed in self.channel_map:
                return self.channel_map[unprefixed]
        
        return None
    
    def get_user_id(self, user_name: str) -> Optional[str]:
        """Get user ID from name."""
        # Try direct lookup
        if user_name in self.user_map:
            return self.user_map[user_name]
        
        # Try with @ prefix
        if not user_name.startswith('@'):
            prefixed = f"@{user_name}"
            if prefixed in self.user_map:
                return self.user_map[prefixed]
        
        # Try without @ prefix
        if user_name.startswith('@'):
            unprefixed = user_name[1:]
            if unprefixed in self.user_map:
                return self.user_map[unprefixed]
        
        return None


# ============================================================================
# Persistent MCP Server Manager
# ============================================================================

class PersistentSlackMCPServer:
    """Persistent MCP server that maintains process across tool calls."""
    
    def __init__(self):
        self.process = None
        self.reader_thread = None
        self.response_queue = queue.Queue()
        self.request_id = 0
        self.pending_requests = {}
        self.is_initialized = False
        self.lock = threading.Lock()
        self.cache_manager = SlackCacheManager()
        
    def start_server(self):
        """Start the MCP server subprocess."""
        slack_token = os.getenv("SLACK_MCP_XOXP_TOKEN")
        if not slack_token:
            raise ValueError("SLACK_MCP_XOXP_TOKEN not found in environment")
        
        print("🚀 Slack MCP: Starting persistent server...")
        
        # Start the server process
        self.process = subprocess.Popen(
            ["npx", "-y", "slack-mcp-server@latest", "--transport", "stdio"],
            cwd=os.getcwd(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={**os.environ, "SLACK_MCP_XOXP_TOKEN": slack_token},
            text=True,
            bufsize=1
        )
        
        # Start reader thread for responses
        self.reader_thread = threading.Thread(target=self._read_responses, daemon=True)
        self.reader_thread.start()
        
        # Initialize the server with MCP protocol
        self._initialize_mcp()
        
        print("✅ Slack MCP: Server started with cache bypass")
        
    def _initialize_mcp(self):
        """Initialize MCP protocol handshake."""
        init_request = {
            "jsonrpc": "2.0",
            "method": "initialize",
            "params": {
                "protocolVersion": "0.1.0",
                "capabilities": {"tools": {}},
                "clientInfo": {
                    "name": "slack-mcp-cache-bypass",
                    "version": "1.0.0"
                }
            },
            "id": self._get_next_id()
        }
        
        response = self._send_request(init_request)
        if response:
            # Send initialized notification
            initialized_notification = {
                "jsonrpc": "2.0",
                "method": "notifications/initialized"
            }
            self.process.stdin.write(json.dumps(initialized_notification) + "\n")
            self.process.stdin.flush()
            
            self.is_initialized = True
    
    def _get_next_id(self):
        """Get next request ID."""
        with self.lock:
            self.request_id += 1
            return self.request_id
    
    def _read_responses(self):
        """Read responses from the server in a separate thread."""
        while self.process and self.process.poll() is None:
            try:
                line = self.process.stdout.readline()
                if line:
                    line = line.strip()
                    if line:
                        try:
                            response = json.loads(line)
                            if "id" in response:
                                request_id = response["id"]
                                if request_id in self.pending_requests:
                                    self.pending_requests[request_id].put(response)
                        except json.JSONDecodeError:
                            pass  # Ignore non-JSON lines
            except Exception as e:
                break
    
    def _send_request(self, request: dict, timeout: int = 30) -> Optional[dict]:
        """Send a request and wait for response."""
        if not self.process or self.process.poll() is not None:
            raise RuntimeError("Server process is not running")
        
        request_id = request.get("id")
        if request_id:
            response_queue = queue.Queue()
            self.pending_requests[request_id] = response_queue
        
        request_str = json.dumps(request)
        self.process.stdin.write(request_str + "\n")
        self.process.stdin.flush()
        
        if request_id:
            try:
                response = response_queue.get(timeout=timeout)
                del self.pending_requests[request_id]
                return response
            except queue.Empty:
                del self.pending_requests[request_id]
                return None
        
        return None
    
    def call_tool(self, tool_name: str, arguments: dict) -> Any:
        """Call a tool using channel/user IDs instead of names."""
        if not self.is_initialized:
            raise RuntimeError("Server not initialized")
        
        # Convert channel names to IDs if needed
        if 'channel_id' in arguments:
            channel_id = arguments['channel_id']
            if not channel_id.startswith('C') and not channel_id.startswith('D'):
                # Try to resolve channel name to ID
                resolved_id = self.cache_manager.get_channel_id(channel_id)
                if resolved_id:
                    arguments['channel_id'] = resolved_id
        
        # Convert user names to IDs if needed
        if 'filter_users_from' in arguments:
            user_name = arguments['filter_users_from']
            if not user_name.startswith('U'):
                resolved_id = self.cache_manager.get_user_id(user_name)
                if resolved_id:
                    arguments['filter_users_from'] = resolved_id
        
        # Convert filter_in_channel to ID if needed
        if 'filter_in_channel' in arguments:
            channel = arguments['filter_in_channel']
            if not channel.startswith('C') and not channel.startswith('D'):
                resolved_id = self.cache_manager.get_channel_id(channel)
                if resolved_id:
                    arguments['filter_in_channel'] = resolved_id
        
        request = {
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments
            },
            "id": self._get_next_id()
        }
        
        response = self._send_request(request, timeout=30)
        
        if response:
            if "error" in response:
                error = response["error"]
                raise RuntimeError(f"Tool error: {error.get('message', 'Unknown error')}")
            
            result = response.get("result", {})
            
            if isinstance(result, dict):
                if "content" in result:
                    content = result["content"]
                    if isinstance(content, list) and len(content) > 0:
                        return content[0].get("text", str(content))
                    return str(content)
                return result
            
            return result
        
        raise RuntimeError(f"No response received for tool {tool_name}")
    
    def cleanup(self):
        """Clean up the server process."""
        if self.process:
            self.process.terminate()
            self.process.wait(timeout=5)


# Global server instance (singleton pattern)
_server_instance = None

def get_persistent_server() -> PersistentSlackMCPServer:
    """Get or create the singleton server instance."""
    global _server_instance
    if _server_instance is None:
        _server_instance = PersistentSlackMCPServer()
        _server_instance.start_server()
    return _server_instance


# ============================================================================
# Tool Wrapper Functions
# ============================================================================

def create_wrapped_tool(name: str, description: str, schema: BaseModel) -> StructuredTool:
    """Create a wrapped tool that uses the persistent server."""
    
    def sync_wrapper(**kwargs) -> Any:
        """Synchronous wrapper that calls the persistent server."""
        server = get_persistent_server()
        try:
            return server.call_tool(name, kwargs)
        except Exception as e:
            return f"Error calling {name}: {str(e)}"
    
    async def async_wrapper(**kwargs) -> Any:
        """Async wrapper that calls the persistent server."""
        server = get_persistent_server()
        try:
            # Run in executor to avoid blocking
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(server.call_tool, name, kwargs)
                return future.result(timeout=30)
        except Exception as e:
            return f"Error calling {name}: {str(e)}"
    
    return StructuredTool(
        name=name,
        description=description,
        func=sync_wrapper,
        coroutine=async_wrapper,
        args_schema=schema,
    )


# ============================================================================
# Main Setup Function (maintains exact same interface)
# ============================================================================

async def setup_mcp_tools() -> List[StructuredTool]:
    """
    Configure MCP client and retrieve tools for Slack operations.
    
    This function initializes the Slack MCP server with cache bypass
    and returns a list of sync-compatible wrapped tools.
    
    Returns:
        List[StructuredTool]: List of sync-compatible MCP tools for Slack operations
    """
    
    # Get Slack token from environment
    slack_token = os.getenv("SLACK_MCP_XOXP_TOKEN")
    if not slack_token:
        print("Warning: SLACK_MCP_XOXP_TOKEN not found in environment")
        return []
    
    try:
        # Initialize the persistent server (singleton)
        server = get_persistent_server()
        
        # Define tool schemas
        class ChannelsListSchema(BaseModel):
            channel_types: str = Field(description="Comma-separated channel types: 'public_channel,private_channel,im,mpim'")
            cursor: Optional[str] = Field(default=None, description="Cursor for pagination")
            limit: Optional[int] = Field(default=100, description="Maximum number of items to return (1-1000)")
            
        class ConversationsHistorySchema(BaseModel):
            channel_id: str = Field(description="Channel ID or name (e.g. 'C1234567890' or '#general')")
            limit: Optional[str] = Field(default="10", description="Number of messages to retrieve")
            cursor: Optional[str] = Field(default=None, description="Cursor for pagination")
            
        class ConversationsSearchSchema(BaseModel):
            search_query: str = Field(description="Search query")
            limit: Optional[int] = Field(default=20, description="Maximum number of results")
            filter_in_channel: Optional[str] = Field(default=None, description="Filter by channel")
            filter_users_from: Optional[str] = Field(default=None, description="Filter by user")
            
        class ConversationsRepliesSchema(BaseModel):
            channel_id: str = Field(description="Channel ID or name")
            thread_ts: str = Field(description="Thread timestamp")
            limit: Optional[str] = Field(default="10", description="Number of messages to retrieve")
            
        class ConversationsAddMessageSchema(BaseModel):
            channel_id: str = Field(description="Channel ID or name")
            payload: str = Field(description="Message content")
            thread_ts: Optional[str] = Field(default=None, description="Thread timestamp for replies")
        
        # Create wrapped tools
        tools = [
            create_wrapped_tool(
                "channels_list",
                "Get list of Slack channels",
                ChannelsListSchema
            ),
            create_wrapped_tool(
                "conversations_history",
                "Get messages from a Slack channel",
                ConversationsHistorySchema
            ),
            create_wrapped_tool(
                "conversations_search_messages",
                "Search for messages in Slack",
                ConversationsSearchSchema
            ),
            create_wrapped_tool(
                "conversations_replies",
                "Get replies in a Slack thread",
                ConversationsRepliesSchema
            ),
            create_wrapped_tool(
                "conversations_add_message",
                "Add a message to a Slack channel",
                ConversationsAddMessageSchema
            ),
        ]
        
        print(f"✅ Slack MCP: Successfully configured {len(tools)} tools with cache bypass")
        return tools
        
    except Exception as e:
        print(f"Error setting up Slack MCP tools: {e}")
        return []


def setup_mcp_tools_sync() -> List[StructuredTool]:
    """
    Synchronous wrapper for setup_mcp_tools that handles async context conflicts.
    
    This function can be called from contexts where an async event loop is already running
    (e.g., from within the Slackbot's async handlers).
    
    Returns:
        List[StructuredTool]: List of sync-compatible MCP tools for Slack operations
    """
    try:
        # Try to get the current event loop
        loop = asyncio.get_running_loop()
        # We're in an async context - create task and get result
        print("[Slack MCP] Running in existing event loop")
        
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
        print("[Slack MCP] No event loop detected - using asyncio.run()")
        return asyncio.run(setup_mcp_tools())
