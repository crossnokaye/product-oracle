# State Transformations Architecture

## Overview

This document defines the state transformation architecture for the Product Oracle v2 multi-agent orchestration system. It includes state schemas, transformation functions, and modern patterns like Command-based routing and structured output.

## Modern Patterns

### Command Pattern
The Command pattern combines state updates and routing logic in a single return value from nodes:

```python
from langgraph.types import Command
from typing import Literal

def my_node(state: State) -> Command[Literal["next_node"]]:
    return Command(
        update={"key": "value"},  # State updates
        goto="next_node"          # Routing decision
    )
```

### Structured Output Pattern
All LLM nodes use structured output with Pydantic models for reliable data extraction:

```python
from pydantic import BaseModel, Field

class MyOutput(BaseModel):
    field: str = Field(description="Description")
    
output = llm.with_structured_output(MyOutput).invoke(messages)
```

### Modern Human-in-the-Loop Pattern
HIL now uses `interrupt()` inside nodes for deployment-ready patterns:

```python
from langgraph import interrupt

def human_feedback_node(state: State) -> Command:
    response = interrupt({
        "message": "Please provide input",
        "context": state
    })
    return Command(update={"user_input": response}, goto="next_node")
```

## Base State Schema Design

```python
from typing import TypedDict, Annotated, list, str, dict, Optional
from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from langmem.short_term import RunningSummary

# Base interface for all states
class BaseState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    context: dict[str, RunningSummary]

# Main orchestration state
class OverallState(BaseState):
    user_query: list[str]
    investigation_plan: list[str]
    final_report: list[str]
    selected_agents: list[str]           # From brainstorm subgraph
    agent_summaries: list[str]           # From supervisor subgraph (FIXED TYPO)
    agent_call_history: list[str]        # From supervisor subgraph
    investigation_complete: bool          # From supervisor structured output
    approval_status: Optional[str]       # For approval workflow
    user_feedback: Optional[str]         # For approval iterations

# Brainstorm subgraph state
class BrainstormState(BaseState):
    user_query: str
    context_questions: list[str]
    product_context_summary: str
    product_manager_context_summary: str
    data_sources: list[str]
    selected_agents: list[str]
    investigation_plan: str

# Supervisor subgraph state
class SupervisorState(BaseState):
    user_query: str
    investigation_plan: str               # Single string from brainstorm
    selected_agents: list[str]
    agent_summaries: list[str]           # FIXED TYPO
    agent_call_history: list[str]

# Base agent state (inherited by all agents)
class AgentState(BaseState):
    current_task: str
    product_context_summary: str
    product_manager_context_summary: str
    investigation_plan: str

# Report subgraph state
class ReportState(BaseState):
    user_query: str
    investigation_plan: list[str]        # List for report generation
    selected_agents: list[str]
    agent_summaries: list[str]           # FIXED TYPO
    intro: str
    agent_insights: str
    recommendations: str
    final_report: str

# Approval subgraph state
class ApprovalState(BaseState):
    final_report: str
    user_feedback: str
    approval_history: list[str]
    approval_status: str                 # "pending", "approved", "needs_revision"
    revision_count: int
```

## Context Merge Strategy

```python
def merge_context(parent_context: dict, child_context: dict) -> dict:
    """
    Enhanced context merging with better RunningSummary handling.
    
    Args:
        parent_context: Context from parent state
        child_context: Context from child subgraph
        
    Returns:
        dict: Merged context preserving memory state and metadata
    """
    merged = parent_context.copy()
    
    for key, value in child_context.items():
        if key in merged and isinstance(value, RunningSummary):
            # Preserve the most recent RunningSummary state with metadata
            if hasattr(value, 'last_updated') and hasattr(merged[key], 'last_updated'):
                merged[key] = value if value.last_updated > merged[key].last_updated else merged[key]
            else:
                merged[key] = value
        else:
            merged[key] = value
    
    # Add merge metadata
    merged['_merge_timestamp'] = __import__('time').time()
    merged['_merge_source'] = 'subgraph_merge'
    
    return merged
```

## Unified SummarizationNode Strategy

```python
from langmem.short_term import SummarizationNode
from langchain_core.messages.utils import count_tokens_approximately

# Shared summarization configuration across all components
SHARED_SUMMARIZATION_CONFIG = {
    "token_counter": count_tokens_approximately,
    "model": llm,  # Shared model instance
    "max_tokens": 5000,
    "max_summary_tokens": 2500,
    "output_messages_key": "messages",   # Consistent output key
    "context_key": "context"              # Shared context coordination
}

# Supervisor-specific configuration (larger context)
SUPERVISOR_SUMMARIZATION_CONFIG = {
    **SHARED_SUMMARIZATION_CONFIG,
    "max_tokens": 8000,
    "max_summary_tokens": 4000,
}

def create_agent_summarization_node():
    """Create agent-level summarization node"""
    return SummarizationNode(**SHARED_SUMMARIZATION_CONFIG)

def create_supervisor_summarization_node():
    """Create supervisor-level summarization node with larger context"""
    return SummarizationNode(**SUPERVISOR_SUMMARIZATION_CONFIG)
```

