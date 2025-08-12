"""
State Transformation Functions for Product Oracle v2
Handles state transformations between main orchestration and subgraphs.
"""

import time
from typing import Dict, Any, List
from langmem.short_term import RunningSummary, SummarizationNode
from langchain_core.messages.utils import count_tokens_approximately
from langchain_core.messages import AnyMessage

from src.state_schemas import (
    OverallState,
    BrainstormState,
    SupervisorState,
    AgentState,
    ReportState,
    ApprovalState,
)


# ========== Context Merge Strategy ==========


def merge_context(parent_context: Dict, child_context: Dict) -> Dict:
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
            if hasattr(value, "last_updated") and hasattr(merged[key], "last_updated"):
                merged[key] = (
                    value
                    if value.last_updated > merged[key].last_updated
                    else merged[key]
                )
            else:
                merged[key] = value
        else:
            merged[key] = value

    # Add merge metadata
    merged["_merge_timestamp"] = time.time()
    merged["_merge_source"] = "subgraph_merge"

    return merged


# ========== Unified SummarizationNode Strategy ==========


# NOTE: llm will be initialized in main.py and passed to these functions
def get_shared_summarization_config(llm):
    """
    Get shared summarization configuration across all components.

    Args:
        llm: The language model instance to use

    Returns:
        dict: Configuration for SummarizationNode
    """
    return {
        "token_counter": count_tokens_approximately,
        "model": llm,
        "max_tokens": 5000,
        "max_summary_tokens": 2500,
        "output_messages_key": "messages",  # Consistent output key
    }


def get_supervisor_summarization_config(llm):
    """
    Get supervisor-specific configuration with larger context.

    Args:
        llm: The language model instance to use

    Returns:
        dict: Configuration for supervisor SummarizationNode
    """
    config = get_shared_summarization_config(llm)
    config["max_tokens"] = 8000
    config["max_summary_tokens"] = 4000
    return config


def create_agent_summarization_node(llm):
    """Create agent-level summarization node"""
    return SummarizationNode(**get_shared_summarization_config(llm))


def create_supervisor_summarization_node(llm):
    """Create supervisor-level summarization node with larger context"""
    return SummarizationNode(**get_supervisor_summarization_config(llm))


# ========== State Transformation Wrapper Functions ==========


def call_brainstorm_subgraph(state: OverallState, brainstorm_subgraph) -> Dict:
    """
    Transform OverallState to BrainstormState and back.
    Handles Command-based routing and structured output.

    Args:
        state: OverallState from main orchestration
        brainstorm_subgraph: The compiled brainstorm subgraph

    Returns:
        dict: State updates to merge back into OverallState
    """

    # Transform to BrainstormState with safe key access
    brainstorm_input = {
        "messages": state.get("messages", []),
        "context": state.get("context", {}),
        "user_query": (
            state.get("user_query", [""])[0] if state.get("user_query") else ""
        ),
        "context_questions": [],
        "product_context_summary": "product_context_summary.txt",
        "product_manager_context_summary": "product_manager_context_summary.txt",
        "data_sources": ["hubspot", "slack", "pendo", "jira"],
        "selected_agents": [],
        "investigation_plan": "",
    }

    # Invoke brainstorm subgraph
    result = brainstorm_subgraph.invoke(brainstorm_input)

    # Transform back to OverallState keys
    return {
        "messages": result.get("messages", []),
        "context": merge_context(state.get("context", {}), result.get("context", {})),
        "investigation_plan": (
            [result["investigation_plan"]]
            if result.get("investigation_plan")
            else state.get("investigation_plan", [])
        ),
        "selected_agents": result.get("selected_agents", []),  # Capture for supervisor
    }


