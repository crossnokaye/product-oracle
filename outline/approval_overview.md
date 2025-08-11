# Approval Subgraph Overview

## Overview
The Approval subgraph is responsible for human-in-the-loop review of final investigation reports, collecting user feedback, and routing the workflow based on user satisfaction. It uses modern LangGraph structured output and Command patterns for reliable decision-making and includes memory management through a pre-model SummarizationNode. The subgraph operates within its own `ApprovalState` schema and integrates with the overall orchestration through state transformation wrappers.

## Dependencies
```python
from typing import TypedDict, Annotated, list, str, Literal
from langchain_core.messages import AnyMessage, AIMessage, HumanMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.types import Command
from langgraph import interrupt
from langmem.short_term import RunningSummary, SummarizationNode
from langchain_core.messages.utils import count_tokens_approximately
from pydantic import BaseModel, Field
```

## Structured Output Models

```python
class ApprovalDecision(BaseModel):
    """Structured output for human feedback satisfaction analysis"""
    user_satisfied: bool = Field(description="Whether user is satisfied with the final report")
    feedback_summary: str = Field(description="Summary of user feedback and concerns")
    specific_concerns: list[str] = Field(default=[], description="Specific issues or areas needing revision")
    confidence_score: float = Field(ge=0.0, le=1.0, description="Confidence in satisfaction assessment")
    revision_type: str = Field(default="content", description="Type of revision needed: content, scope, or approach")

class FeedbackSummary(BaseModel):
    """Structured model for organizing feedback history"""
    feedback_round: int = Field(description="Which round of feedback this represents")
    user_input: str = Field(description="Original user feedback text")
    key_points: list[str] = Field(description="Key points extracted from feedback")
    satisfaction_level: str = Field(description="Satisfaction level: satisfied, partially_satisfied, unsatisfied")
    timestamp: str = Field(description="When feedback was collected")
```

## State Schema
```python
class ApprovalState(BaseState):
    """State schema for approval subgraph - inherits messages and context from BaseState"""
    final_report: str                           # Report being reviewed from OverallState
    user_feedback: str                          # Latest human feedback collected
    approval_history: list[str]                 # History of feedback rounds for tracking
    approval_status: str                        # "pending", "approved", "needs_revision"
    revision_count: int                         # Number of revision rounds (prevent infinite loops)
    context: dict[str, RunningSummary]          # Inherited context for memory coordination
```

## Node Functions

### 1. Human Feedback Collection Node (HIL Pattern)
```python
def human_feedback_collection(state: ApprovalState) -> Command[Literal["feedback_analysis"]]:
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
    user_feedback = interrupt({
        "type": "report_review",
        "final_report": state.get("final_report", ""),
        "message": """
        INVESTIGATION REPORT REVIEW
        
        Please review the investigation report and provide your feedback:
        - Are you satisfied with this investigation?
        - What specific areas need improvement?
        - Any additional questions or concerns?
        """,
        "options": ["satisfied", "needs_revision", "needs_clarification"]
    })
    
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
            "messages": [AIMessage(content="User feedback collected. Analyzing satisfaction level...")]
        }
    )
```

### 2. Feedback Analysis Node
```python
def feedback_analysis(state: ApprovalState) -> Command[Literal["END", "pre_model_summary"]]:
    """
    Feedback analysis using structured output and Command pattern.
    
    Analyzes user feedback to determine satisfaction level and routes accordingly.
    Uses structured LLM output for reliable decision-making instead of string parsing.
    
    Args:
        state: ApprovalState with user feedback to analyze
        
    Returns:
        Command: Routes to END if satisfied, pre_model_summary if revision needed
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
    decision = llm.with_structured_output(ApprovalDecision).invoke([
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ])
    
    if decision.user_satisfied:
        return Command(
            update={
                "approval_status": "approved",
                "messages": [AIMessage(content=f"Investigation approved by user. Satisfaction confirmed with {decision.confidence_score:.1%} confidence.")]
            },
            goto="END"
        )
    else:
        return Command(
            update={
                "approval_status": "needs_revision",
                "messages": [AIMessage(content=f"Investigation requires revision. Key concerns: {', '.join(decision.specific_concerns)}")]
            },
            goto="pre_model_summary"
        )
```

