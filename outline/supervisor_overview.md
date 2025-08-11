# Supervisor Subgraph Overview

## Overview
The Supervisor subgraph is responsible for orchestrating sequential agent execution, managing investigation progress, and providing human-in-the-loop feedback when needed. It uses LangGraph's prebuilt `create_supervisor` functionality with custom pre/post-model hooks for memory management and intelligent human intervention. The supervisor operates within its own `SupervisorState` schema and integrates with the overall orchestration through state transformation wrappers.

## Dependencies
```python
from typing import TypedDict, Annotated, list, str, Optional, List
from langchain_core.messages import AnyMessage, HumanMessage, AIMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langmem.short_term import RunningSummary, SummarizationNode
from langgraph_supervisor import create_supervisor
from langchain_core.messages.utils import count_tokens_approximately
from langgraph import interrupt
from pydantic import BaseModel, Field
```

## Structured Output Models

```python
class SupervisorDecision(BaseModel):
    """Structured output for supervisor decision-making and orchestration"""
    next_agent: Optional[str] = Field(None, description="Next agent to call (hubspot, slack, jira, pendo)")
    human_feedback_required: bool = Field(False, description="Whether human intervention is needed")
    feedback_reason: Optional[str] = Field(None, description="Reason for requesting human feedback")
    investigation_complete: bool = Field(False, description="Whether the investigation is complete")
    summary: Optional[str] = Field(None, description="Current investigation summary")
    confidence_level: float = Field(1.0, description="Confidence in the current findings (0.0-1.0)")

class InterventionEvaluation(BaseModel):
    """Structured output for human intervention evaluation"""
    intervention_required: bool = Field(False, description="Whether human intervention is needed")
    reason: Optional[str] = Field(None, description="Specific reason for intervention")
    severity: str = Field("low", description="Severity level: low, medium, high")
    suggested_action: Optional[str] = Field(None, description="Recommended action to take")
    context_summary: Optional[str] = Field(None, description="Brief summary of current context")

class AgentSummary(BaseModel):
    """Structured agent completion summary"""
    agent_name: str = Field(description="Name of the agent that completed work")
    task_completed: bool = Field(description="Whether the assigned task was completed successfully")
    findings: str = Field(description="Key findings from the agent's investigation")
    confidence_score: float = Field(1.0, description="Confidence in findings (0.0-1.0)")
    next_steps: Optional[str] = Field(None, description="Recommended next steps")
    data_quality: str = Field("good", description="Quality of data retrieved: poor, fair, good, excellent")
```

## State Schema
```python
class SupervisorState(BaseState):
    """State schema for supervisor subgraph - inherits messages and context from BaseState"""
    user_query: str                          # Original user query from OverallState
    investigation_plan: str                  # Investigation plan from OverallState (single string, not list)
    selected_agents: list[str]               # Agents selected for investigation (preserved but not functionally used)
    agent_summaries: list[str]               # Completed agent summaries (fixed typo)
    agent_call_history: list[str]            # History of agent calls and results
```

## Agent Subgraph References
The supervisor has access to all agent subgraphs (no dynamic selection):
- **hubspot_subgraph**: CRM and customer data investigation
- **slack_subgraph**: Internal communication analysis  
- **jira_subgraph**: Project management and ticket analysis
- **pendo_subgraph**: Product analytics and user behavior

## Pre-Model Hook: Memory Management

```python
pre_model_summary = SummarizationNode(
    token_counter=count_tokens_approximately,  # Fixed typo from previous version
    model=llm,  # Predefined variable
    max_tokens=8000,  # Larger context for supervisor coordination
    max_summary_tokens=4000,
    output_messages_key="messages",  # Fixed: use state's messages key
    context_key="context"  # Shared context coordination with other subgraphs
)
```

## Post-Model Hook: Structured Human Intervention Logic