def call_supervisor_subgraph(state: OverallState, supervisor_subgraph) -> Dict:
    """
    Transform OverallState to SupervisorState for agent execution.
    Handles structured output from supervisor decisions.

    Args:
        state: OverallState from main orchestration
        supervisor_subgraph: The compiled supervisor subgraph

    Returns:
        dict: State updates to merge back into OverallState
    """

    # Transform to SupervisorState
    supervisor_input = {
        "messages": state.get("messages", []),
        "context": state.get("context", {}),
        "user_query": (
            state.get("user_query", [""])[0] if state.get("user_query") else ""
        ),
        "investigation_plan": (
            state.get("investigation_plan", [""])[0]
            if state.get("investigation_plan")
            else ""
        ),
        "selected_agents": state.get("selected_agents", []),  # From brainstorm
        "agent_summaries": [],
        "agent_call_history": [],
    }

    # Invoke supervisor subgraph
    result = supervisor_subgraph.invoke(supervisor_input)

    # Extract structured output if available
    investigation_complete = False
    if hasattr(result, "structured_response") and result.structured_response:
        supervisor_decision = result.structured_response
        investigation_complete = supervisor_decision.investigation_complete

    # Transform back to OverallState keys
    return {
        "messages": result.get("messages", []),
        "context": merge_context(state.get("context", {}), result.get("context", {})),
        "agent_summaries": result.get("agent_summaries", []),
        "agent_call_history": result.get("agent_call_history", []),
        "investigation_complete": investigation_complete,  # From structured output
    }


def call_agent_subgraph(agent_subgraph, state: SupervisorState) -> Dict:
    """
    Transform SupervisorState to AgentState and back.
    Generic wrapper for all agent types with structured output support.

    Args:
        agent_subgraph: The compiled agent subgraph
        state: SupervisorState from supervisor

    Returns:
        dict: State updates to merge back into SupervisorState
    """

    # Transform to AgentState
    agent_input = {
        "messages": state.get("messages", []),
        "context": state.get("context", {}),
        "current_task": (
            state.get("messages", [])[-1].content if state.get("messages", []) else ""
        ),
        "product_context_summary": "product_context_summary.txt",
        "product_manager_context_summary": "product_manager_context_summary.txt",
        "investigation_plan": state.get("investigation_plan", ""),
    }

    # Invoke agent subgraph
    result = agent_subgraph.invoke(agent_input)

    # Extract structured summary if available
    summary = ""
    if hasattr(result, "structured_response"):
        agent_completion = result.structured_response
        summary = agent_completion.findings_summary
    else:
        summary = result.get("summary", "")

    # Transform back to SupervisorState keys
    return {
        "messages": result.get("messages", []),
        "context": merge_context(state.get("context", {}), result.get("context", {})),
        "agent_summaries": state.get("agent_summaries", []) + [summary],
        "agent_call_history": state.get("agent_call_history", [])
        + [f"Called {agent_subgraph.name}"],
    }


# Specific agent wrappers (will be used by supervisor)
def call_hubspot_agent(state: SupervisorState, hubspot_subgraph) -> Dict:
    """Wrapper for Hubspot agent"""
    return call_agent_subgraph(hubspot_subgraph, state)


def call_slack_agent(state: SupervisorState, slack_subgraph) -> Dict:
    """Wrapper for Slack agent"""
    return call_agent_subgraph(slack_subgraph, state)


def call_jira_agent(state: SupervisorState, jira_subgraph) -> Dict:
    """Wrapper for Jira agent"""
    return call_agent_subgraph(jira_subgraph, state)


def call_pendo_agent(state: SupervisorState, pendo_subgraph) -> Dict:
    """Wrapper for Pendo agent"""
    return call_agent_subgraph(pendo_subgraph, state)


def call_report_subgraph(state: OverallState, report_subgraph) -> Dict:
    """
    Transform OverallState to ReportState for report generation.
    Uses structured output for report sections.

    Args:
        state: OverallState from main orchestration
        report_subgraph: The compiled report subgraph

    Returns:
        dict: State updates to merge back into OverallState
    """

    # Transform to ReportState
    report_input = {
        "messages": state.get("messages", []),
        "context": state.get("context", {}),
        "user_query": (
            state.get("user_query", [""])[0] if state.get("user_query") else ""
        ),
        "investigation_plan": state.get(
            "investigation_plan", []
        ),  # List format for report
        "selected_agents": state.get("selected_agents", []),  # From brainstorm
        "agent_summaries": state.get("agent_summaries", []),  # From supervisor
        "intro": "",
        "agent_insights": "",
        "recommendations": "",
        "final_report": [],
    }

    # Invoke report subgraph
    result = report_subgraph.invoke(report_input)

    # Transform back to OverallState keys
    return {
        "messages": result.get("messages", []),
        "context": merge_context(state.get("context", {}), result.get("context", {})),
        "final_report": (
            result.get("final_report", []) if result.get("final_report") else []
        ),
    }


