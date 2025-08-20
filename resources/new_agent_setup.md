# New Agent Setup Guide

This guide documents the process for adding a new agent to the Product Oracle v2 system. It follows the modular pattern established with the HubSpot and Jira agents, ensuring consistency and maintainability.

## Overview

Each agent in Product Oracle v2 follows an identical modular pattern consisting of:
1. **MCP Server** (`src/mcp_servers/{agent_name}_mcp.py`) - Handles external API integration
2. **Agent Implementation** (`src/agents/{agent_name}_agent.py`) - Defines agent behavior and prompt
3. **Supervisor Integration** - Updates to connect the agent to the orchestration system

This pattern ensures:
- Consistent architecture across all agents
- Easy addition of new agents
- Simplified maintenance
- Predictable behavior

## Prerequisites

Before adding a new agent, ensure you have:
- The MCP server configuration for your service (command, args, transport type)
- Understanding of the data source's capabilities
- Any necessary API credentials in your `.env` file

## Step 1: Create the MCP Server

Create a new file: `src/mcp_servers/{agent_name}_mcp.py`

### Template Structure

```python
"""
{Agent Name} MCP Server Configuration
Handles MCP client setup and tool loading for {Service} integration.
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
    Configure MCP client and retrieve tools for {Service} operations.
    
    This function initializes the {Service} MCP server and returns
    a list of sync-compatible wrapped tools.
    
    Returns:
        List[StructuredTool]: List of sync-compatible MCP tools for {Service} operations
    """
    
    # TODO: Update this configuration for your specific service
    # Example configurations:
    
    # For services requiring API tokens (like HubSpot):
    # api_token = os.getenv("{SERVICE}_API_TOKEN")
    # if not api_token:
    #     print("Warning: {SERVICE}_API_TOKEN not found in environment")
    #     return []
    
    # Configure MCP client with your service
    client = MultiServerMCPClient(
        {
            "{agent_name}_server": {
                # TODO: Update with your MCP server configuration
                "command": "npx",
                "args": ["-y", "@your-org/mcp-server"],  # Update with actual package
                "transport": "stdio",  # or "sse" for SSE-based servers
                # Add environment variables if needed:
                # "env": {"API_TOKEN": api_token},
            }
        }
    )
    
    try:
        # Load the original async-only MCP tools
        async_mcp_tools = await client.get_tools()
        print(f"Successfully loaded {len(async_mcp_tools)} {Agent Name} MCP tools")
        
        # Wrap each tool to be sync-compatible
        sync_compatible_tools = []
        for tool in async_mcp_tools:
            wrapped_tool = create_sync_compatible_tool(tool)
            sync_compatible_tools.append(wrapped_tool)
        
        print(f"Wrapped {len(sync_compatible_tools)} tools for sync compatibility")
        return sync_compatible_tools
        
    except Exception as e:
        print(f"Error loading {Agent Name} MCP tools: {e}")
        # Return empty list as fallback - agent will work without tools but with limited functionality
        return []
```

### Real Examples

#### Jira MCP Server (SSE Transport)
```python
client = MultiServerMCPClient(
    {
        "atlassian": {
            "command": "npx",
            "args": ["-y", "mcp-remote", "https://mcp.atlassian.com/v1/sse"],
            "transport": "sse",
            # Atlassian MCP uses SSE and doesn't require authentication tokens in env
        }
    }
)
```

#### HubSpot MCP Server (STDIO Transport with Auth)
```python
hubspot_token = os.getenv("HUBSPOT_PRIVATE_APP_ACCESS_TOKEN")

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
```

### Critical Elements
- **ALWAYS include the sync-compatible wrapper** - This is essential for LangGraph compatibility
- **Handle missing credentials gracefully** - Return empty list if auth fails
- **Log tool loading** - Helps with debugging

## Step 2: Create the Agent

Create a new file: `src/agents/{agent_name}_agent.py`

### Template Structure