## State Transformation Wrapper Functions

### 1. OverallState → BrainstormState

```python
def call_brainstorm_subgraph(state: OverallState) -> dict:
    """
    Transform OverallState to BrainstormState and back.
    Handles Command-based routing and structured output.
    """
    
    # Transform to BrainstormState
    brainstorm_input = {
        "messages": state["messages"],
        "context": state.get("context", {}),
        "user_query": state["user_query"][0] if state["user_query"] else "",
        "context_questions": [],
        "product_context_summary": "product_context_summary.txt",
        "product_manager_context_summary": "product_manager_context_summary.txt",
        "data_sources": ["hubspot", "slack", "pendo", "jira"],
        "selected_agents": [],
        "investigation_plan": ""
    }
    
    # Invoke brainstorm subgraph
    result = brainstorm_subgraph.invoke(brainstorm_input)
    
    # Transform back to OverallState keys
    return {
        "messages": result["messages"],
        "context": merge_context(state.get("context", {}), result["context"]),
        "investigation_plan": [result["investigation_plan"]] if result["investigation_plan"] else state["investigation_plan"],
        "selected_agents": result["selected_agents"]  # Capture for supervisor
    }
```

### 2. OverallState → SupervisorState

```python
def call_supervisor_subgraph(state: OverallState) -> dict:
    """
    Transform OverallState to SupervisorState for agent execution.
    Handles structured output from supervisor decisions.
    """
    
    # Transform to SupervisorState
    supervisor_input = {
        "messages": state["messages"],
        "context": state.get("context", {}),
        "user_query": state["user_query"][0] if state["user_query"] else "",
        "investigation_plan": state["investigation_plan"][0] if state["investigation_plan"] else "",
        "selected_agents": state["selected_agents"],  # From brainstorm
        "agent_summaries": [],
        "agent_call_history": []
    }
    
    # Invoke supervisor subgraph
    result = supervisor_subgraph.invoke(supervisor_input)
    
    # Extract structured output if available
    investigation_complete = False
    if hasattr(result, 'structured_response') and result.structured_response:
        supervisor_decision = result.structured_response
        investigation_complete = supervisor_decision.investigation_complete
    
    # Transform back to OverallState keys
    return {
        "messages": result["messages"],
        "context": merge_context(state.get("context", {}), result["context"]),
        "agent_summaries": result["agent_summaries"],
        "agent_call_history": result["agent_call_history"],
        "investigation_complete": investigation_complete  # From structured output
    }
```

### 3. SupervisorState → AgentState (Generic)

```python
def call_agent_subgraph(agent_subgraph, state: SupervisorState) -> dict:
    """
    Transform SupervisorState to AgentState and back.
    Generic wrapper for all agent types with structured output support.
    """
    
    # Transform to AgentState
    agent_input = {
        "messages": state["messages"],
        "context": state.get("context", {}),
        "current_task": state["messages"][-1].content if state["messages"] else "",
        "product_context_summary": "product_context_summary.txt",
        "product_manager_context_summary": "product_manager_context_summary.txt",
        "investigation_plan": state.get("investigation_plan", "")
    }
    
    # Invoke agent subgraph
    result = agent_subgraph.invoke(agent_input)
    
    # Extract structured summary if available
    summary = ""
    if hasattr(result, 'structured_response'):
        agent_completion = result.structured_response
        summary = agent_completion.findings_summary
    else:
        summary = result.get("summary", "")
    
    # Transform back to SupervisorState keys
    return {
        "messages": result["messages"],
        "context": merge_context(state.get("context", {}), result["context"]),
        "agent_summaries": state["agent_summaries"] + [summary],
        "agent_call_history": state["agent_call_history"] + [f"Called {agent_subgraph.name}"]
    }

# Specific agent wrappers
def call_hubspot_agent(state: SupervisorState) -> dict:
    return call_agent_subgraph(hubspot_subgraph, state)

def call_slack_agent(state: SupervisorState) -> dict:
    return call_agent_subgraph(slack_subgraph, state)

def call_jira_agent(state: SupervisorState) -> dict:
    return call_agent_subgraph(jira_subgraph, state)

def call_pendo_agent(state: SupervisorState) -> dict:
    return call_agent_subgraph(pendo_subgraph, state)
```

