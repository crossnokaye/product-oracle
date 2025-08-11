"""
Supervisor Subgraph Implementation
Orchestrates sequential agent execution with memory management and human-in-the-loop feedback.
"""

from typing import TypedDict, Annotated, List, Dict, Optional, Any
from langchain_core.messages import AnyMessage, HumanMessage, AIMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langmem.short_term import RunningSummary, SummarizationNode
from langgraph.prebuilt import create_react_agent
from langchain_core.messages.utils import count_tokens_approximately
from langgraph.types import interrupt
from pydantic import BaseModel, Field
import time

# Lazy import is handled inside build_supervisor_subgraph to avoid import-time failure
# if langgraph-supervisor is not installed yet. See function for fallback behavior.

# Import state schemas and structured output models
from src.state_schemas import (
    SupervisorState,
    SupervisorDecision,
    InterventionEvaluation,
    AgentSummary
)

# Import state transformations
from src.state_transformations import merge_context


# ========== Pre-Model Hook: Memory Management ==========

def create_pre_model_summary(llm):
    """
    Create pre-model summarization node for memory management.
    
    Args:
        llm: The language model instance to use for summarization
        
    Returns:
        SummarizationNode: Configured summarization node for supervisor
    """
    return SummarizationNode(
        token_counter=count_tokens_approximately,
        model=llm,
        max_tokens=8000,  # Larger context for supervisor coordination
        max_summary_tokens=4000,
        output_messages_key="messages"  # Use state's messages key
    )


# ========== Post-Model Hook: Structured Human Intervention Logic ==========

def evaluate_intervention_need(model_output):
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
    
    # Note: In a real implementation, we'd need access to the llm instance here
    # For now, we'll implement basic logic without LLM evaluation
    # This would typically be passed in via closure or configuration
    
    # Check for critical conditions that require intervention
    agent_call_history = current_state.get('agent_call_history', [])
    agent_summaries = current_state.get('agent_summaries', [])
    messages = current_state.get('messages', [])
    
    # Basic heuristics for intervention (would be replaced with LLM evaluation)
    intervention_needed = False
    reason = ""
    severity = "low"
    
    # Check for agent failures
    if any("error" in str(call).lower() or "failed" in str(call).lower() 
           for call in agent_call_history):
        intervention_needed = True
        reason = "Agent execution failure detected"
        severity = "high"
    
    # Check for investigation drift (too many agent calls)
    elif len(agent_call_history) > 10:
        intervention_needed = True
        reason = "Investigation may be drifting - too many agent calls"
        severity = "medium"
    
    # Check for conflicting information
    elif len(agent_summaries) > 2 and any("conflict" in str(summary).lower() 
                                          for summary in agent_summaries):
        intervention_needed = True
        reason = "Conflicting information detected between agents"
        severity = "medium"
    
    # Trigger interrupt if intervention needed
    if intervention_needed:
        interrupt_message = f"Human intervention requested - {severity} priority: {reason}"
        interrupt(interrupt_message)
    
    return model_output


