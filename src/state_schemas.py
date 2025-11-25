"""
State Schemas for Product Oracle v2
Defines unified state schema and structured output models for the multi-agent orchestration system.
Using the Shared State Schemas pattern where all subgraphs share the same state schema.
"""

from typing import Annotated, Any, Dict, List, Literal, Optional, TypedDict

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
    structured_response: Optional[Dict]
    remaining_steps: Optional[int]

    # ===== Common Workflow Keys =====
    user_query: str

    # ===== Investigation Plan Keys (NEW STRUCTURE) =====
    investigation_objective: Optional[str]  # High-level investigation goal
    investigation_tasks: Optional[List[Dict[str, Any]]]  # Structured task list
    # Task dict structure:
    # {
    #   "id": int,
    #   "description": str,
    #   "agent": str,  # Which agent should handle this
    #   "completed": bool,
    #   "findings": Optional[str],
    #   "priority": int
    # }

    selected_agents: List[str]
    investigation_complete: bool
    date: str
    tool_call_count: Optional[Dict[str, int]]

    # ===== Brainstorm Subgraph Keys =====
    context_questions: Optional[List[str]]
    product_context_summary: Optional[str]
    organizational_context_summary: Optional[str]
    data_sources: Optional[List[str]]
    revision_feedback: Optional[str]
    revision_count: Optional[int]

    # ===== Supervisor Subgraph Keys =====
    task_progress_content: Optional[str]  # Formatted task progress for prompt injection

    # ===== Report Subgraph Keys =====
    intro: Optional[str]
    agent_insights: Optional[str]  # Deprecated - will be removed after full migration
    recommendations: Optional[str]
    final_report: Optional[List[str]]

    # ===== Simplified Report Keys =====
    executive_summary: Optional[str]  # For simplified report generation
    investigation_report: Optional[str]  # For simplified report generation
    title: Optional[str]

    # ===== Report Overhaul Keys =====
    # tool_call_appendix: Annotated[List[Dict[str, Any]], lambda x, y: x + y]  # Reducer to append

    # Structure: [{
    #   "citation_id": "1-hubspot_search_objects-hubspot",
    #   "tool_name": "hubspot_search_objects",
    #   "agent_name": "hubspot",
    #   "timestamp": "2025-08-25T14:30:00Z",
    #   "input_params": {...},
    #   "output_data": {...}  # Full tool output
    # }]

    # New split insight keys (replacing agent_insights)
    task_to_insight_mapping: Optional[Dict[int, str]]  # Task ID -> primary insight
    insights_by_agent: Optional[Dict[str, List[str]]]  # Agent name -> insights list
    cross_platform_patterns: Optional[List[str]]  # Cross-data patterns
    insights_overview: Optional[str]  # Summary of all findings

    # ===== Approval Subgraph Keys =====
    user_feedback: Optional[str]
    approval_history: Optional[List[str]]
    approval_status: Optional[str]

    # ===== Slack Status Tracker Keys =====
    status_tracker_ts: Optional[str]  # Timestamp of the status tracker message in Slack
    supervisor_decision_history: Optional[
        List[Dict[str, str]]
    ]  # [{content: "...", timestamp: "..."}]
    report_progress_history: Optional[
        List[Dict[str, str]]
    ]  # [{node_name: "...", status: "...", timestamp: "..."}]
    agent_progress_history: Optional[
        List[Dict[str, str]]
    ]  # [{agent_name: "...", status: "...", findings: "...", timestamp: "..."}]
    status_update_needed: Optional[
        bool
    ]  # Flag to trigger status update in investigation_runner

    # ===== Error Retry Tracking Keys =====
    retry_count: Optional[Dict[str, int]]  # Tracks retry attempts per node name
    last_error: Optional[
        Dict[str, str]
    ]  # Most recent error: {node, error_type, message, timestamp}
    error_history: Optional[
        List[Dict[str, Any]]
    ]  # Complete error history for debugging

    # ===== Investigation Metadata Keys (for archiving & attribution) =====
    investigation_metadata: Optional[Dict[str, Any]]  # User, channel, timing info
    # Structure: {
    #   "query": str,
    #   "start_time": str (ISO format),
    #   "end_time": Optional[str] (ISO format),
    #   "duration_seconds": Optional[float],
    #   "duration_formatted": Optional[str],
    #   "user_id": Optional[str],
    #   "user_name": Optional[str],
    #   "user_real_name": Optional[str],
    #   "user_email": Optional[str],
    #   "channel_id": str,
    #   "channel_name": Optional[str],
    #   "channel_type": Optional[str] (dm|channel),
    #   "report_date": Optional[str],
    #   "agents_used": Optional[List[str]]
    # }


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


class InvestigationTask(BaseModel):
    """Individual investigation task within the plan"""

    id: int = Field(description="Unique task identifier (1-based indexing)")
    description: str = Field(
        description="Clear, actionable description of what needs to be investigated"
    )
    agent: Literal["hubspot", "slack", "jira", "gdrive"] = Field(
        description="Primary agent responsible for this task"
    )
    priority: int = Field(
        ge=1, le=10, description="Task priority (1=highest, 10=lowest)"
    )


