# Main Orchestration Graph Overview

## Overview

The main orchestration graph is the central coordinator that manages the entire Product Oracle v2 investigation workflow. It orchestrates the execution of all subgraphs (brainstorm, supervisor, report, approval) in a defined sequence with support for revision loops based on user feedback.

### Workflow Sequence
```
START → Brainstorm → Supervisor → Report → Approval → END (if approved)
                                                    ↓
                                                 (if revision needed)
                                                    ↓
                                            Loop back to Brainstorm
```

### Key Responsibilities
1. Initialize and coordinate all subgraphs
2. Manage state transformations between subgraphs
3. Handle the approval revision loop
4. Provide a unified entry point for investigations

## Dependencies

```python
# Standard library
import asyncio
from typing import TypedDict, Annotated, list, str, dict, Optional
import os
from dotenv import load_dotenv

# LangGraph core
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph.message import add_messages

# LangChain
from langchain_core.messages import AnyMessage, HumanMessage, AIMessage
from langchain.chat_models import init_chat_model

# Memory management
from langmem.short_term import RunningSummary

# Subgraph imports (from your implementation files)
from brainstorm_subgraph import build_brainstorm_subgraph
from supervisor_subgraph import build_supervisor_subgraph
from report_subgraph import build_report_subgraph
from approval_subgraph import build_approval_subgraph

# Individual agent imports
from agents.hubspot_agent import build_hubspot_agent
from agents.slack_agent import build_slack_agent
from agents.jira_agent import build_jira_agent
from agents.pendo_agent import build_pendo_agent

# State transformations
from state_transformations import (
    OverallState,
    call_brainstorm_subgraph,
    call_supervisor_subgraph,
    call_report_subgraph,
    call_approval_subgraph,
    merge_context
)
```

## State Schema

The main graph uses `OverallState` as defined in state_transformations_overview.md:

```python
class BaseState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    context: dict[str, RunningSummary]

class OverallState(BaseState):
    user_query: list[str]
    investigation_plan: list[str]
    final_report: list[str]
    selected_agents: list[str]           # From brainstorm subgraph
    agent_summaries: list[str]           # From supervisor subgraph
    agent_call_history: list[str]        # From supervisor subgraph
    investigation_complete: bool          # From supervisor structured output
    approval_status: Optional[str]       # For approval workflow
    user_feedback: Optional[str]         # For approval iterations
```

## Shared Resources

```python
# Load environment variables
load_dotenv()

# Initialize shared LLM instance
llm = init_chat_model(
    model="claude-sonnet-4-20250514",
    temperature=0.1,
    api_key=os.getenv("ANTHROPIC_API_KEY")
)

# Initialize checkpointer for state persistence
checkpointer = MemorySaver()

# Context merge function (imported from state_transformations)
def merge_context(parent_context: dict, child_context: dict) -> dict:
    """Merge context dictionaries preserving RunningSummary objects"""
    merged = parent_context.copy()
    for key, value in child_context.items():
        if key in merged and isinstance(value, RunningSummary):
            if hasattr(value, 'last_updated') and hasattr(merged[key], 'last_updated'):
                merged[key] = value if value.last_updated > merged[key].last_updated else merged[key]
            else:
                merged[key] = value
        else:
            merged[key] = value
    return merged
```

## Subgraph Initialization

```python
# Build all subgraphs with shared resources
def initialize_subgraphs():
    """Initialize all subgraphs with proper configuration"""
    
    # Core subgraphs
    brainstorm_subgraph = build_brainstorm_subgraph(llm=llm, checkpointer=checkpointer)
    supervisor_subgraph = build_supervisor_subgraph(llm=llm, checkpointer=checkpointer)
    report_subgraph = build_report_subgraph(llm=llm, checkpointer=checkpointer)
    approval_subgraph = build_approval_subgraph(llm=llm, checkpointer=checkpointer)
    
    return {
        "brainstorm": brainstorm_subgraph,
        "supervisor": supervisor_subgraph,
        "report": report_subgraph,
        "approval": approval_subgraph
    }

# If agents need async initialization (for MCP tools)
async def initialize_agents():
    """Initialize individual agents asynchronously"""
    
    hubspot_agent = await build_hubspot_agent(llm=llm)
    slack_agent = await build_slack_agent(llm=llm)
    jira_agent = await build_jira_agent(llm=llm)
    pendo_agent = await build_pendo_agent(llm=llm)
    
    return {
        "hubspot": hubspot_agent,
        "slack": slack_agent,
        "jira": jira_agent,
        "pendo": pendo_agent
    }
```

## State Transformation Wrappers

The wrapper functions transform state between the main graph and subgraphs. These are defined in detail in state_transformations_overview.md:

```python
# Example wrapper structure (simplified)
def call_brainstorm_subgraph(state: OverallState) -> dict:
    """Transform OverallState to BrainstormState and back"""
    # Transform input
    brainstorm_input = {
        "messages": state["messages"],
        "user_query": state["user_query"][0] if state["user_query"] else "",
        # ... other transformations
    }
    
    # Invoke subgraph
    result = brainstorm_subgraph.invoke(brainstorm_input)
    
    # Transform output
    return {
        "messages": result["messages"],
        "investigation_plan": [result["investigation_plan"]],
        "selected_agents": result["selected_agents"]
    }

# Similar wrappers for supervisor, report, and approval subgraphs
```

