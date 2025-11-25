"""
Approval Subgraph for Product Oracle v2
Handles human-in-the-loop review of final investigation reports and manages the approval/revision workflow.
Updated to use unified OverallState for Shared State Schemas pattern.
"""

from typing import Literal, Dict, Any
from langchain_core.messages import AIMessage
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from langmem.short_term import SummarizationNode
from langchain_core.messages.utils import count_tokens_approximately

# Import unified state and structured output models
from src.state_schemas import (
    OverallState,  # Using unified state instead of ApprovalState
    ApprovalDecision
)

# ========== Node Functions ==========


def human_feedback_collection(
    state: OverallState,
) -> Command[Literal["feedback_analysis"]]:
    """
    Human-in-the-loop node for collecting feedback on final report using modern interrupt pattern.

    Uses interrupt() function to pause execution and collect user feedback on the investigation report.
    The interrupt happens inside the node for proper deployment patterns.
    
    For Slack execution context, auto-approves the report.

    Args:
        state: OverallState containing the final report to be reviewed

    Returns:
        Command: Routes to feedback_analysis with collected feedback
    """
    
    # Check execution context for Slack mode
    execution_context = state.get('execution_context', 'interactive')
    skip_approval = state.get('skip_human_approval', False)

    # Get final_report - it's Optional[List[str]] in OverallState
    final_report_list = state.get("final_report", [])
    final_report_str = final_report_list[0] if final_report_list else ""
    
    # Update approval history
    revision_count = state.get("revision_count", 0) or 0

    # Auto-approve for Slack mode or when explicitly requested
    if execution_context == 'slack' or skip_approval:
        print(f"[Approval] Auto-approving report in {execution_context} mode")
        
        feedback_entry = f"Round {revision_count + 1}: Auto-approved ({execution_context} mode)"
        current_history = state.get("approval_history", []) or []
        updated_history = current_history + [feedback_entry]
        
        return Command(
            goto="feedback_analysis",
            update={
                "user_feedback": "satisfied",  # Auto-approve
                "approval_history": updated_history,
                "approval_status": "under_review",
                "revision_count": revision_count + 1,
                "messages": [
                    AIMessage(
                        content=f"Report auto-approved ({execution_context} mode). Finalizing investigation..."
                    )
                ],
            },
        )

    # Dynamic interrupt for human feedback - modern deployment pattern
    user_feedback = interrupt(
        {
            "type": "report_review",
            "final_report": final_report_str,
            "message": """
        INVESTIGATION REPORT REVIEW
        
        Please review the investigation report and provide your feedback:
        - Are you satisfied with this investigation?
        - What specific areas need improvement?
        - Any additional questions or concerns?
        """,
            "options": ["satisfied", "needs_revision", "needs_clarification"],
        }
    )

    feedback_entry = f"Round {revision_count + 1}: {user_feedback}"
    current_history = state.get("approval_history", []) or []
    updated_history = current_history + [feedback_entry]

    return Command(
        goto="feedback_analysis",
        update={
            "user_feedback": str(user_feedback),
            "approval_history": updated_history,
            "approval_status": "under_review",
            "revision_count": revision_count + 1,
            "messages": [
                AIMessage(
                    content="User feedback collected. Analyzing satisfaction level..."
                )
            ],
        },
    )