```python
"""
{Agent Name} Agent Implementation
Specialized agent for investigating {data source description}.
"""

from typing import Annotated, TypedDict, Dict, List, Optional
from langchain_core.messages import AnyMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent
from langmem.short_term import SummarizationNode, RunningSummary
from langchain_core.messages.utils import count_tokens_approximately
from pydantic import BaseModel, Field

# Import state schemas
from src.state_schemas import OverallState, AgentTaskCompletion, AgentDataSummary

# Import MCP tools configuration from centralized location
from src.mcp_servers.{agent_name}_mcp import setup_mcp_tools


# ========== Memory Management Configuration ==========

# Shared SummarizationNode configuration - KEEP IDENTICAL ACROSS ALL AGENTS
# This ensures memory coordination with supervisor and other agents
SHARED_SUMMARIZATION_CONFIG = {
    "token_counter": count_tokens_approximately,
    "model": None,  # Will be set to same model as agent
    "max_tokens": 5000,  # Context window management
    "max_summary_tokens": 2500,  # Summary size limit
    "output_messages_key": "messages",  # Output key for processed messages
}


def create_summarization_node(model):
    """Create SummarizationNode with shared configuration"""
    config = SHARED_SUMMARIZATION_CONFIG.copy()
    config["model"] = model
    return SummarizationNode(**config)


# ========== Agent Prompt ==========


def create_agent_prompt():
    """
    Create {Agent}-specific investigation prompt.

    Returns:
        str: Formatted prompt for {Agent} agent
    """
    # date = state.get("date", "")
    return f"""You are a specialized {Agent Name} investigation agent working as part of a multi-agent system.


ROLE & RESPONSIBILITIES:
- You are an expert in navigating and extracting information from {Service}
- Focus ONLY on investigation tasks related to {data domain}
- Provide structured, actionable findings from {Service} data

## {AGENT} DATA SPECIALIZATION:
You have access to {Service} data including:
- {List key data types available}
- {List additional capabilities}
- {List specific features or APIs}

## INVESTIGATION GUIDELINES:
1. {Specific guideline 1}
2. {Specific guideline 2}
3. {Specific guideline 3}
4. {Additional guidelines as needed}

## BEST PRACTICES:
- {Best practice 1}
- {Best practice 2}
- {Best practice 3}

OUTPUT REQUIREMENTS:
- Provide findings in structured format for supervisor integration
- Include confidence assessment for your findings
- Highlight any critical insights discovered
- Note any errors or limitations encountered
- Summarize key metrics and data points

CUSTOM INSTRUCTIONS:
- If you find yourself going in a loop and unable to find the correct information needed after a couple attempts, cut your losses and do not make another tool call/end execution.
- When asked to find information, aggregate all related info
- Focus on actionable insights rather than raw data dumps
- NEVER USE ANY WRITE/UPDATE TOOLS - read-only operations only
"""


# ========== Agent Implementation ==========


async def build_{agent_name}_agent(llm=None):
    """
    Build the complete {Agent Name} agent subgraph with MCP tools and memory management.

    Args:
        llm: Optional language model instance (will create default if not provided)

    Returns:
        Agent subgraph configured for {Service} investigations
    """

    # Initialize the LLM model if not provided
    if llm is None:
        from src.llm_factory import create_llm

        llm = create_llm(model_name="claude-sonnet-4-20250514")

    # Load MCP tools for {Service}
    mcp_tools = await setup_mcp_tools()

    # Create memory management node
    summarization_node = create_summarization_node(llm)

    # Create the agent
    agent = create_react_agent(
        model=llm,
        tools=mcp_tools,
        state_schema=OverallState,
        # Memory management - coordinates with supervisor and other agents
        # pre_model_hook=summarization_node, # Temporarily disable 
        # {Agent}-specific prompt
        prompt=create_agent_prompt(),
        # Structured output for data validation
        response_format=AgentTaskCompletion,
        # Agent identification for supervisor handoffs
        name="{agent_name}_agent",
        # Checkpointer will be inherited from supervisor when compiled as subgraph
        # No need to specify here
    )

    return agent


def build_{agent_name}_supervisor_compatible_agent():
    """
    Build agent that integrates properly with supervisor architecture.
    This function should be called from your main graph construction.

    Returns:
        Agent subgraph ready for supervisor integration
    """

    # Build the agent subgraph
    import asyncio

    agent = asyncio.run(build_{agent_name}_agent())

    # The agent will be added to supervisor via:
    # supervisor = create_supervisor(
    #     agents=[hubspot_agent, slack_agent, jira_agent, pendo_agent],
    #     ...
    # )

    return agent
```

### Key Elements to Keep

1. **EXACT Memory Management Config** - Copy verbatim, don't change
2. **Use OverallState** - For shared state pattern
3. **Use AgentTaskCompletion** - For structured output
4. **Supervisor-compatible function** - Must have this exact pattern
5. **asyncio.run() wrapper** - Critical for supervisor integration

### Customization Points

Only customize these specific areas:
- Agent name and description
- Data specialization section in prompt
- Investigation guidelines specific to your data source
- Best practices for your service

## Step 3: Update the Supervisor

Update `src/subgraphs/supervisor.py` to include your new agent.

### Add Import
```python
# In the build_supervisor_subgraph function, add your import:
from src.agents.{agent_name}_agent import build_{agent_name}_supervisor_compatible_agent
```

### Build and Add Agent
```python
# Build your agent (after other agents):
{agent_name}_agent = build_{agent_name}_supervisor_compatible_agent()

# Compile if needed
if hasattr({agent_name}_agent, "compile"):
    {agent_name}_agent = {agent_name}_agent.compile()

# Add to agents list:
agents = [hubspot_agent, jira_agent, {agent_name}_agent]  # Add your agent
```

