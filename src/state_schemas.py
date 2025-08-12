"""
State Schemas for Product Oracle v2
Defines all state schemas and structured output models for the multi-agent orchestration system.
"""

from typing import TypedDict, Annotated, List, Dict, Optional, Literal
from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from langmem.short_term import RunningSummary
from pydantic import BaseModel, Field


# ========== Base State Schema ==========


class BaseState(TypedDict):
    """Base interface for all states"""

    messages: Annotated[List[AnyMessage], add_messages]
    context: Dict[str, RunningSummary]


# ========== Main Orchestration State ==========


class OverallState(BaseState):
    """Main orchestration state"""

    user_query: List[str]
    investigation_plan: List[str]
    final_report: List[str]
    selected_agents: List[str]  # From brainstorm subgraph
    agent_summaries: List[str]  # From supervisor subgraph
    agent_call_history: List[str]  # From supervisor subgraph
    investigation_complete: bool  # From supervisor structured output
    approval_status: Optional[str]  # For approval workflow
    user_feedback: Optional[str]  # For approval iterations


# ========== Subgraph States ==========


class BrainstormState(BaseState):
    """State schema for brainstorm subgraph"""

    user_query: str
    context_questions: List[str]
    product_context_summary: str
    product_manager_context_summary: str
    selected_agents: List[str]
    investigation_plan: str
    data_sources: List[str]  # Available data sources for agent selection
    revision_feedback: Optional[str]  # Natural language feedback from user
    revision_count: int  # Track number of revisions


class SupervisorState(BaseState):
    """State schema for supervisor subgraph"""

    user_query: str
    investigation_plan: str  # Single string from brainstorm
    selected_agents: List[str]
    agent_summaries: List[str]
    agent_call_history: List[str]
    structured_response: Optional[
        Dict
    ]  # Required for create_supervisor with response_format
    remaining_steps: int = 10  # Required for create_react_agent internally


class AgentState(BaseState):
    """Base agent state (inherited by all agents)"""

    current_task: str
    product_context_summary: str
    product_manager_context_summary: str
    investigation_plan: str
    structured_response: Optional[Dict] = (
        None  # Required for create_react_agent with response_format
    )
    remaining_steps: int = 10  # Required for create_react_agent internally


class ReportState(BaseState):
    """State schema for report subgraph"""

    user_query: str
    investigation_plan: List[str]  # List for report generation
    selected_agents: List[str]
    agent_summaries: List[str]
    intro: str
    agent_insights: str
    recommendations: str
    final_report: List[str]


class ApprovalState(BaseState):
    """State schema for approval subgraph"""

    final_report: str
    user_feedback: str
    approval_history: List[str]
    approval_status: str  # "pending", "approved", "needs_revision"
    revision_count: int


# ========== Structured Output Models - Brainstorm ==========


class ContextEvaluation(BaseModel):
    """Structured output for context checker decisions"""

    context_sufficient: bool = Field(
        description="Whether context is sufficient to proceed"
    )
    missing_context: List[str] = Field(
        default=[], description="List of missing context areas"
    )
    clarifying_questions: List[str] = Field(
        default=[], description="Specific questions to ask user"
    )
    confidence_level: float = Field(
        ge=0.0, le=1.0, description="Confidence in assessment"
    )


class InvestigationPlan(BaseModel):
    """Structured output for brainstorm planning"""

    investigation_strategy: str = Field(
        description="Detailed step-by-step investigation plan"
    )
    selected_agents: List[Literal["hubspot", "slack", "jira", "pendo"]] = Field(
        description="Agents selected for investigation"
    )
    priority_order: List[str] = Field(
        description="Recommended order of agent execution"
    )
    success_criteria: List[str] = Field(
        description="How to measure investigation success"
    )
    estimated_complexity: Literal["low", "medium", "high"] = Field(
        description="Complexity assessment"
    )
    confidence_score: float = Field(
        ge=0.0, le=1.0, description="Confidence in plan quality"
    )


class ApprovalDecision(BaseModel):
    """Structured output for human approval evaluation"""

    approval_status: Literal["approved", "needs_revision", "needs_clarification"] = (
        Field(description="Approval decision")
    )
    feedback_summary: str = Field(description="Summary of human feedback")
    requested_changes: List[str] = Field(
        default=[], description="Specific changes requested"
    )
    approval_confidence: float = Field(
        ge=0.0, le=1.0, description="Confidence in approval assessment"
    )


class UserFeedbackInterpretation(BaseModel):
    """Structured output for interpreting natural language user feedback on investigation plans"""

    approval_status: Literal["approved", "needs_revision"] = Field(
        description="Whether the user approves the plan or wants changes"
    )
    specific_feedback: Optional[str] = Field(
        None, description="Extracted specific feedback or requirements from user input"
    )
    agents_to_add: List[str] = Field(
        default=[],
        description="Any additional agents/data sources user wants to include (hubspot, slack, jira, pendo)",
    )
    agents_to_remove: List[str] = Field(
        default=[], description="Any agents/data sources user wants to exclude"
    )
    investigation_modifications: Optional[str] = Field(
        None, description="Specific modifications to the investigation strategy"
    )
    confidence_score: float = Field(
        ge=0.0, le=1.0, description="Confidence in interpretation of user feedback"
    )