```python
def evaluate_intervention_need(model_output) -> InterventionEvaluation:
    """
    Post-model hook that uses structured output to evaluate human intervention needs.
    
    Analyzes investigation state and returns structured assessment of intervention requirements.
    
    Args:
        model_output: The supervisor's model output containing current state
    
    Returns:
        model_output: Unmodified output if no intervention needed
        
    Side Effects:
        Triggers interrupt() if structured evaluation indicates intervention needed
    """
    
    # Extract current state information
    current_state = model_output
    
    evaluation_prompt = f"""Analyze the investigation progress and provide a structured assessment of whether human intervention is needed.

Investigation Context:
- Original User Query: {current_state.get('user_query', '')}
- Investigation Plan: {current_state.get('investigation_plan', '')}
- Agent Call History: {current_state.get('agent_call_history', [])}
- Agent Summaries: {current_state.get('agent_summaries', [])}
- Recent Messages: {[msg.content for msg in current_state.get('messages', [])[-3:]]}

Evaluation Criteria:
1. Agent failures or MCP connection issues
2. Investigation drift from the original plan
3. Conflicting or insufficient information from agents
4. Need for clarification on investigation scope or direction
5. Critical decision points requiring human judgment
6. Agents unable to find requested information
7. Data quality concerns or inconsistencies

Provide a structured evaluation with:
- Whether intervention is required (boolean)
- Specific reason if intervention needed
- Severity level (low/medium/high)
- Suggested action to take
- Brief context summary
"""
    
    # Use structured output
    try:
        evaluation_response = llm.with_structured_output(InterventionEvaluation).invoke([
            {"role": "user", "content": evaluation_prompt}
        ])
        
        # Trigger interrupt based on structured response
        if evaluation_response.intervention_required:
            interrupt_message = f"Human intervention requested - {evaluation_response.severity} priority: {evaluation_response.reason}"
            if evaluation_response.suggested_action:
                interrupt_message += f" | Suggested action: {evaluation_response.suggested_action}"
            
            interrupt(interrupt_message)
            
    except Exception as e:
        # Fallback to basic evaluation if structured output fails
        print(f"Structured evaluation failed, using fallback: {e}")
        basic_prompt = f"Does this investigation require human intervention? Current status: {current_state.get('agent_call_history', [])}"
        fallback_response = llm.invoke([{"role": "user", "content": basic_prompt}])
        
        if any(indicator in fallback_response.content.lower() for indicator in ["yes", "intervention", "human", "help"]):
            interrupt(f"Human intervention requested (fallback evaluation): {fallback_response.content}")
    
    return model_output
```

## Supervisor Implementation

```python
def build_supervisor_subgraph():
    """
    Build the supervisor system using structured output and evaluation.
    
    Returns:
        Compiled supervisor graph ready for execution with structured output
    """
    
    supervisor = create_supervisor(
        # All compiled agent subgraphs available to supervisor
        agents=[
            hubspot_subgraph.compile(),
            slack_subgraph.compile(), 
            jira_subgraph.compile(),
            pendo_subgraph.compile()
        ],
        model=llm,  # Predefined variable
        response_format=SupervisorDecision,  # ✅ NEW: Enforces structured output from supervisor
        prompt="""You are an investigation supervisor managing specialized agents based on an investigation plan.

Available agents and their specializations:
- hubspot: Customer relationship data, sales pipeline, contact information, account details
- slack: Internal communications, team discussions, project updates, company announcements  
- jira: Project management, tickets, development workflow, bug reports, feature requests
- pendo: Product analytics, user behavior, feature usage, engagement metrics, product insights

Your responsibilities:
1. Analyze the user query and investigation plan to determine optimal agent execution order
2. Execute agents SEQUENTIALLY (one at a time) to build comprehensive understanding
3. Provide clear, specific task context when calling each agent
4. Monitor progress and determine when sufficient information has been gathered
5. Ensure investigation stays aligned with the original plan and user intent

Investigation Plan: {investigation_plan}
User Query: {user_query}

IMPORTANT: Execute agents one by one in logical sequence. Each agent's findings should inform which agent to call next and what specific information to seek. Do not execute agents in parallel unless explicitly beneficial for the investigation.

Focus on gathering comprehensive, actionable information to fully answer the user's query.

When making decisions, always return structured output with:
- next_agent: The specific agent to call next (if any)
- human_feedback_required: Whether you need human guidance
- feedback_reason: Why human feedback is needed (if applicable)
- investigation_complete: Whether the investigation is finished
- summary: Current findings summary
- confidence_level: Your confidence in the current findings (0.0-1.0)""",
        
        parallel_tool_calls=False,  # Enforce sequential execution as requested
        pre_model_hook=pre_model_summary,  # Memory management
        post_model_hook=evaluate_intervention_need,  # ✅ UPDATED: Use structured evaluation
        state_schema=SupervisorState,  # Custom state schema
        add_handoff_back_messages=True,  # Preserve handoff context
        output_mode="full_history"  # Maintain complete conversation history
    )
    
    return supervisor.compile()
```

## Integration with Main Graph

The supervisor subgraph integrates with the main orchestration using structured output:

```python
def call_supervisor_subgraph(state: OverallState) -> dict:
    """
    Wrapper using structured supervisor output.
    
    Transforms OverallState to SupervisorState and leverages structured output
    from the supervisor for reliable data extraction.
    
    Args:
        state: OverallState from main orchestration graph
        
    Returns:
        dict: State updates to merge back into OverallState with structured data
    """
    
    # Build supervisor system
    supervisor_system = build_supervisor_subgraph()
    
    # Transform OverallState to SupervisorState
    supervisor_input = {
        "messages": state["messages"],
        "context": state.get("context", {}),
        "user_query": state["user_query"][0] if state["user_query"] else "",
        "investigation_plan": state["investigation_plan"][0] if state["investigation_plan"] else "",
        "selected_agents": state["selected_agents"],  # Preserved for future use
        "agent_summaries": [],
        "agent_call_history": []
    }
    
    # Execute supervisor system
    result = supervisor_system.invoke(supervisor_input)
    
    # Use structured response
    structured_summaries = []
    investigation_complete = False
    
    if hasattr(result, 'structured_response') and result.structured_response:
        # Access structured supervisor decision
        supervisor_decision = result.structured_response
        
        if supervisor_decision.summary:
            structured_summaries.append(supervisor_decision.summary)
        
        investigation_complete = supervisor_decision.investigation_complete
        
        # Log structured decision for debugging
        print(f"Structured Supervisor Decision: {supervisor_decision}")
    
    # Extract call history (still needed for audit trail)
    agent_call_history = get_structured_call_history(result["messages"])
    
    # Transform back to OverallState keys
    return {
        "messages": result["messages"],
        "context": merge_context(state.get("context", {}), result["context"]),
        "agent_summaries": structured_summaries,  # Now uses structured data
        "agent_call_history": agent_call_history,  # Enhanced call history
        "investigation_complete": investigation_complete  # ✅ NEW: Structured completion status
    }
```

