# New Agent Setup Guide - Product Oracle v2

**Last Updated**: October 2025  
**Architecture Version**: v2.0 (Supervisor Multi-Agent Pattern)

This guide provides complete instructions for adding new agents to Product Oracle v2, following the modern architecture patterns established across HubSpot, Jira, Slack, and Pendo agents.

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture Principles](#architecture-principles)
3. [Core Components](#core-components)
4. [Quick Start Checklist](#quick-start-checklist)
5. [Step 1: Create MCP Server](#step-1-create-mcp-server)
6. [Step 2: Create Agent Implementation](#step-2-create-agent-implementation)
7. [Step 3: Integrate with Supervisor](#step-3-integrate-with-supervisor)
8. [Component Deep Dives](#component-deep-dives)
9. [Testing & Verification](#testing--verification)
10. [Common Patterns Reference](#common-patterns-reference)
11. [Troubleshooting](#troubleshooting)

---

## Overview

Product Oracle v2 uses a **Supervisor Multi-Agent Architecture** where specialized agents investigate different business data sources. Each agent follows an identical modular pattern ensuring consistency, maintainability, and seamless integration.

### What You'll Build

Each agent consists of three components:
1. **MCP Server** - Handles external API integration via Model Context Protocol
2. **Agent Implementation** - Defines behavior, prompts, and memory management
3. **Supervisor Integration** - Connects agent to orchestration system

### Modern Agent Capabilities

Today's agents include sophisticated features:
- ✅ Real-time progress tracking for Slack bot updates
- ✅ Intelligent memory management with tool output summarization
- ✅ Tool call limiting with automatic enforcement (10 calls per agent)
- ✅ Dynamic prompts that update with current state
- ✅ Strict data adherence validation
- ✅ Agent progress event streaming
- ✅ Automatic start/completion tracking
- ✅ Sync/async context compatibility

---

## Architecture Principles

### Key Design Patterns

1. **Shared State Schema** - All agents use `OverallState` for seamless data flow
2. **Structured Output** - Agents return `AgentTaskCompletion` for validation
3. **Memory Management** - Custom hooks manage large outputs and enforce limits
4. **Progress Tracking** - Event streaming keeps users informed
5. **Supervisor Compatibility** - Special build functions handle async contexts

### Data Flow

```
User Query → Supervisor → Agent Selection → Agent Execution → Findings → Supervisor → Next Agent or Report
```

Each agent:
- Receives full investigation context from supervisor
- Executes tool calls within limit (10 max)
- Emits progress events for real-time updates
- Returns structured findings with confidence scores
- Hands back control to supervisor

---

## Core Components

Every agent MUST implement these six components:

### 1. Agent Progress Tracking

```python
AGENT_NAME = "your_agent"

def _emit_agent_start(state: Dict[str, Any]):
    """Emit agent start event for Slack bot progress updates"""
    # Implementation details in Component Deep Dives

def _emit_agent_completion(state: Dict[str, Any]):
    """Emit agent completion event with findings summary"""
    # Implementation details in Component Deep Dives
```

**Purpose**: Real-time progress updates in Slack bot interface

### 2. Memory Management Hook

```python
async def custom_memory_management_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
    """
    - Dict-based tool call counting with auto-reset detection
    - 10 tool call limit enforcement
    - Large output summarization (>2500 tokens)
    - Start event emission on first call
    """
    # Implementation details in Component Deep Dives
```

**Purpose**: Manages context window, enforces tool limits, emits start events

### 3. Dynamic Prompt System

```python
def create_agent_prompt():
    """Returns dynamic prompt function that injects real-time state"""
    
    def dynamic_prompt(state: Dict[str, Any], config: RunnableConfig) -> list[AnyMessage]:
        """Updates prompt with tool call count and efficiency warnings"""
        # Implementation details in Component Deep Dives
    
    return dynamic_prompt
```

**Purpose**: Context-aware prompts that update with current tool usage

### 4. Agent Build Function

```python
async def build_your_agent(llm=None):
    """Build complete agent subgraph with all features"""
    # Implementation details in Component Deep Dives
```

**Purpose**: Assembles agent with LLM, tools, hooks, and configuration

### 5. Supervisor-Compatible Builder

```python
def build_your_supervisor_compatible_agent():
    """Handles both sync and async contexts for supervisor integration"""
    # Implementation details in Component Deep Dives
```

**Purpose**: Ensures agent works in supervisor's execution context

### 6. Post-Model Completion Hook

```python
def post_model_completion_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
    """Emit completion event after structured response generated"""
    _emit_agent_completion(state)
    return state
```

**Purpose**: Signals agent completion with findings to Slack bot

---

## Quick Start Checklist

Before starting:
- [ ] MCP server configuration details (command, args, transport type)
- [ ] API credentials for your service
- [ ] Understanding of data source capabilities
- [ ] Test access to external service API

Implementation steps:
- [ ] Create MCP server file: `src/mcp_servers/{agent_name}_mcp.py`
- [ ] Create agent file: `src/agents/{agent_name}_agent.py`
- [ ] Update supervisor: `src/subgraphs/supervisor.py`
- [ ] Test MCP tools load successfully
- [ ] Test agent builds without errors
- [ ] Verify supervisor integration
- [ ] Test in LangGraph Studio

---

## Step 1: Create MCP Server

**File**: `src/mcp_servers/{agent_name}_mcp.py`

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

load_dotenv()


def create_sync_compatible_tool(async_tool) -> StructuredTool:
    """
    Wrap an async-only MCP tool to support both sync and async invocation.
    
    CRITICAL: This wrapper is REQUIRED for LangGraph compatibility.
    LangGraph's create_react_agent expects tools that support synchronous invocation.
    
    Args:
        async_tool: The original async MCP tool
        
    Returns:
        StructuredTool: A wrapped tool that supports both sync and async invocation
    """
    
    def sync_wrapper(**kwargs) -> Any:
        """Synchronous wrapper that internally runs the async tool."""
        try:
            return asyncio.run(async_tool.ainvoke(kwargs))
        except RuntimeError as e:
            if "asyncio.run() cannot be called from a running event loop" in str(e):
                # Create new thread to run async function
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(asyncio.run, async_tool.ainvoke(kwargs))
                    return future.result(timeout=30)
            raise
    
    async def async_wrapper(**kwargs) -> Any:
        """Async wrapper that directly calls the original async tool."""
        return await async_tool.ainvoke(kwargs)
    
    input_schema = getattr(async_tool, 'args_schema', None) or \
                   getattr(async_tool, 'input_schema', None) or \
                   create_model(f"{async_tool.name}Input", **{})
    
    wrapped_tool = StructuredTool(
        name=async_tool.name,
        description=async_tool.description,
        func=sync_wrapper,
        coroutine=async_wrapper,
        args_schema=input_schema,
    )
    
    return wrapped_tool


async def setup_mcp_tools() -> List[StructuredTool]:
    """
    Configure MCP client and retrieve tools for {Service} operations.
    
    Returns:
        List[StructuredTool]: List of sync-compatible MCP tools
    """
    
    # Configure authentication if needed
    # api_token = os.getenv("{SERVICE}_API_TOKEN")
    # if not api_token:
    #     print("Warning: {SERVICE}_API_TOKEN not found in environment")
    #     return []
    
    client = MultiServerMCPClient(
        {
            "{agent_name}_server": {
                "command": "npx",
                "args": ["-y", "@your-org/mcp-server"],  # Update with actual package
                "transport": "stdio",  # or "sse" for SSE-based servers
                # Add environment variables if needed:
                # "env": {"API_TOKEN": api_token},
            }
        }
    )
    
    try:
        async_mcp_tools = await client.get_tools()
        print(f"Successfully loaded {len(async_mcp_tools)} {Agent Name} MCP tools")
        
        sync_compatible_tools = []
        for tool in async_mcp_tools:
            wrapped_tool = create_sync_compatible_tool(tool)
            sync_compatible_tools.append(wrapped_tool)
        
        print(f"Wrapped {len(sync_compatible_tools)} tools for sync compatibility")
        return sync_compatible_tools
        
    except Exception as e:
        print(f"Error loading {Agent Name} MCP tools: {e}")
        return []  # Return empty list as fallback


def setup_mcp_tools_sync() -> List[StructuredTool]:
    """
    Synchronous wrapper for setup_mcp_tools to handle async context conflicts.
    
    This function is used when the agent is built within a running event loop
    (common in supervisor integration).
    """
    import asyncio
    
    try:
        loop = asyncio.get_running_loop()
        # Already in async context - need special handling
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(asyncio.run, setup_mcp_tools())
            return future.result(timeout=30)
    except RuntimeError:
        # No running loop - safe to use asyncio.run
        return asyncio.run(setup_mcp_tools())
```

### Real Examples

#### Example 1: Jira (SSE Transport, No Auth)

```python
client = MultiServerMCPClient(
    {
        "atlassian": {
            "command": "npx",
            "args": ["-y", "mcp-remote", "https://mcp.atlassian.com/v1/sse"],
            "transport": "sse",
        }
    }
)
```

#### Example 2: HubSpot (STDIO Transport, With Auth)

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

### Key Requirements

✅ **MUST HAVE**: Sync-compatible wrapper - Required for LangGraph  
✅ **MUST HAVE**: `setup_mcp_tools_sync()` function for supervisor integration  
✅ **MUST HAVE**: Graceful error handling - Return empty list on failure  
✅ **MUST HAVE**: Logging - Print tool loading status for debugging

---

## Step 2: Create Agent Implementation

**File**: `src/agents/{agent_name}_agent.py`

### Complete Template

```python
"""
{Agent Name} Agent Implementation
Specialized agent for investigating {data source description}.
"""

from typing import Annotated, TypedDict, Dict, List, Optional, Any
from datetime import datetime, timezone
from langchain_core.messages import AnyMessage, ToolMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent
from langchain_core.messages.utils import count_tokens_approximately
from langgraph.config import get_stream_writer
from pydantic import BaseModel, Field

# Import state schemas
from src.state_schemas import OverallState, AgentTaskCompletion, ToolOutputSummary

# Import MCP tools
from src.mcp_servers.{agent_name}_mcp import setup_mcp_tools


# ========== Agent Progress Tracking ==========

AGENT_NAME = "{agent_name}"

def _emit_agent_start(state: Dict[str, Any]):
    """Emit agent start event (only once per agent run)."""
    try:
        agent_history = state.get('agent_progress_history', [])
        if agent_history is None:
            agent_history = []
        
        has_start_event = any(
            entry.get('agent_name') == AGENT_NAME and 'findings' not in entry
            for entry in agent_history
        )
        
        if not has_start_event:
            writer = get_stream_writer()
            if writer:
                writer({
                    'type': 'agent_progress',
                    'agent_name': AGENT_NAME,
                    'status': f'Reviewing {AGENT_NAME.capitalize()} data',
                    'timestamp': datetime.now(timezone.utc).isoformat()
                })
                print(f"[{AGENT_NAME.upper()}] Emitted start event")
    except Exception as e:
        print(f"Warning: Could not emit agent start event: {e}")


def _emit_agent_completion(state: Dict[str, Any]):
    """Emit agent completion event with findings summary."""
    try:
        structured_response = state.get('structured_response')
        if not structured_response:
            return
        
        if hasattr(structured_response, 'model_dump'):
            agent_completion = structured_response.model_dump()
        elif hasattr(structured_response, 'dict'):
            agent_completion = structured_response.dict()
        else:
            agent_completion = structured_response
        
        findings_summary = agent_completion.get('findings_summary', '')
        
        if findings_summary:
            truncated_findings = findings_summary[:200] + "..." if len(findings_summary) > 200 else findings_summary
        else:
            truncated_findings = "Investigation completed"
        
        writer = get_stream_writer()
        if writer:
            writer({
                'type': 'agent_progress',
                'agent_name': AGENT_NAME,
                'status': f'Done reviewing {AGENT_NAME.capitalize()} data',
                'findings': truncated_findings,
                'timestamp': datetime.now(timezone.utc).isoformat()
            })
            print(f"[{AGENT_NAME.upper()}] Emitted completion event with findings")
    except Exception as e:
        print(f"Warning: Could not emit agent completion event: {e}")


# ========== Memory Management Configuration ==========

async def custom_memory_management_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
    """
    Custom pre_model_hook to manage large tool outputs and enforce tool call limits.
    
    Features:
    - Dict-based tool counting with agent name as key (auto-reset detection)
    - Enforces 10 tool call limit per agent
    - Summarizes tool outputs over 2500 tokens
    - Emits agent start event on first execution
    """
    messages = state.get("messages", [])
    AGENT_NAME = "{agent_name}"
    TOOL_CALL_LIMIT = 10
    
    # Initialize or check tool call counter dict
    if state.get("tool_call_count") is None:
        state["tool_call_count"] = {AGENT_NAME: 0}
        print(f"[{AGENT_NAME}] Initializing tool_call_count: {state['tool_call_count']}")
        _emit_agent_start(state)
    else:
        # Check if a different agent was running (auto-reset detection)
        current_agent_key = list(state["tool_call_count"].keys())[0]
        if current_agent_key != AGENT_NAME:
            state["tool_call_count"] = {AGENT_NAME: 0}
            print(f"[{AGENT_NAME}] Detected agent switch from '{current_agent_key}' - resetting tool_call_count")
            _emit_agent_start(state)
    
    if not messages:
        return state
    
    last_message = messages[-1]
    
    # Check if a tool was just called
    if isinstance(last_message, ToolMessage):
        # Increment counter
        state["tool_call_count"][AGENT_NAME] = state["tool_call_count"].get(AGENT_NAME, 0) + 1
        current_count = state["tool_call_count"][AGENT_NAME]
        
        print(f"[{AGENT_NAME}] Tool call #{current_count} completed")
        
        # Check if limit reached
        if current_count >= TOOL_CALL_LIMIT:
            limit_msg = HumanMessage(
                content=f"TOOL CALL LIMIT REACHED: You have reached the maximum of {TOOL_CALL_LIMIT} tool calls. "
                        "You must now provide your final findings and complete the task WITHOUT making any more tool calls. "
                        "Summarize what you've discovered and provide your conclusions based on the data gathered so far."
            )
            state["messages"] = messages + [limit_msg]
            print(f"[{AGENT_NAME}] LIMIT REACHED - injecting completion message")
            return state
        
        # Check if output needs summarization
        content = last_message.content if isinstance(last_message.content, str) else str(last_message.content)
        token_count = count_tokens_approximately(content)
        
        if token_count <= 2500:
            return state
    else:
        return state
    
    try:
        # Get context for summarization
        context_messages = messages[-5:] if len(messages) >= 5 else messages
        context_str = "\n".join([
            f"{msg.__class__.__name__}: {msg.content[:500] if hasattr(msg, 'content') else str(msg)[:500]}" 
            for msg in context_messages[:-1]
        ])
        
        # Use chunked summarization utility
        from src.utils.summarization import summarize_large_content
        
        tool_name = last_message.name if hasattr(last_message, 'name') else 'Unknown'
        formatted_summary = await summarize_large_content(
            content=content,
            context_str=context_str,
            tool_name=tool_name,
            agent_type=AGENT_NAME
        )
        
        # Modify message content in-place
        last_message.content = formatted_summary
        return state
        
    except Exception as e:
        print(f"Warning: Tool output summarization failed: {e}. Proceeding with original message.")
        return state


# ========== Dynamic Prompt System ==========

def create_agent_prompt():
    """
    Create dynamic {Agent}-specific investigation prompt with real-time state injection.

    Returns:
        Callable: Dynamic prompt function that updates with tool call count
    """
    
    def dynamic_prompt(state: Dict[str, Any], config: RunnableConfig) -> list[AnyMessage]:
        """Dynamic prompt that injects tool call count and efficiency warnings."""
        AGENT_NAME = "{agent_name}"
        TOOL_LIMIT = 10
        
        # Get current tool call count
        tool_count_dict = state.get("tool_call_count", {AGENT_NAME: 0})
        tool_count = tool_count_dict.get(AGENT_NAME, 0)
        remaining = TOOL_LIMIT - tool_count
        
        # Build efficiency message
        efficiency_message = f"""
## TOOL CALL EFFICIENCY REQUIREMENT:
- Maximum tool calls allowed: {TOOL_LIMIT}
- Tool calls made so far: {tool_count}/{TOOL_LIMIT}
- Remaining calls: {remaining}"""
        
        # Add warnings as limit approaches
        if tool_count == TOOL_LIMIT - 1:
            efficiency_message += "\n⚠️ FINAL TOOL CALL: This is your LAST tool call. Make it count!"
        elif tool_count >= TOOL_LIMIT - 2:
            efficiency_message += f"\n⚠️ APPROACHING LIMIT: Only {remaining} calls left. Be extremely selective."
        elif tool_count >= TOOL_LIMIT:
            efficiency_message += "\n❌ LIMIT REACHED: Do NOT make any more tool calls. Provide findings now."
        
        # Print for debugging
        print(f"[{AGENT_NAME}] Dynamic prompt injection - Call #{tool_count + 1}, Remaining: {remaining}")
        
        # Base prompt - CUSTOMIZE THIS FOR YOUR AGENT
        base_prompt = f"""You are a specialized {Agent Name} investigation agent working as part of a multi-agent system.

{efficiency_message}

## 🚨 STRICT DATA ADHERENCE REQUIREMENT:
⚠️ CRITICAL: You MUST base ALL findings, metrics, and insights EXCLUSIVELY on data retrieved from your tool calls. DO NOT:
- Generate specific percentages, dollar amounts, or metrics not found in tool outputs
- Make business impact inferences beyond what the data explicitly shows  
- Create correlation statements without direct evidence
- Invent user counts, trend percentages, or performance metrics
- Extrapolate conclusions not directly supported by retrieved data

✅ REQUIRED: Only state what your tool calls explicitly returned. Use phrases like "data shows..." or "tool results indicate..." when referencing findings. When data is incomplete or unclear, acknowledge the limitation rather than filling gaps with assumptions.

TRANSPARENCY RULE: Every insight you provide must be traceable to specific tool call results in your investigation.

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
- If you find yourself going in a loop after 2-3 attempts, end execution without more tool calls
- When asked to find information, aggregate all related data
- Focus on actionable insights rather than raw data dumps
- NEVER USE ANY WRITE/UPDATE TOOLS - read-only operations only
- ALWAYS INCLUDE LINKS TO DATA WHEN POSSIBLE
Remember: Be objective. Don't make assumptions without evidence. No hyperbole.
"""
        
        return [{"role": "system", "content": base_prompt}] + state.get("messages", [])
    
    return dynamic_prompt


# ========== Agent Build Functions ==========

async def build_{agent_name}_agent(llm=None):
    """
    Build the complete {Agent Name} agent subgraph with all features.

    Args:
        llm: Optional language model instance

    Returns:
        Agent subgraph configured for {Service} investigations
    """
    
    if llm is None:
        from src.llm_factory import create_llm
        llm = create_llm(model_name="claude-sonnet-4-5-20250929")
    
    # Load MCP tools
    mcp_tools = await setup_mcp_tools()
    
    # Post-model hook for completion events
    def post_model_completion_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
        """Emit agent completion event after structured response generated."""
        _emit_agent_completion(state)
        return state
    
    # Create the agent
    agent = create_react_agent(
        model=llm,
        tools=mcp_tools,
        state_schema=OverallState,
        pre_model_hook=custom_memory_management_hook,
        post_model_hook=post_model_completion_hook,
        prompt=create_agent_prompt(),
        response_format=AgentTaskCompletion,
        name="{agent_name}_agent",
    )
    
    return agent


def build_{agent_name}_supervisor_compatible_agent():
    """
    Build agent that integrates properly with supervisor architecture.
    Handles both sync and async contexts appropriately.

    Returns:
        Agent subgraph ready for supervisor integration
    """
    import asyncio
    
    try:
        # Check if there's a running event loop
        loop = asyncio.get_running_loop()
        # We're in async context - use synchronous tool setup
        print("[{Agent Name} Agent] Detected running event loop - using synchronous tool setup")
        
        from src.mcp_servers.{agent_name}_mcp import setup_mcp_tools_sync
        from src.llm_factory import create_llm
        from langgraph.prebuilt import create_react_agent
        
        llm = create_llm(model_name="claude-sonnet-4-5-20250929")
        
        print("[{Agent Name} Agent] Loading MCP tools synchronously...")
        mcp_tools = setup_mcp_tools_sync()
        
        if mcp_tools:
            print(f"[{Agent Name} Agent] Successfully loaded {len(mcp_tools)} MCP tools")
        else:
            print("[{Agent Name} Agent] WARNING: No MCP tools loaded - agent will have limited functionality")
        
        def post_model_completion_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
            _emit_agent_completion(state)
            return state
        
        agent = create_react_agent(
            model=llm,
            tools=mcp_tools,
            state_schema=OverallState,
            pre_model_hook=custom_memory_management_hook,
            post_model_hook=post_model_completion_hook,
            prompt=create_agent_prompt(),
            response_format=AgentTaskCompletion,
            name="{agent_name}_agent",
        )
        
        print("[{Agent Name} Agent] Agent created successfully")
        return agent
        
    except RuntimeError:
        # No event loop running - safe to use asyncio.run()
        print("[{Agent Name} Agent] No event loop detected - using asyncio.run()")
        agent = asyncio.run(build_{agent_name}_agent())
        return agent
```

### Key Requirements

✅ **MUST HAVE**: All 6 core components (progress tracking, memory hook, dynamic prompt, etc.)  
✅ **MUST HAVE**: Dict-based tool counting: `{agent_name: count}`  
✅ **MUST HAVE**: 10 tool call limit enforcement  
✅ **MUST HAVE**: Strict data adherence section in prompt  
✅ **MUST HAVE**: Both build functions (async and supervisor-compatible)  
✅ **MUST HAVE**: Progress event emissions (start and completion)

---

## Step 3: Integrate with Supervisor

**File**: `src/subgraphs/supervisor.py`

### Integration Steps

1. **Add Import**

```python
from src.agents.{agent_name}_agent import build_{agent_name}_supervisor_compatible_agent
```

2. **Build Agent**

```python
# Build your new agent
{agent_name}_agent = build_{agent_name}_supervisor_compatible_agent()

# Compile if needed
if hasattr({agent_name}_agent, "compile"):
    {agent_name}_agent = {agent_name}_agent.compile()
```

3. **Add to Agents List**

```python
agents = [
    hubspot_agent,
    jira_agent,
    slack_agent,
    {agent_name}_agent,  # Add your new agent here
]
```

### Complete Example

```python
try:
    # Import all agents
    from src.agents.hubspot_agent import build_hubspot_supervisor_compatible_agent
    from src.agents.jira_agent import build_jira_supervisor_compatible_agent
    from src.agents.slack_agent import build_slack_supervisor_compatible_agent
    from src.agents.pendo_agent import build_pendo_supervisor_compatible_agent
    from src.agents.your_agent import build_your_supervisor_compatible_agent  # NEW
    
    # Build existing agents
    hubspot_agent = build_hubspot_supervisor_compatible_agent()
    if hasattr(hubspot_agent, "compile"):
        hubspot_agent = hubspot_agent.compile()
    
    jira_agent = build_jira_supervisor_compatible_agent()
    if hasattr(jira_agent, "compile"):
        jira_agent = jira_agent.compile()
    
    slack_agent = build_slack_supervisor_compatible_agent()
    if hasattr(slack_agent, "compile"):
        slack_agent = slack_agent.compile()
    
    pendo_agent = build_pendo_supervisor_compatible_agent()
    if hasattr(pendo_agent, "compile"):
        pendo_agent = pendo_agent.compile()
    
    # Build your new agent
    your_agent = build_your_supervisor_compatible_agent()  # NEW
    if hasattr(your_agent, "compile"):
        your_agent = your_agent.compile()
    
    # Add to agents list
    agents = [
        hubspot_agent,
        jira_agent,
        slack_agent,
        pendo_agent,
        your_agent,  # NEW
    ]
    
except ImportError as e:
    print(f"Warning: Could not import agent: {e}")
    # Handle gracefully
```

---

## Component Deep Dives

### Progress Tracking System

**Purpose**: Enable real-time Slack bot updates showing which agent is currently working.

**Implementation Details**:

```python
def _emit_agent_start(state: Dict[str, Any]):
    """
    Emits start event ONCE per agent execution.
    
    How it works:
    1. Checks agent_progress_history for existing start event
    2. If no start event found, emits one via get_stream_writer()
    3. Includes agent name, status message, and timestamp
    
    Why dict check: Prevents duplicate start events if agent is called multiple times
    """
    try:
        agent_history = state.get('agent_progress_history', [])
        if agent_history is None:
            agent_history = []
        
        # Check if start event already exists for this agent
        has_start_event = any(
            entry.get('agent_name') == AGENT_NAME and 'findings' not in entry
            for entry in agent_history
        )
        
        if not has_start_event:
            writer = get_stream_writer()
            if writer:
                writer({
                    'type': 'agent_progress',
                    'agent_name': AGENT_NAME,
                    'status': f'Reviewing {AGENT_NAME.capitalize()} data',
                    'timestamp': datetime.now(timezone.utc).isoformat()
                })
    except Exception as e:
        print(f"Warning: Could not emit agent start event: {e}")
```

**Completion Event**:

```python
def _emit_agent_completion(state: Dict[str, Any]):
    """
    Emits completion event with findings summary.
    
    How it works:
    1. Extracts structured_response from state (AgentTaskCompletion model)
    2. Gets findings_summary field
    3. Truncates to 200 characters for Slack display
    4. Emits via get_stream_writer() with findings
    
    Why truncate: Slack message limits and readability
    """
    structured_response = state.get('structured_response')
    findings_summary = structured_response.get('findings_summary', '')
    
    if findings_summary:
        truncated = findings_summary[:200] + "..." if len(findings_summary) > 200 else findings_summary
    else:
        truncated = "Investigation completed"
    
    writer = get_stream_writer()
    if writer:
        writer({
            'type': 'agent_progress',
            'agent_name': AGENT_NAME,
            'status': f'Done reviewing {AGENT_NAME.capitalize()} data',
            'findings': truncated,
            'timestamp': datetime.now(timezone.utc).isoformat()
        })
```

### Memory Management Hook

**Purpose**: Intelligent context window management and tool call limiting.

**Key Features**:

1. **Dict-Based Tool Counting**
   ```python
   state["tool_call_count"] = {agent_name: count}
   ```
   - Single key dict identifies current agent
   - Auto-detects agent switches by comparing keys
   - Resets counter when different agent detected

2. **Tool Call Limit Enforcement**
   - Hard limit: 10 tool calls per agent
   - Injects completion message when limit reached
   - Prevents infinite loops and excessive API usage

3. **Large Output Summarization**
   - Monitors token count of tool outputs
   - Summarizes outputs over 2500 tokens
   - Preserves critical information while reducing context

4. **Start Event Emission**
   - Emits start event on first tool call
   - Integrated into memory hook for automatic triggering

**Why This Pattern**:
- **Auto-Reset**: No manual counter management needed
- **Context Safety**: Prevents context window overflow
- **Cost Control**: Limits API usage per agent
- **User Feedback**: Automatic progress tracking

### Dynamic Prompt System

**Purpose**: Real-time prompt updates reflecting current tool usage state.

**How It Works**:

1. **Function Factory Pattern**
   ```python
   def create_agent_prompt():
       def dynamic_prompt(state, config):
           # Access current state
           # Build prompt with current info
           return prompt_messages
       return dynamic_prompt
   ```

2. **State Injection**
   - Reads `tool_call_count` from state
   - Calculates remaining calls
   - Injects efficiency warnings

3. **Warning Escalation**
   - 8-10 calls: "Approaching limit" warning
   - 9 calls: "Final call" alert
   - 10+ calls: "Limit reached" stop command

**Benefits**:
- Agent always knows current constraints
- No hardcoded prompt updates needed
- Warnings prevent wasted tool calls

### Supervisor-Compatible Builder

**Purpose**: Handle async context conflicts during supervisor integration.

**The Problem**:
```python
# This fails if already in event loop:
agent = asyncio.run(build_agent())  # RuntimeError!
```

**The Solution**:
```python
def build_agent_supervisor_compatible():
    try:
        loop = asyncio.get_running_loop()
        # Detected loop - use sync tool setup
        mcp_tools = setup_mcp_tools_sync()
        agent = create_react_agent(...)
        return agent
    except RuntimeError:
        # No loop - safe to use asyncio.run
        return asyncio.run(build_agent())
```

**Why This Works**:
- Detects execution context
- Uses appropriate async pattern
- Prevents event loop conflicts
- Works in both dev and production

---

## Testing & Verification

### Phase 1: MCP Tools Testing

**Create Test Script**: `test_{agent_name}_mcp.py`

```python
import asyncio
from src.mcp_servers.{agent_name}_mcp import setup_mcp_tools

async def test_mcp():
    print("Testing MCP tool loading...")
    tools = await setup_mcp_tools()
    
    if not tools:
        print("❌ No tools loaded - check credentials and MCP config")
        return False
    
    print(f"✅ Loaded {len(tools)} tools")
    print("\nAvailable tools:")
    for tool in tools:
        print(f"  - {tool.name}")
        print(f"    Description: {tool.description[:80]}...")
    
    return True

if __name__ == "__main__":
    success = asyncio.run(test_mcp())
    exit(0 if success else 1)
```

**Expected Output**:
```
Testing MCP tool loading...
✅ Loaded 15 tools

Available tools:
  - get_something
    Description: Retrieves something from the service...
  - search_items
    Description: Searches for items matching criteria...
```

### Phase 2: Agent Build Testing

**Create Test Script**: `test_{agent_name}_agent.py`

```python
from src.agents.{agent_name}_agent import build_{agent_name}_supervisor_compatible_agent

def test_agent_build():
    print("Testing agent build...")
    
    try:
        agent = build_{agent_name}_supervisor_compatible_agent()
        print("✅ Agent built successfully")
        print(f"Agent type: {type(agent)}")
        
        # Check agent has required attributes
        if hasattr(agent, 'nodes'):
            print(f"Agent nodes: {list(agent.nodes.keys())}")
        
        return True
        
    except Exception as e:
        print(f"❌ Agent build failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_agent_build()
    exit(0 if success else 1)
```

**Expected Output**:
```
Testing agent build...
[Your Agent] Detected running event loop - using synchronous tool setup
[Your Agent] Loading MCP tools synchronously...
Successfully loaded 15 Your Agent MCP tools
Wrapped 15 tools for sync compatibility
[Your Agent] Successfully loaded 15 MCP tools
[Your Agent] Agent created successfully
✅ Agent built successfully
```

### Phase 3: Supervisor Integration Testing

**Check Supervisor Build**: 

```bash
cd /Users/joshnelson/Desktop/product-oracle-2
python -c "from src.subgraphs.supervisor import build_supervisor_subgraph; g = build_supervisor_subgraph(); print('✅ Supervisor builds with new agent')"
```

**Expected**: No errors, confirmation message

### Phase 4: LangGraph Studio Testing

1. **Open LangGraph Studio**
2. **Load your project**
3. **Verify agent appears in graph visualization**
4. **Check connections**:
   - Supervisor → Your Agent
   - Your Agent → Tools node
   - Your Agent → Supervisor
5. **Test simple query**:
   - Create test query targeting your agent
   - Verify agent is selected by supervisor
   - Check tool calls execute
   - Verify structured output returned

**Example Test Query**:
```
"What [specific data] can you find in [your service]?"
```

### Phase 5: Integration Testing

**Run Full Investigation**:

```bash
# Via Slack bot (if deployed)
/investigate What information can you find about X in [your service]?

# Or via Python
python src/main.py
```

**What to Check**:
- ✅ Agent selected by supervisor when appropriate
- ✅ Progress events appear in Slack
- ✅ Tool calls execute successfully
- ✅ Findings returned with confidence scores
- ✅ Memory management works (no context errors)
- ✅ Tool limit enforced (stops at 10 calls)

---

## Common Patterns Reference

### Quick Copy-Paste Snippets

#### MCP Server with Authentication

```python
api_token = os.getenv("YOUR_SERVICE_API_TOKEN")
if not api_token:
    print("Warning: YOUR_SERVICE_API_TOKEN not found")
    return []

client = MultiServerMCPClient({
    "your_server": {
        "command": "npx",
        "args": ["-y", "@your-org/mcp-server"],
        "transport": "stdio",
        "env": {"API_TOKEN": api_token},
    }
})
```

#### Agent Name Constants

```python
AGENT_NAME = "your_agent"  # Used in all logging and events
TOOL_CALL_LIMIT = 10      # Standard limit across all agents
TOKEN_THRESHOLD = 2500     # Standard summarization threshold
```

#### Prompt Customization Areas

Only customize these sections in `dynamic_prompt()`:

```python
# 1. Service description
"""You are a specialized {Your Service} investigation agent..."""

# 2. Data specialization
"""## {AGENT} DATA SPECIALIZATION:
You have access to {Service} data including:
- {Your specific data types}
- {Your specific capabilities}
"""

# 3. Investigation guidelines
"""## INVESTIGATION GUIDELINES:
1. {Your specific guideline}
2. {Your specific guideline}
"""

# 4. Best practices
"""## BEST PRACTICES:
- {Your specific practice}
- {Your specific practice}
"""

# DO NOT MODIFY:
# - Strict data adherence section
# - Efficiency message injection
# - Tool call count logic
# - Custom instructions template
```

#### Error Handling Pattern

```python
try:
    # Your operation
    result = await some_async_operation()
    return result
except Exception as e:
    print(f"Warning: Operation failed: {e}")
    return []  # Or appropriate fallback
```

---

## Troubleshooting

### Issue: "No MCP tools loaded"

**Symptoms**:
```
Warning: YOUR_SERVICE_API_TOKEN not found in environment
Successfully loaded 0 tools
```

**Solutions**:
1. Check `.env` file has correct token variable
2. Verify token variable name matches code
3. Test MCP server manually:
   ```bash
   npx -y @your-org/mcp-server
   ```
4. Check MCP server package is accessible

### Issue: "Transport 'X' not supported"

**Symptoms**:
```
Error loading tools: Transport 'xyz' not supported
```

**Solutions**:
1. Verify transport type: `stdio`, `sse`, or `http`
2. Check MCP server documentation for correct transport
3. Common patterns:
   - `stdio`: Most Node.js MCP servers
   - `sse`: Cloud-hosted MCP endpoints
   - `http`: REST API-based servers

### Issue: "RuntimeError: asyncio.run() cannot be called"

**Symptoms**:
```
RuntimeError: asyncio.run() cannot be called from a running event loop
```

**Solutions**:
1. Use `setup_mcp_tools_sync()` instead of `setup_mcp_tools()`
2. Ensure `build_supervisor_compatible_agent()` is being used
3. Check the sync/async detection pattern is implemented:
   ```python
   try:
       loop = asyncio.get_running_loop()
       # Use sync pattern
   except RuntimeError:
       # Use async pattern
   ```

### Issue: Agent not selected by supervisor

**Symptoms**:
- Investigation completes without calling your agent
- Supervisor skips directly to other agents

**Solutions**:
1. **Add agent specialization to supervisor prompt**
   - Edit `src/subgraphs/supervisor.py`
   - Add your agent's capabilities to agent descriptions
2. **Test with direct queries**
   - Use queries that explicitly mention your service
   - Example: "What data is in [Your Service] about X?"
3. **Check agent name in agents list**
   - Verify agent added to supervisor's agents list
   - Check agent name matches expected format

### Issue: "Tool call limit reached" too quickly

**Symptoms**:
```
[AGENT] LIMIT REACHED - injecting completion message
```
After only 2-3 tool calls

**Possible Causes**:
1. Counter not resetting between agents
2. Dict key mismatch in tool counting
3. Tool counter initialized incorrectly

**Solutions**:
1. Check `AGENT_NAME` constant matches throughout file
2. Verify dict-based counting pattern:
   ```python
   state["tool_call_count"] = {AGENT_NAME: 0}
   ```
3. Add debug logging to see counter values
4. Ensure auto-reset detection is working

### Issue: Progress events not appearing in Slack

**Symptoms**:
- No "Reviewing X data" messages
- No completion messages with findings

**Solutions**:
1. **Check event emission in hooks**
   - Verify `_emit_agent_start()` called in memory hook
   - Verify `_emit_agent_completion()` called in post-model hook
2. **Check get_stream_writer()**
   - Should not return None
   - If None, events won't be emitted
3. **Test with prints**
   - Add print statements to verify functions are called
   - Check console output for event messages

### Issue: "Structured output validation failed"

**Symptoms**:
```
ValidationError: 1 validation error for AgentTaskCompletion
```

**Solutions**:
1. Check `response_format=AgentTaskCompletion` in `create_react_agent()`
2. Verify prompt asks for required fields
3. Import correct schema: `from src.state_schemas import AgentTaskCompletion`
4. Check AgentTaskCompletion has all required fields

### Issue: Context window overflow

**Symptoms**:
```
Error: Context length exceeded
```

**Solutions**:
1. Verify summarization hook is active
2. Check token threshold (2500 is standard)
3. Ensure summarization utility is imported:
   ```python
   from src.utils.summarization import summarize_large_content
   ```
4. Add debug logging to see when summarization triggers

### Issue: Agent compilation fails

**Symptoms**:
```
AttributeError: 'CompiledGraph' object has no attribute 'compile'
```

**Solutions**:
1. Check if agent is already compiled
2. Add conditional compilation:
   ```python
   if hasattr(agent, "compile"):
       agent = agent.compile()
   ```
3. Agent might be a CompiledGraph already - use as-is

---

## Summary Checklist

Creating a new agent:

**MCP Server** (`src/mcp_servers/{agent_name}_mcp.py`):
- [x] Sync-compatible wrapper implemented
- [x] `setup_mcp_tools()` async function
- [x] `setup_mcp_tools_sync()` sync wrapper
- [x] Graceful error handling
- [x] Logging for debugging

**Agent Implementation** (`src/agents/{agent_name}_agent.py`):
- [x] `AGENT_NAME` constant defined
- [x] `_emit_agent_start()` function
- [x] `_emit_agent_completion()` function
- [x] `custom_memory_management_hook()` with all features
- [x] `create_agent_prompt()` with dynamic injection
- [x] `build_{agent_name}_agent()` async function
- [x] `build_{agent_name}_supervisor_compatible_agent()` function
- [x] Post-model completion hook

**Supervisor Integration** (`src/subgraphs/supervisor.py`):
- [x] Import statement added
- [x] Agent built and compiled
- [x] Agent added to agents list

**Testing**:
- [x] MCP tools load successfully
- [x] Agent builds without errors
- [x] Supervisor compiles with new agent
- [x] Agent appears in LangGraph Studio
- [x] Agent executes in test investigation

**Verification**:
- [x] Progress events emit correctly
- [x] Tool call limiting works
- [x] Memory management functions
- [x] Structured output validates
- [x] Integration with supervisor successful

---

## Additional Resources

- **LangGraph Documentation**: https://langchain-ai.github.io/langgraph/
- **MCP Documentation**: https://modelcontextprotocol.io/
- **Project Memory Bank**: `/memory-bank/` directory
- **Existing Agent Examples**:
  - HubSpot: `src/agents/hubspot_agent.py`
  - Jira: `src/agents/jira_agent.py`
  - Slack: `src/agents/slack_agent.py`
  - Pendo: `src/agents/pendo_agent.py`

---

**End of Guide**

This comprehensive guide should enable you to successfully create and integrate new agents into Product Oracle v2 following the modern architecture patterns. All agents should maintain consistency with the established patterns to ensure reliability, maintainability, and seamless integration with the supervisor multi-agent system.