def call_approval_subgraph(state: OverallState, approval_subgraph) -> Dict:
    """
    Transform OverallState to ApprovalState for human review.
    Handles approval loop-back to brainstorm if revision needed.

    Args:
        state: OverallState from main orchestration
        approval_subgraph: The compiled approval subgraph

    Returns:
        dict: State updates to merge back into OverallState
    """

    # Transform to ApprovalState
    approval_input = {
        "messages": state.get("messages", []),
        "context": state.get("context", {}),
        "final_report": (
            state.get("final_report", [""])[0] if state.get("final_report") else ""
        ),
        "user_feedback": "",
        "approval_history": [],
        "approval_status": "pending",
        "revision_count": 0,
    }

    # Invoke approval subgraph
    result = approval_subgraph.invoke(approval_input)

    # Check if approved or needs revision
    updates = {
        "messages": result.get("messages", []),
        "context": merge_context(state.get("context", {}), result.get("context", {})),
        "approval_status": result.get("approval_status", "pending"),
        "user_feedback": result.get("user_feedback", ""),
    }

    # If needs revision, the approval subgraph will use Command(goto="context_checker", graph=Command.PARENT)
    # to route back to brainstorm subgraph

    return updates


# ========== Helper Functions for Supervisor ==========


def get_structured_agent_summaries(supervisor_result) -> List:
    """
    Extract structured agent summaries from supervisor's structured output.

    Args:
        supervisor_result: Result from supervisor execution

    Returns:
        List[AgentSummary]: Structured agent summaries with validated data
    """
    from src.state_schemas import AgentSummary

    structured_summaries = []

    # Try to access structured response first
    if hasattr(supervisor_result, "structured_response"):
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
                data_quality=(
                    "good" if supervisor_decision.confidence_level > 0.7 else "fair"
                ),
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
        if hasattr(message, "tool_calls") and message.tool_calls:
            for tool_call in message.tool_calls:
                tool_name = tool_call.get("name", "")

                if tool_name.startswith("transfer_to_"):
                    agent_name = tool_name.replace("transfer_to_", "")
                    args = tool_call.get("args", {})

                    # Enhanced context extraction
                    context_details = []
                    if "task" in args:
                        context_details.append(f"task: {args['task'][:50]}...")
                    if "context" in args:
                        context_details.append(f"context: {args['context'][:50]}...")

                    context_info = (
                        f" ({', '.join(context_details)})" if context_details else ""
                    )
                    timestamp = f"[Step {i+1}]" if i < len(messages) else ""

                    call_history.append(
                        f"{timestamp} Transferred to {agent_name} agent{context_info}"
                    )

        # Enhanced supervisor decision tracking
        elif hasattr(message, "name") and message.name == "supervisor":
            decision_keywords = [
                "calling",
                "transferring",
                "routing",
                "next agent",
                "complete",
                "summary",
            ]

            if any(keyword in message.content.lower() for keyword in decision_keywords):
                decision_type = (
                    "routing"
                    if any(
                        k in message.content.lower()
                        for k in ["calling", "transferring", "routing"]
                    )
                    else "evaluation"
                )
                decision_context = (
                    message.content[:100] + "..."
                    if len(message.content) > 100
                    else message.content
                )
                timestamp = f"[Step {i+1}]"

                call_history.append(
                    f"{timestamp} Supervisor {decision_type}: {decision_context}"
                )

        # Enhanced handoff confirmation
        elif hasattr(message, "content") and any(
            phrase in message.content.lower()
            for phrase in [
                "successfully transferred",
                "handoff complete",
                "agent activated",
            ]
        ):
            timestamp = f"[Step {i+1}]"
            confirmation = (
                message.content[:80] + "..."
                if len(message.content) > 80
                else message.content
            )
            call_history.append(f"{timestamp} Handoff confirmed: {confirmation}")

    return call_history