### 4. OverallState → ReportState

```python
def call_report_subgraph(state: OverallState) -> dict:
    """
    Transform OverallState to ReportState for report generation.
    Uses structured output for report sections.
    """
    
    # Transform to ReportState
    report_input = {
        "messages": state["messages"],
        "context": state.get("context", {}),
        "user_query": state["user_query"][0] if state["user_query"] else "",
        "investigation_plan": state.get("investigation_plan", []),  # List format for report
        "selected_agents": state["selected_agents"],  # From brainstorm
        "agent_summaries": state.get("agent_summaries", []),  # From supervisor
        "intro": "",
        "agent_insights": "",
        "recommendations": "",
        "final_report": ""
    }
    
    # Invoke report subgraph
    result = report_subgraph.invoke(report_input)
    
    # Transform back to OverallState keys
    return {
        "messages": result["messages"],
        "context": merge_context(state.get("context", {}), result["context"]),
        "final_report": [result["final_report"]] if result["final_report"] else []
    }
```

### 5. OverallState → ApprovalState

```python
def call_approval_subgraph(state: OverallState) -> dict:
    """
    Transform OverallState to ApprovalState for human review.
    Handles approval loop-back to brainstorm if revision needed.
    """
    
    # Transform to ApprovalState
    approval_input = {
        "messages": state["messages"],
        "context": state.get("context", {}),
        "final_report": state["final_report"][0] if state["final_report"] else "",
        "user_feedback": "",
        "approval_history": [],
        "approval_status": "pending",
        "revision_count": 0
    }
    
    # Invoke approval subgraph
    result = approval_subgraph.invoke(approval_input)
    
    # Check if approved or needs revision
    updates = {
        "messages": result["messages"],
        "context": merge_context(state.get("context", {}), result["context"]),
        "approval_status": result.get("approval_status", "pending"),
        "user_feedback": result.get("user_feedback", "")
    }
    
    # If needs revision, the approval subgraph will use Command(goto="context_checker", graph=Command.PARENT)
    # to route back to brainstorm subgraph
    
    return updates
```

## Complete Orchestration Flow with Command Pattern

### Main Graph Construction

```python
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command

def build_main_graph():
    """
    Build main orchestration graph with all subgraphs and approval loop.
    Uses Command pattern for modern routing.
    """
    
    builder = StateGraph(OverallState)
    
    # Add wrapper node functions (not direct subgraphs)
    builder.add_node("brainstorm", call_brainstorm_subgraph)
    builder.add_node("supervisor", call_supervisor_subgraph)
    builder.add_node("report", call_report_subgraph)
    builder.add_node("approval", call_approval_subgraph)
    
    # Define main workflow with linear flow
    builder.add_edge(START, "brainstorm")
    builder.add_edge("brainstorm", "supervisor")
    builder.add_edge("supervisor", "report")
    builder.add_edge("report", "approval")
    
    # Approval handles its own routing:
    # - If approved: routes to END via Command(goto=END)
    # - If revision needed: routes back to brainstorm via Command(goto="context_checker", graph=Command.PARENT)
    
    # Conditional edge from approval (handled by Command in approval subgraph)
    def check_approval(state: OverallState):
        if state.get("approval_status") == "approved":
            return END
        else:
            return "brainstorm"  # Loop back for revision
    
    builder.add_conditional_edges("approval", check_approval)
    
    return builder.compile(checkpointer=checkpointer)
```

### Subgraph Construction Examples

```python
# Example: Brainstorm subgraph with Command pattern
def build_brainstorm_subgraph():
    builder = StateGraph(BrainstormState)
    
    # Nodes use Command for routing
    builder.add_node("context_checker", context_checker)  # Returns Command
    builder.add_node("human_feedback_1", human_feedback_1)  # Returns Command
    builder.add_node("brainstorm", brainstorm)  # Returns Command
    builder.add_node("human_feedback_2", human_feedback_2)  # Returns Command
    
    # Minimal edges - Command pattern handles routing
    builder.add_edge(START, "context_checker")
    
    return builder.compile()

# Example: Approval subgraph with parent navigation
def build_approval_subgraph():
    builder = StateGraph(ApprovalState)
    
    builder.add_node("human_feedback_collection", human_feedback_collection)
    builder.add_node("feedback_analysis", feedback_analysis)
    builder.add_node("pre_model_summary", pre_model_summary)
    builder.add_node("finalize_routing", finalize_routing)
    
    # Linear flow with Command-based decisions
    builder.add_edge(START, "human_feedback_collection")
    # Command pattern handles routing from feedback_analysis
    builder.add_edge("pre_model_summary", "finalize_routing")
    
    return builder.compile()
```