def feedback_analysis(
    state: OverallState, llm
) -> Command[Literal["finalize_approval", "pre_model_summary"]]:
    """
    Feedback analysis using structured output and Command pattern.

    Analyzes user feedback to determine satisfaction level and routes accordingly.
    Uses structured LLM output for reliable decision-making instead of string parsing.

    Args:
        state: OverallState with user feedback to analyze
        llm: Language model instance for analysis

    Returns:
        Command: Routes to finalize_approval if satisfied, pre_model_summary if revision needed
    """

    system_prompt = """You are a feedback analysis agent specializing in determining user satisfaction with investigation reports.

    Analyze the user's feedback to determine:
    1. Overall satisfaction level with the investigation report
    2. Specific concerns or areas that need improvement
    3. Whether the feedback indicates approval or need for revision
    4. The type and scope of any required changes

    Be thorough in your analysis but decisive in your assessment. Look for clear indicators of satisfaction or dissatisfaction."""

    # Get final_report - handle Optional[List[str]]
    final_report_list = state.get("final_report", [])
    final_report_str = final_report_list[0] if final_report_list else "No report available"
    
    # Get approval_history - handle Optional[List[str]]
    approval_history = state.get("approval_history", []) or []
    
    user_content = f"""
    FINAL REPORT PRESENTED:
    {final_report_str[:500]}...
    
    USER FEEDBACK:
    {state.get('user_feedback', 'No feedback provided')}
    
    APPROVAL HISTORY:
    {chr(10).join(approval_history)}
    
    REVISION ROUND: {state.get('revision_count', 1)}
    """

    # Use structured output for reliable analysis
    decision = llm.with_structured_output(ApprovalDecision).invoke(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]
    )

    # Check approval_status field (not user_satisfied which doesn't exist)
    if decision.approval_status == "approved":
        return Command(
            update={
                "approval_status": "approved",
                "messages": [
                    AIMessage(
                        content=f"Investigation approved by user. Satisfaction confirmed with {decision.approval_confidence:.1%} confidence."
                    )
                ],
            },
            goto="finalize_approval",
        )
    else:
        # Handle both "needs_revision" and "needs_clarification" statuses
        return Command(
            update={
                "approval_status": decision.approval_status,
                "messages": [
                    AIMessage(
                        content=f"Investigation requires {decision.approval_status.replace('_', ' ')}. "
                        f"Key concerns: {', '.join(decision.requested_changes) if decision.requested_changes else 'See feedback'}"
                    )
                ],
            },
            goto="pre_model_summary",
        )


def finalize_approval(state: OverallState) -> dict:
    """
    Final node for approved investigations.

    This node marks the completion of an approved investigation.
    It exists to provide a concrete node that can then connect to END,
    since Command pattern cannot directly route to END.

    Args:
        state: OverallState with approved status

    Returns:
        dict: Empty dict as no further state updates needed
    """
    # No state updates needed, just complete the graph
    return {}


# ========== Graph Construction ==========


def build_approval_subgraph(llm, checkpointer=None):
    """
    Build and return the approval subgraph with memory management.
    
    Updated to use unified OverallState for Shared State Schemas pattern.

    Args:
        llm: Language model instance for feedback analysis
        checkpointer: Optional checkpointer for state persistence

    Returns:
        Compiled StateGraph for approval workflow
    """

    # Initialize graph with OverallState schema (unified state)
    builder = StateGraph(OverallState)

    # Create pre-model summary node for memory management
    # Shared SummarizationNode configuration - coordinates with other subgraphs
    pre_model_summary = SummarizationNode(
        token_counter=count_tokens_approximately,
        model=llm,
        max_tokens=8000,
        max_summary_tokens=4000,
        output_messages_key="messages",  # Write back to main messages key
    )

    # Create feedback analysis with llm closure
    def feedback_analysis_node(
        state: OverallState,
    ) -> Command[Literal["finalize_approval", "pre_model_summary"]]:
        return feedback_analysis(state, llm)

    # Add nodes - Command pattern handles routing automatically
    builder.add_node("human_feedback_collection", human_feedback_collection)
    builder.add_node("feedback_analysis", feedback_analysis_node)
    builder.add_node("pre_model_summary", pre_model_summary)
    builder.add_node("finalize_approval", finalize_approval)

    # Define edge flow - linear with Command-based routing decisions
    builder.add_edge(START, "human_feedback_collection")
    builder.add_edge("human_feedback_collection", "feedback_analysis")
    builder.add_edge(
        "pre_model_summary", END
    )  # pre_model_summary completes revision path
    builder.add_edge(
        "finalize_approval", END
    )  # finalize_approval completes approval path
    # Command pattern handles: feedback_analysis → finalize_approval or pre_model_summary

    # Compile with checkpointer if provided
    if checkpointer:
        return builder.compile(checkpointer=checkpointer)
    else:
        return builder.compile()