# ========== Structured Output Models - Supervisor ==========


class SupervisorDecision(BaseModel):
    """Structured output for supervisor decision-making and orchestration"""

    next_agent: Optional[str] = Field(
        None, description="Next agent to call (hubspot, slack, jira, pendo)"
    )
    human_feedback_required: bool = Field(
        False, description="Whether human intervention is needed"
    )
    feedback_reason: Optional[str] = Field(
        None, description="Reason for requesting human feedback"
    )
    investigation_complete: bool = Field(
        False, description="Whether the investigation is complete"
    )
    summary: Optional[str] = Field(None, description="Current investigation summary")
    confidence_level: float = Field(
        1.0, description="Confidence in the current findings (0.0-1.0)"
    )


class InterventionEvaluation(BaseModel):
    """Structured output for human intervention evaluation"""

    intervention_required: bool = Field(
        False, description="Whether human intervention is needed"
    )
    reason: Optional[str] = Field(None, description="Specific reason for intervention")
    severity: str = Field("low", description="Severity level: low, medium, high")
    suggested_action: Optional[str] = Field(
        None, description="Recommended action to take"
    )
    context_summary: Optional[str] = Field(
        None, description="Brief summary of current context"
    )


class AgentSummary(BaseModel):
    """Structured agent completion summary"""

    agent_name: str = Field(description="Name of the agent that completed work")
    task_completed: bool = Field(
        description="Whether the assigned task was completed successfully"
    )
    findings: str = Field(description="Key findings from the agent's investigation")
    confidence_score: float = Field(1.0, description="Confidence in findings (0.0-1.0)")
    next_steps: Optional[str] = Field(None, description="Recommended next steps")
    data_quality: str = Field(
        "good", description="Quality of data retrieved: poor, fair, good, excellent"
    )


# ========== Structured Output Models - Agents ==========


class AgentTaskCompletion(BaseModel):
    """Structured output model for agent task completion validation"""

    task_completed: bool = Field(
        description="Whether the assigned task was completed successfully"
    )
    findings_summary: str = Field(
        description="Brief summary of key findings from investigation"
    )
    data_quality: str = Field(
        default="good",
        description="Quality of retrieved data: poor, fair, good, excellent",
    )
    confidence_score: float = Field(
        default=1.0, description="Confidence in findings (0.0-1.0)"
    )
    next_steps: Optional[str] = Field(
        None, description="Recommended next steps or additional investigation needed"
    )
    error_encountered: bool = Field(
        default=False,
        description="Whether any errors were encountered during investigation",
    )
    error_details: Optional[str] = Field(
        None, description="Details of any errors encountered"
    )


class AgentDataSummary(BaseModel):
    """Structured model for organizing agent findings"""

    data_source: str = Field(
        description="Source of the data (e.g., 'hubspot', 'slack', 'jira', 'pendo')"
    )
    key_insights: List[str] = Field(description="List of key insights discovered")
    data_points: Dict[str, str] = Field(
        description="Structured data points and their values"
    )
    recommendations: List[str] = Field(description="Recommendations based on findings")


# ========== Structured Output Models - Report ==========


class AgentInsightsOutput(BaseModel):
    """Structured output for agent insights generation"""

    insights_content: str = Field(
        description="Main insights content in markdown format"
    )
    key_findings: List[str] = Field(description="List of key findings discovered")
    data_confidence: float = Field(
        default=1.0, description="Confidence in the insights (0.0-1.0)"
    )
    insights_complete: bool = Field(
        default=True, description="Whether insights generation is complete"
    )


class RecommendationsOutput(BaseModel):
    """Structured output for recommendations generation"""

    recommendations_content: str = Field(
        description="Main recommendations content in markdown format"
    )
    next_steps: List[str] = Field(description="Specific next steps to take")
    additional_investigations: List[str] = Field(
        default=[], description="Potential areas for further investigation"
    )
    priority_level: str = Field(
        default="medium", description="Priority level: low, medium, high"
    )


class IntroductionOutput(BaseModel):
    """Structured output for introduction generation"""

    title: str = Field(description="Investigation report title")
    executive_summary: str = Field(
        description="Brief executive summary for PM overview"
    )
    intro_content: str = Field(
        description="Full introduction content in markdown format"
    )
    report_scope: str = Field(description="Brief description of investigation scope")


# ========== Structured Output Models - Approval ==========


class FeedbackSummary(BaseModel):
    """Structured model for organizing feedback history"""

    feedback_round: int = Field(description="Which round of feedback this represents")
    user_input: str = Field(description="Original user feedback text")
    key_points: List[str] = Field(description="Key points extracted from feedback")
    satisfaction_level: str = Field(
        description="Satisfaction level: satisfied, partially_satisfied, unsatisfied"
    )
    timestamp: str = Field(description="When feedback was collected")