## Main Graph Construction

```python
def build_main_graph(subgraphs: dict, checkpointer):
    """
    Build the main orchestration graph with all subgraphs and approval loop.
    
    Args:
        subgraphs: Dictionary of initialized subgraphs
        checkpointer: Checkpointer for state persistence
        
    Returns:
        Compiled StateGraph ready for execution
    """
    
    # Initialize graph with OverallState schema
    builder = StateGraph(OverallState)
    
    # Create wrapper functions with subgraph closures
    def brainstorm_wrapper(state: OverallState) -> dict:
        return call_brainstorm_subgraph(state, subgraphs["brainstorm"])
    
    def supervisor_wrapper(state: OverallState) -> dict:
        return call_supervisor_subgraph(state, subgraphs["supervisor"])
    
    def report_wrapper(state: OverallState) -> dict:
        return call_report_subgraph(state, subgraphs["report"])
    
    def approval_wrapper(state: OverallState) -> dict:
        return call_approval_subgraph(state, subgraphs["approval"])
    
    # Add nodes (wrapper functions, not direct subgraphs)
    builder.add_node("brainstorm", brainstorm_wrapper)
    builder.add_node("supervisor", supervisor_wrapper)
    builder.add_node("report", report_wrapper)
    builder.add_node("approval", approval_wrapper)
    
    # Define main workflow edges
    builder.add_edge(START, "brainstorm")
    builder.add_edge("brainstorm", "supervisor")
    builder.add_edge("supervisor", "report")
    builder.add_edge("report", "approval")
    
    # Conditional edge for approval loop
    def check_approval(state: OverallState):
        """Route based on approval status"""
        if state.get("approval_status") == "approved":
            return END
        else:
            return "brainstorm"  # Loop back for revision
    
    builder.add_conditional_edges("approval", check_approval)
    
    # Compile with checkpointer and return
    return builder.compile(checkpointer=checkpointer)
```

## Complete main.py Example

```python
"""
main.py - Product Oracle v2 Main Orchestration
"""

import asyncio
import os
from typing import TypedDict, Annotated, list, str, dict, Optional
from dotenv import load_dotenv

# LangGraph imports
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph.message import add_messages

# LangChain imports
from langchain_core.messages import AnyMessage, HumanMessage
from langchain.chat_models import init_chat_model

# Memory management
from langmem.short_term import RunningSummary

# Load environment variables
load_dotenv()

# Configure LangSmith tracing (optional)
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_PROJECT"] = "product-oracle-v2"


# ========== State Schemas ==========

class BaseState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    context: dict[str, RunningSummary]

class OverallState(BaseState):
    user_query: list[str]
    investigation_plan: list[str]
    final_report: list[str]
    selected_agents: list[str]
    agent_summaries: list[str]
    agent_call_history: list[str]
    investigation_complete: bool
    approval_status: Optional[str]
    user_feedback: Optional[str]


# ========== Shared Resources ==========

# Initialize LLM
llm = init_chat_model(
    model="anthropic:claude-3-haiku-20240307",
    temperature=0.7,
    api_key=os.getenv("ANTHROPIC_API_KEY")
)

# Initialize checkpointer
checkpointer = MemorySaver()


# ========== Subgraph Imports and Initialization ==========

from brainstorm_subgraph import build_brainstorm_subgraph
from supervisor_subgraph import build_supervisor_subgraph
from report_subgraph import build_report_subgraph
from approval_subgraph import build_approval_subgraph

# Import wrapper functions
from state_transformations import (
    call_brainstorm_subgraph,
    call_supervisor_subgraph,
    call_report_subgraph,
    call_approval_subgraph,
    merge_context
)

# Initialize subgraphs
brainstorm_subgraph = build_brainstorm_subgraph(llm=llm)
supervisor_subgraph = build_supervisor_subgraph(llm=llm)
report_subgraph = build_report_subgraph(llm=llm)
approval_subgraph = build_approval_subgraph(llm=llm)


# ========== Main Graph Construction ==========

def build_main_graph():
    """Build the main orchestration graph"""
    
    builder = StateGraph(OverallState)
    
    # Wrapper functions that call subgraphs
    def brainstorm_node(state: OverallState) -> dict:
        return call_brainstorm_subgraph(state, brainstorm_subgraph)
    
    def supervisor_node(state: OverallState) -> dict:
        return call_supervisor_subgraph(state, supervisor_subgraph)
    
    def report_node(state: OverallState) -> dict:
        return call_report_subgraph(state, report_subgraph)
    
    def approval_node(state: OverallState) -> dict:
        return call_approval_subgraph(state, approval_subgraph)
    
    # Add nodes
    builder.add_node("brainstorm", brainstorm_node)
    builder.add_node("supervisor", supervisor_node)
    builder.add_node("report", report_node)
    builder.add_node("approval", approval_node)
    
    # Define edges
    builder.add_edge(START, "brainstorm")
    builder.add_edge("brainstorm", "supervisor")
    builder.add_edge("supervisor", "report")
    builder.add_edge("report", "approval")
    
    # Approval loop logic
    def check_approval(state: OverallState):
        if state.get("approval_status") == "approved":
            return END
        else:
            return "brainstorm"
    
    builder.add_conditional_edges("approval", check_approval)
    
    return builder.compile(checkpointer=checkpointer)


# ========== Main Execution ==========

async def main():
    """Main execution function"""
    
    # Build the graph
    graph = build_main_graph()
    
    # Example investigation query
    user_query = "What are our top customer pain points based on recent feedback?"
    
    # Initialize state
    initial_state = {
        "user_query": [user_query],
        "messages": [HumanMessage(content=user_query)],
        "investigation_plan": [],
        "final_report": [],
        "selected_agents": [],
        "agent_summaries": [],
        "agent_call_history": [],
        "investigation_complete": False,
        "approval_status": None,
        "user_feedback": None,
        "context": {}
    }
    
    # Configuration with thread ID for persistence
    config = {
        "configurable": {
            "thread_id": "investigation_001"
        },
        "recursion_limit": 30  # Prevent infinite loops
    }
    
    # Run the investigation
    print(f"Starting investigation: {user_query}")
    print("-" * 50)
    
    try:
        # Execute the graph
        result = await graph.ainvoke(initial_state, config=config)
        
        # Extract and display results
        if result.get("final_report"):
            print("\n=== Investigation Complete ===")
            print(result["final_report"][0])
        else:
            print("\n=== Investigation Failed ===")
            print("No report was generated.")
            
        # Show investigation summary
        print("\n=== Investigation Summary ===")
        print(f"Approval Status: {result.get('approval_status', 'Unknown')}")
        print(f"Agents Used: {', '.join(result.get('selected_agents', []))}")
        print(f"Investigation Complete: {result.get('investigation_complete', False)}")
        
    except Exception as e:
        print(f"\n=== Error During Investigation ===")
        print(f"Error: {str(e)}")
        raise


if __name__ == "__main__":
    # Run the main function
    asyncio.run(main())
```