### Complete Example (Adding Slack Agent)
```python
try:
    # Import agents
    from src.agents.hubspot_agent import build_hubspot_supervisor_compatible_agent
    from src.agents.jira_agent import build_jira_supervisor_compatible_agent
    from src.agents.slack_agent import build_slack_supervisor_compatible_agent  # NEW

    # Build existing agents
    hubspot_agent = build_hubspot_supervisor_compatible_agent()
    if hasattr(hubspot_agent, "compile"):
        hubspot_agent = hubspot_agent.compile()

    jira_agent = build_jira_supervisor_compatible_agent()
    if hasattr(jira_agent, "compile"):
        jira_agent = jira_agent.compile()
    
    # Build new Slack agent - NEW
    slack_agent = build_slack_supervisor_compatible_agent()
    if hasattr(slack_agent, "compile"):
        slack_agent = slack_agent.compile()

    agents = [hubspot_agent, jira_agent, slack_agent]  # UPDATED
```

## Step 4: Testing and Verification

### 1. Test MCP Tools Loading
```python
# Create a test script to verify MCP tools load
import asyncio
from src.mcp_servers.{agent_name}_mcp import setup_mcp_tools

async def test_mcp():
    tools = await setup_mcp_tools()
    print(f"Loaded {len(tools)} tools")
    for tool in tools:
        print(f"  - {tool.name}: {tool.description[:50]}...")

asyncio.run(test_mcp())
```

### 2. Test Agent Creation
```python
# Test that the agent builds successfully
from src.agents.{agent_name}_agent import build_{agent_name}_supervisor_compatible_agent

agent = build_{agent_name}_supervisor_compatible_agent()
print(f"Agent created: {agent}")
```

### 3. Verify in LangGraph Studio
- Open LangGraph Studio
- Check that your agent appears in the supervisor visualization
- Verify the agent has a "tools" node connected (if MCP tools loaded)
- Test with a simple query that would route to your agent

## Common Issues and Solutions

### Issue: "Transport 'X' not supported"
**Solution**: Ensure you're using the correct transport type (stdio, sse, http) for your MCP server

### Issue: Agent appears but no tools connected
**Possible Causes**:
- MCP server configuration incorrect
- Authentication tokens missing from .env
- MCP server package not available via npx

**Debug Steps**:
1. Check console output for MCP tool loading messages
2. Verify credentials in .env file
3. Test MCP server command manually: `npx -y {package-name}`

### Issue: Supervisor doesn't route to new agent
**Solution**: Ensure agent specialization is clearly defined in supervisor prompt

### Issue: asyncio.run() error
**Solution**: This is normal and handled by the sync wrapper. The fallback ThreadPoolExecutor will handle it.

## Checklist for Adding a New Agent

- [ ] Create MCP server file: `src/mcp_servers/{agent_name}_mcp.py`
  - [ ] Include sync-compatible wrapper (CRITICAL)
  - [ ] Configure MCP client with correct settings
  - [ ] Handle authentication if needed
  - [ ] Test MCP tools load successfully

- [ ] Create agent file: `src/agents/{agent_name}_agent.py`
  - [ ] Copy exact memory management config
  - [ ] Use OverallState schema
  - [ ] Use AgentTaskCompletion for output
  - [ ] Create domain-specific prompt
  - [ ] Include supervisor-compatible function

- [ ] Update supervisor: `src/subgraphs/supervisor.py`
  - [ ] Add import statement
  - [ ] Build and compile agent
  - [ ] Add to agents list

- [ ] Test the integration
  - [ ] MCP tools load correctly
  - [ ] Agent builds without errors
  - [ ] Supervisor can route to agent
  - [ ] Agent appears correctly in LangGraph Studio

## Examples for Reference

### Already Implemented Agents
- **HubSpot**: `src/agents/hubspot_agent.py` and `src/mcp_servers/hubspot_mcp.py`
  - Uses STDIO transport with authentication token
  - Focuses on CRM data, tickets, contacts
  
- **Jira**: `src/agents/jira_agent.py` and `src/mcp_servers/jira_mcp.py`
  - Uses SSE transport without authentication
  - Focuses on project management, issues, sprints

### Next Agents to Implement
- **Slack**: Communication data, team discussions
- **Pendo**: Product analytics, user behavior

## Important Notes

1. **DO NOT MODIFY** the sync-compatible wrapper - it's essential for LangGraph
2. **KEEP** memory management config identical across all agents
3. **USE** the exact same state schemas (OverallState, AgentTaskCompletion)
4. **FOLLOW** the naming convention: `{agent_name}_agent.py` and `{agent_name}_mcp.py`
5. **TEST** each component independently before integration

This modular pattern ensures consistency, maintainability, and easy addition of new agents to the Product Oracle v2 system.
