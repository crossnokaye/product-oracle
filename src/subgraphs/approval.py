"""
Approval Subgraph for Product Oracle v2
Handles human-in-the-loop review of final investigation reports and manages the approval/revision workflow.
"""

from typing import Literal, Dict, Any
from langchain_core.messages import AIMessage
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from langmem.short_term import SummarizationNode
from langchain_core.messages.utils import count_tokens_approximately

from src.state_schemas import ApprovalState, ApprovalDecision

# ========== Node Functions ==========


def human_feedback_collection(
    state: ApprovalState,
) -> Command[Literal["feedback_analysis"]]:
    """
    Human-in-the-loop node for collecting feedback on final report using modern interrupt pattern.

    Uses interrupt() function to pause execution and collect user feedback on the investigation report.
    The interrupt happens inside the node for proper deployment patterns.

    Args:
        state: ApprovalState containing the final report to be reviewed

    Returns:
        Command: Routes to feedback_analysis with collected feedback
    """

    # Dynamic interrupt for human feedback - modern deployment pattern
    user_feedback = interrupt(
        {
            "type": "report_review",
            "final_report": state.get("final_report", ""),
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

    # Update approval history
    feedback_entry = f"Round {state.get('revision_count', 0) + 1}: {user_feedback}"
    updated_history = state.get("approval_history", []) + [feedback_entry]

    return Command(
        goto="feedback_analysis",
        update={
            "user_feedback": str(user_feedback),
            "approval_history": updated_history,
            "approval_status": "under_review",
            "revision_count": state.get("revision_count", 0) + 1,
            "messages": [
                AIMessage(
                    content="User feedback collected. Analyzing satisfaction level..."
                )
            ],
        },
    )


def feedback_analysis(
    state: ApprovalState, llm
) -> Command[Literal["finalize_approval", "pre_model_summary"]]:
    """
    Feedback analysis using structured output and Command pattern.

    Analyzes user feedback to determine satisfaction level and routes accordingly.
    Uses structured LLM output for reliable decision-making instead of string parsing.

    Args:
        state: ApprovalState with user feedback to analyze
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

    user_content = f"""
    FINAL REPORT PRESENTED:
    {state['final_report'][:500]}...
    
    USER FEEDBACK:
    {state.get('user_feedback', 'No feedback provided')}
    
    APPROVAL HISTORY:
    {chr(10).join(state.get('approval_history', []))}
    
    REVISION ROUND: {state.get('revision_count', 1)}
    """

    # Use structured output for reliable analysis
    decision = llm.with_structured_output(ApprovalDecision).invoke(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]
    )

    if decision.user_satisfied:
        return Command(
            update={
                "approval_status": "approved",
                "messages": [
                    AIMessage(
                        content=f"Investigation approved by user. Satisfaction confirmed with {decision.confidence_score:.1%} confidence."
                    )
                ],
            },
            goto="finalize_approval",
        )
    else:
        return Command(
            update={
                "approval_status": "needs_revision",
                "messages": [
                    AIMessage(
                        content=f"Investigation requires revision. Key concerns: {', '.join(decision.specific_concerns)}"
                    )
                ],
            },
            goto="pre_model_summary",
        )


def finalize_approval(state: ApprovalState) -> dict:
    """
    Final node for approved investigations.

    This node marks the completion of an approved investigation.
    It exists to provide a concrete node that can then connect to END,
    since Command pattern cannot directly route to END.

    Args:
        state: ApprovalState with approved status

    Returns:
        dict: Empty dict as no further state updates needed
    """
    # No state updates needed, just complete the graph
    return {}


# ========== Graph Construction ==========


def build_approval_subgraph(llm, checkpointer=None):
    """
    Build and return the approval subgraph with memory management.

    Args:
        llm: Language model instance for feedback analysis
        checkpointer: Optional checkpointer for state persistence

    Returns:
        Compiled StateGraph for approval workflow
    """

    # Initialize graph with ApprovalState schema
    builder = StateGraph(ApprovalState)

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
        state: ApprovalState,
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