### 3. Pre-Model Summary Node (Memory Management)
```python
# Shared SummarizationNode configuration - coordinates with other subgraphs
pre_model_summary = SummarizationNode(
    token_counter=count_tokens_approximately,
    model=llm,  # Predefined variable
    max_tokens=8000,
    max_summary_tokens=4000,
    output_messages_key="messages",  # Write back to main messages key
    context_key="context"  # Shared context coordination
)
```

### 4. Finalize Routing Node
```python
def finalize_routing(state: ApprovalState) -> Command[Literal["context_checker"]]:
    """
    Route back to brainstorm subgraph with user feedback as new query.
    
    This node handles the transition from approval back to the brainstorm subgraph,
    treating the user's feedback as a new investigation query to refine the approach.
    
    Args:
        state: ApprovalState with user feedback to pass back
        
    Returns:
        Command: Routes to brainstorm's context_checker with feedback as query
    """
    
    # Prepare user feedback as new query for brainstorm
    feedback_as_query = f"User feedback on investigation: {state.get('user_feedback', '')}"
    
    return Command(
        update={
            "user_query": [feedback_as_query],  # Pass feedback as new investigation query
            "messages": [AIMessage(content="Routing user feedback back to brainstorm for investigation refinement.")]
        },
        goto="context_checker",  # Go directly to brainstorm's context_checker node
        graph=Command.PARENT     # Navigate to parent graph (main orchestration)
    )
```

## Graph Construction

```python
def build_approval_subgraph() -> StateGraph:
    """Build and return the approval subgraph with memory management"""
    
    # Initialize graph with ApprovalState schema
    builder = StateGraph(ApprovalState)
    
    # Add nodes - Command pattern handles routing automatically
    builder.add_node("human_feedback_collection", human_feedback_collection)
    builder.add_node("feedback_analysis", feedback_analysis)
    builder.add_node("pre_model_summary", pre_model_summary)
    builder.add_node("finalize_routing", finalize_routing)
    
    # Define edge flow - linear with Command-based routing decisions
    builder.add_edge(START, "human_feedback_collection")
    builder.add_edge("human_feedback_collection", "feedback_analysis")
    builder.add_edge("pre_model_summary", "finalize_routing")
    # Command pattern handles: feedback_analysis → END or pre_model_summary
    
    # Compile with checkpointer only - no static interrupts needed for production HIL
    return builder.compile(checkpointer=checkpointer)
```

## Integration with Main Graph

The approval subgraph integrates with the main orchestration through the state transformation wrapper pattern defined in `state_transformations_overview.md`:

```python
def call_approval_subgraph(state: OverallState) -> dict:
    """Transform OverallState to ApprovalState and back"""
    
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
    
    # Transform back to OverallState keys
    return {
        "messages": result["messages"],
        "context": merge_context(state.get("context", {}), result["context"]),
        "final_report": state["final_report"],  # Preserve original report
        # Routing handled by approval subgraph's Command pattern
    }
```

## Main Graph Integration Pattern

The approval subgraph fits into the main orchestration workflow as follows:

```python
def build_main_graph():
    """Build main graph with approval subgraph integration"""
    
    builder = StateGraph(OverallState)
    
    # Add subgraph wrapper nodes
    builder.add_node("brainstorm", call_brainstorm_subgraph)
    builder.add_node("supervisor", call_supervisor_subgraph)
    builder.add_node("report", call_report_subgraph)
    builder.add_node("approval", call_approval_subgraph)  # New approval subgraph
    
    # Define main workflow
    builder.add_edge(START, "brainstorm")
    builder.add_edge("brainstorm", "supervisor")
    builder.add_edge("supervisor", "report")
    builder.add_edge("report", "approval")
    
    # Approval subgraph handles its own routing:
    # - If satisfied: routes to END
    # - If not satisfied: routes back to brainstorm via pre_model_summary
    
    return builder.compile(checkpointer=checkpointer)
```

## Deployment Notes

### Resume Execution Pattern:
```python
# To resume interrupted execution:
config = {"configurable": {"thread_id": "some_thread_id"}}

# Resume with user feedback
graph.invoke(Command(resume={"satisfied": True, "feedback": "Great work!"}), config=config)

# Resume with revision request
graph.invoke(Command(resume={"satisfied": False, "feedback": "Needs more detail on X"}), config=config)
```