## Helper Functions

### Structured Data Processing

```python
def get_structured_agent_summaries(supervisor_result) -> List[AgentSummary]:
    """
    Extract structured agent summaries from supervisor's structured output.
    
    Args:
        supervisor_result: Result from supervisor execution
        
    Returns:
        List[AgentSummary]: Structured agent summaries with validated data
    """
    structured_summaries = []
    
    # Try to access structured response first
    if hasattr(supervisor_result, 'structured_response'):
        supervisor_decision = supervisor_result.structured_response
        
        # Extract structured summary data
        if supervisor_decision.summary:
            # Parse structured summary into AgentSummary objects
            # This would be enhanced based on actual supervisor output structure
            summary_data = AgentSummary(
                agent_name="supervisor_aggregate",
                task_completed=supervisor_decision.investigation_complete,
                findings=supervisor_decision.summary,
                confidence_score=supervisor_decision.confidence_level,
                data_quality="good" if supervisor_decision.confidence_level > 0.7 else "fair"
            )
            structured_summaries.append(summary_data)
        
    return structured_summaries


def get_structured_call_history(messages: List[AnyMessage]) -> List[str]:
    """
    Enhanced call history extraction with better structure and context.
    
    Args:
        messages: Complete message history from supervisor execution
        
    Returns:
        List[str]: Enhanced chronological list of agent calls and actions
    """
    call_history = []
    
    for i, message in enumerate(messages):
        # Enhanced tool call detection
        if hasattr(message, 'tool_calls') and message.tool_calls:
            for tool_call in message.tool_calls:
                tool_name = tool_call.get('name', '')
                
                if tool_name.startswith('transfer_to_'):
                    agent_name = tool_name.replace('transfer_to_', '')
                    args = tool_call.get('args', {})
                    
                    # Enhanced context extraction
                    context_details = []
                    if 'task' in args:
                        context_details.append(f"task: {args['task'][:50]}...")
                    if 'context' in args:
                        context_details.append(f"context: {args['context'][:50]}...")
                    
                    context_info = f" ({', '.join(context_details)})" if context_details else ""
                    timestamp = f"[Step {i+1}]" if i < len(messages) else ""
                    
                    call_history.append(f"{timestamp} Transferred to {agent_name} agent{context_info}")
        
        # Enhanced supervisor decision tracking
        elif hasattr(message, 'name') and message.name == "supervisor":
            decision_keywords = ["calling", "transferring", "routing", "next agent", "complete", "summary"]
            
            if any(keyword in message.content.lower() for keyword in decision_keywords):
                decision_type = "routing" if any(k in message.content.lower() for k in ["calling", "transferring", "routing"]) else "evaluation"
                decision_context = message.content[:100] + "..." if len(message.content) > 100 else message.content
                timestamp = f"[Step {i+1}]"
                
                call_history.append(f"{timestamp} Supervisor {decision_type}: {decision_context}")
        
        # Enhanced handoff confirmation
        elif hasattr(message, 'content') and any(phrase in message.content.lower() 
                for phrase in ["successfully transferred", "handoff complete", "agent activated"]):
            timestamp = f"[Step {i+1}]"
            confirmation = message.content[:80] + "..." if len(message.content) > 80 else message.content
            call_history.append(f"{timestamp} Handoff confirmed: {confirmation}")
    
    return call_history


def merge_context(parent_context: dict, child_context: dict) -> dict:
    """
    Enhanced context merging with better RunningSummary handling.
    
    Improved version that maintains memory state coordination and handles
    edge cases in context merging between parent and supervisor subgraphs.
    
    Args:
        parent_context: Context from parent OverallState
        child_context: Context from supervisor execution
        
    Returns:
        dict: Merged context preserving memory state and metadata
    """
    merged = parent_context.copy()
    
    for key, value in child_context.items():
        if key in merged and isinstance(value, RunningSummary):
            # Preserve the most recent RunningSummary state with metadata
            if hasattr(value, 'last_updated') and hasattr(merged[key], 'last_updated'):
                # Keep the more recently updated summary
                merged[key] = value if value.last_updated > merged[key].last_updated else merged[key]
            else:
                # Default to child context value (most recent execution)
                merged[key] = value
        else:
            merged[key] = value
    
    # Add merge metadata
    merged['_merge_timestamp'] = __import__('time').time()
    merged['_merge_source'] = 'supervisor_subgraph'
    
    return merged
```
