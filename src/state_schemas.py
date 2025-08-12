"""
State Schemas for Product Oracle v2
Defines unified state schema and structured output models for the multi-agent orchestration system.
Using the Shared State Schemas pattern where all subgraphs share the same state schema.
"""

from typing import TypedDict, Annotated, List, Dict, Optional, Literal
from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from langmem.short_term import RunningSummary
from pydantic import BaseModel, Field


# ========== Unified State Schema (Shared State Pattern) ==========


class OverallState(TypedDict):
    """
    Unified state schema used by all subgraphs.
    
    This follows the "Shared State Schemas" pattern where the parent graph
    and all subgraphs communicate over shared state keys. Each subgraph
    only uses the keys it needs, ignoring others.
    """
    
    # ===== Core Shared Keys (used by all subgraphs) =====
    messages: Annotated[List[AnyMessage], add_messages]
    context: Dict[str, RunningSummary]
    
    # ===== Common Workflow Keys =====
    user_query: str  # Changed from List[str] for consistency
    investigation_plan: str  # Changed from List[str] for consistency
    selected_agents: List[str]
    agent_summaries: List[str]
    agent_call_history: List[str]
    investigation_complete: bool
    
    # ===== Brainstorm Subgraph Keys =====
    context_questions: Optional[List[str]]
    product_context_summary: Optional[str]
    product_manager_context_summary: Optional[str]
    data_sources: Optional[List[str]]
    revision_feedback: Optional[str]
    revision_count: Optional[int]
    
    # ===== Supervisor Subgraph Keys =====
    current_task: Optional[str]
    structured_response: Optional[Dict]
    remaining_steps: Optional[int]
    
    # ===== Report Subgraph Keys =====
    intro: Optional[str]
    agent_insights: Optional[str]
    recommendations: Optional[str]
    final_report: Optional[List[str]]
    
    # ===== Approval Subgraph Keys =====
    user_feedback: Optional[str]
    approval_history: Optional[List[str]]
    approval_status: Optional[str]


# ========== Legacy State Schemas (Kept for reference/migration) ==========
# These are no longer used but kept temporarily for reference during migration

class BaseState(TypedDict):
    """Base interface for all states - DEPRECATED"""
    messages: Annotated[List[AnyMessage], add_messages]
    context: Dict[str, RunningSummary]


class BrainstormState(BaseState):
    """State schema for brainstorm subgraph - DEPRECATED"""
    user_query: str
    context_questions: List[str]
    product_context_summary: str
    product_manager_context_summary: str
    selected_agents: List[str]
    investigation_plan: str
    data_sources: List[str]
    revision_feedback: Optional[str]
    revision_count: int


class SupervisorState(BaseState):
    """State schema for supervisor subgraph - DEPRECATED"""
    user_query: str
    investigation_plan: str
    selected_agents: List[str]
    agent_summaries: List[str]
    agent_call_history: List[str]
    structured_response: Optional[Dict]
    remaining_steps: int


class AgentState(BaseState):
    """Base agent state - DEPRECATED"""
    current_task: str
    product_context_summary: str
    product_manager_context_summary: str
    investigation_plan: str
    structured_response: Optional[Dict]
    remaining_steps: int


class ReportState(BaseState):
    """State schema for report subgraph - DEPRECATED"""
    user_query: str
    investigation_plan: List[str]
    selected_agents: List[str]
    agent_summaries: List[str]
    intro: str
    agent_insights: str
    recommendations: str
    final_report: List[str]


class ApprovalState(BaseState):
    """State schema for approval subgraph - DEPRECATED"""
    final_report: str
    user_feedback: str
    approval_history: List[str]
    approval_status: str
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