class InvestigationPlan(BaseModel):
    """Structured output for brainstorm planning with task list"""

    investigation_objective: str = Field(
        description="High-level objective of the investigation"
    )
    tasks: List[InvestigationTask] = Field(
        min_items=1,
        max_items=10,
        description="List of specific tasks to complete the investigation",
    )
    selected_agents: List[Literal["hubspot", "slack", "jira", "gdrive"]] = Field(
        description="Agents selected for investigation (derived from tasks)"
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
        description="Any additional agents/data sources user wants to include (hubspot, slack, jira)",
    )
    agents_to_remove: List[str] = Field(
        default=[], description="Any agents/data sources user wants to exclude"
    )
    investigation_modifications: Optional[str] = Field(
        None, description="Specific modifications to the investigation strategy"
    )


# ========== Structured Output Models - Supervisor ==========


class SupervisorDecision(BaseModel):
    """Structured output for supervisor decision-making and orchestration"""

    next_agent: Optional[str] = Field(
        None, description="Next agent to call (hubspot, slack, jira)"
    )
    current_task_ids: List[int] = Field(
        default=[], description="Task IDs being addressed by the next agent"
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


# ========== Structured Output Models - Agents ==========


class AgentTaskCompletion(BaseModel):
    """Structured output model for agent task completion validation with task tracking"""

    task_completed: bool = Field(
        description="Whether the assigned task was completed successfully"
    )
    task_ids_addressed: List[int] = Field(
        default=[],
        description="IDs of tasks that were addressed in this execution. ONLY LIST THE TASK IDS ASSOCIATED WITH THE DATA SOURCE YOU ARE CHECKING. YOU DONT NEED TO ADDRESS EVERY TASK< JUST THE ONES THAT ARE RELEVANT TO THE DATA SOURCE YOU CHECKED.",
    )
    findings_by_task: Dict[int, str] = Field(
        default={}, description="Specific findings for each addressed task ID"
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


class ToolOutputSummary(BaseModel):
    """Streamlined tool output summarization for memory management"""

    content_summary: str = Field(
        description="Comprehensive summary integrating key data points, metrics, entities, and action items in well-structured text format"
    )

    critical_data: Dict[str, Any] = Field(
        default={},
        description="Essential metrics, IDs, dates, and numerical data that must be preserved for citations and references",
    )


# ========== Report Overhaul - Specialized Output Models ==========


class TaskInsightMappingOutput(BaseModel):
    """Maps investigation tasks to discovered insights with citations"""

    task_mappings: Dict[int, str] = Field(
        description="Task ID -> Primary insight discovered with citation references"
    )
    unmapped_findings: List[str] = Field(
        default=[], description="Important findings not tied to specific tasks"
    )
    completion_assessment: str = Field(
        description="Brief assessment of how well tasks were completed"
    )


class AgentSpecificInsightsOutput(BaseModel):
    """Insights organized by data source agent with citations"""

    insights_by_agent: Dict[str, List[str]] = Field(
        description="Agent name -> List of key insights"
    )
    agent_collaboration_notes: str = Field(
        default="",
        description="Notes on how different agents' findings relate or conflict",
    )


class CrossPlatformPatternsOutput(BaseModel):
    """Patterns identified across multiple data sources with citations"""

    patterns: List[str] = Field(
        min_items=1,
        max_items=10,
        description="Cross-platform patterns with citation references from multiple sources",
    )
    correlation_strength: str = Field(
        description="Overall assessment of cross-data correlation strength"
    )


class InsightsOverviewOutput(BaseModel):
    """Synthesis of all insights into executive summary"""

    executive_summary: str = Field(
        description="2-3 paragraph synthesis of all findings with key citations"
    )
    critical_insights: List[str] = Field(
        min_items=1,
        max_items=7,
        description="Most important discoveries across all analysis",
    )
    investigation_completeness: float = Field(
        ge=0.0,
        le=1.0,
        description="How completely the investigation answered the original query",
    )


class RecommendationsOutput(BaseModel):
    """Simplified and robust structured output for recommendations"""

    recommendations_content: str = Field(
        description="Main recommendations content in markdown format"
    )

    key_recommendations: List[str] = Field(
        default=[], description="List of actionable recommendations"
    )

    priority_level: str = Field(
        default="Medium", description="Priority: High, Medium, or Low"
    )


class IntroductionOutput(BaseModel):
    """Simplified structured output for introduction with 3-field consolidation to prevent validation errors"""

    investigation_title: str = Field(
        description="Dynamic, descriptive title that captures the investigation focus"
    )

    executive_summary: str = Field(
        description="2-3 sentence overview for C-suite consumption"
    )

    key_insights: Dict[str, Any] = Field(
        description="Consolidated insights containing executive_bullets, key_metrics, investigation_scope, and confidence_statement"
    )


# ========== Simplified Report Generation Model ==========


class SimplifiedReportOutput(BaseModel):
    """Structured output for simplified single-pass report generation with flexible sections"""

    title: str = Field(description="Title of the report")

    executive_summary: str = Field(
        description="High-level C-suite summary covering key findings, metrics, strategic implications, and confidence assessment..."
    )

    investigation_report: str = Field(
        description="Complete investigation report in markdown format. Structure flexibly based on investigation needs - may include: Key Findings, Insights by Data Source, Cross-Platform Patterns, Detailed Analysis, etc. Should be comprehensive and detailed with no length constraints."
    )

    recommendations: str = Field(
        description="Strategic recommendations and next steps in markdown format."
    )