def create_evaluate_intervention_hook(llm):
    """
    Create a proper evaluation hook with LLM access.
    
    Args:
        llm: The language model instance for structured evaluation
        
    Returns:
        Callable: Evaluation function that can be used as post-model hook
    """
    def evaluate_with_llm(model_output):
        """
        Enhanced evaluation using structured output from LLM.
        """
        current_state = model_output
        
        evaluation_prompt = f"""Analyze the investigation progress and provide a structured assessment of whether human intervention is needed.

Investigation Context:
- Original User Query: {current_state.get('user_query', '')}
- Investigation Plan: {current_state.get('investigation_plan', '')}
- Agent Call History: {current_state.get('agent_call_history', [])}
- Agent Summaries: {current_state.get('agent_summaries', [])}
- Recent Messages: {[msg.content if hasattr(msg, 'content') else str(msg) 
                      for msg in current_state.get('messages', [])[-3:]]}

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
        
        try:
            # Use structured output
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
            
            if any(indicator in fallback_response.content.lower() 
                   for indicator in ["yes", "intervention", "human", "help"]):
                interrupt(f"Human intervention requested (fallback evaluation): {fallback_response.content}")
        
        return model_output
    
    return evaluate_with_llm


# ========== Supervisor Implementation ==========

def build_supervisor_subgraph(llm, checkpointer=None):
    """
    Build the supervisor system using structured output and evaluation.
    
    Args:
        llm: The language model instance to use
        checkpointer: Optional checkpointer for state persistence
        
    Returns:
        Compiled supervisor graph ready for execution with structured output
    """
    # Lazy import to avoid import-time failure if dependency missing
    try:
        from langgraph_supervisor import create_supervisor as _create_supervisor
    except ModuleNotFoundError:
        # Fallback: return a minimal placeholder supervisor so the app can start
        print("Warning: langgraph-supervisor not installed; using placeholder supervisor.")
        placeholder = StateGraph(SupervisorState)
        def _noop(state: SupervisorState) -> dict:
            # Pass-through without making orchestration decisions
            return {
                "messages": state.get("messages", []),
                "agent_call_history": state.get("agent_call_history", []),
            }
        placeholder.add_node("noop", _noop)
        placeholder.add_edge(START, "noop")
        placeholder.add_edge("noop", END)
        if checkpointer:
            return placeholder.compile(checkpointer=checkpointer)
        else:
            return placeholder.compile()
    
    # Import agent subgraphs (these need to be built first)
    # Note: In a real implementation, these would be imported from their respective modules
    # For now, we'll create placeholder references
    try:
        from src.agents.hubspot_agent import build_hubspot_agent
        from src.agents.slack_agent import build_slack_agent
        from src.agents.jira_agent import build_jira_agent
        from src.agents.pendo_agent import build_pendo_agent
        
        # Build agent subgraphs (async in real implementation)
        hubspot_subgraph = build_hubspot_agent(llm)
        slack_subgraph = build_slack_agent(llm)
        jira_subgraph = build_jira_agent(llm)
        pendo_subgraph = build_pendo_agent(llm)
        
        agents = [
            hubspot_subgraph.compile() if hasattr(hubspot_subgraph, 'compile') else hubspot_subgraph,
            slack_subgraph.compile() if hasattr(slack_subgraph, 'compile') else slack_subgraph,
            jira_subgraph.compile() if hasattr(jira_subgraph, 'compile') else jira_subgraph,
            pendo_subgraph.compile() if hasattr(pendo_subgraph, 'compile') else pendo_subgraph
        ]
    except ImportError:
        # Placeholder for when agents aren't implemented yet
        print("Warning: Agent imports not available, using placeholders")
        agents = []
    
    # Create pre-model summarization node
    pre_model_summary = create_pre_model_summary(llm)
    
    # Create post-model evaluation hook
    post_model_hook = create_evaluate_intervention_hook(llm)
    
    # Build supervisor prompt
    supervisor_prompt = """You are an investigation supervisor managing specialized agents based on an investigation plan.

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
- confidence_level: Your confidence in the current findings (0.0-1.0)"""
    
    # Create supervisor using prebuilt functionality
    supervisor = _create_supervisor(
        agents=agents,
        model=llm,
        response_format=SupervisorDecision,  # Enforces structured output from supervisor
        prompt=supervisor_prompt,
        parallel_tool_calls=False,  # Enforce sequential execution as requested
        pre_model_hook=pre_model_summary,  # Memory management
        post_model_hook=post_model_hook,  # Structured evaluation
        state_schema=SupervisorState,  # Custom state schema
        add_handoff_back_messages=True,  # Preserve handoff context
        output_mode="full_history"  # Maintain complete conversation history
    )
    
    # Compile with checkpointer if provided
    if checkpointer:
        return supervisor.compile(checkpointer=checkpointer)
    else:
        return supervisor.compile()


# ========== Helper Functions ==========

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
            
            if hasattr(message, 'content') and any(keyword in message.content.lower() for keyword in decision_keywords):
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


def merge_supervisor_context(parent_context: dict, child_context: dict) -> dict:
    """
    Enhanced context merging with better RunningSummary handling for supervisor.
    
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
    merged['_merge_timestamp'] = time.time()
    merged['_merge_source'] = 'supervisor_subgraph'
    
    return merged