## Usage Example

### Basic Investigation

```python
# Simple usage
async def run_investigation(query: str):
    """Run a single investigation"""
    
    graph = build_main_graph()
    
    initial_state = {
        "user_query": [query],
        "messages": [HumanMessage(content=query)],
        "investigation_plan": [],
        "final_report": [],
        "selected_agents": [],
        "agent_summaries": [],
        "agent_call_history": [],
        "investigation_complete": False,
        "context": {}
    }
    
    config = {"configurable": {"thread_id": f"inv_{hash(query)}"}}
    
    result = await graph.ainvoke(initial_state, config=config)
    return result["final_report"][0] if result.get("final_report") else None

# Run it
report = await run_investigation("What features are customers requesting most?")
print(report)
```

### Investigation with Streaming

```python
# Stream updates during execution
async def stream_investigation(query: str):
    """Run investigation with streaming updates"""
    
    graph = build_main_graph()
    
    initial_state = {
        "user_query": [query],
        "messages": [HumanMessage(content=query)],
        # ... other fields
    }
    
    config = {"configurable": {"thread_id": "stream_001"}}
    
    # Stream events as they happen
    async for event in graph.astream(initial_state, config=config):
        for node, data in event.items():
            print(f"[{node}]: Processing...")
            if node == "approval" and data.get("approval_status"):
                print(f"  Status: {data['approval_status']}")
    
    # Get final state
    final_state = await graph.aget_state(config)
    return final_state.values.get("final_report")
```

### Resume from Interrupt

```python
# Resume after human-in-the-loop interrupt
async def resume_investigation(thread_id: str, user_input: str):
    """Resume an interrupted investigation with user input"""
    
    graph = build_main_graph()
    config = {"configurable": {"thread_id": thread_id}}
    
    # Resume with Command
    from langgraph.types import Command
    result = await graph.ainvoke(
        Command(resume={"user_input": user_input}),
        config=config
    )
    
    return result
```

## Key Features

### ✅ **Complete Orchestration**
- Coordinates all subgraphs in proper sequence
- Handles state transformations between subgraphs
- Manages the approval revision loop

### ✅ **State Persistence**
- Checkpointer maintains state across interrupts
- Thread-based conversation management
- Resume capability for HIL workflows

### ✅ **Error Handling**
- Graceful subgraph failure handling
- State validation between transformations
- Recursion limit to prevent infinite loops

### ✅ **Production Ready**
- Environment-based configuration
- LangSmith tracing integration
- Structured logging support

### ✅ **Flexible Execution**
- Synchronous and asynchronous support
- Streaming for real-time updates
- Batch processing capability

This main orchestration graph serves as the central hub for the Product Oracle v2 system, ensuring smooth coordination between all components while maintaining state consistency and supporting complex investigation workflows with human oversight.
