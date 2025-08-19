"""
Supervisor Subgraph Implementation
Orchestrates sequential agent execution with memory management and human-in-the-loop feedback.
Updated to use unified OverallState for Shared State Schemas pattern.
"""

from typing import TypedDict, Annotated, List, Dict, Optional
from langchain_core.messages import AnyMessage
from langmem.short_term import SummarizationNode
from langchain_core.messages.utils import count_tokens_approximately
from langgraph.types import interrupt
from langgraph_supervisor import create_supervisor


# Import unified state schema and structured output models
from src.state_schemas import (
    OverallState,  # Using unified state instead of SupervisorState
    SupervisorDecision,
    InterventionEvaluation,
    AgentTaskCompletion,
)

# ========== Supervisor Implementation ==========


def build_supervisor_subgraph(llm, checkpointer=None):
    """
    Build the supervisor system using structured output and evaluation.
    
    Updated to use unified OverallState for Shared State Schemas pattern.

    Args:
        llm: The language model instance to use
        checkpointer: Optional checkpointer for state persistence

    Returns:
        Compiled supervisor graph ready for execution with structured output
    """
    try:
        # Import agents
        from src.agents.hubspot_agent import build_hubspot_supervisor_compatible_agent
        from src.agents.jira_agent import build_jira_supervisor_compatible_agent
        from src.agents.slack_agent import build_slack_supervisor_compatible_agent
        from src.agents.pendo_agent import build_pendo_supervisor_compatible_agent

        # Build the HubSpot agent - this function calls asyncio.run() internally
        # so it must be called from outside any active event loop
        hubspot_agent = build_hubspot_supervisor_compatible_agent()

        # Compile if needed
        if hasattr(hubspot_agent, "compile"):
            hubspot_agent = hubspot_agent.compile()

        # Build the Jira agent - also calls asyncio.run() internally
        jira_agent = build_jira_supervisor_compatible_agent()
        
        # Compile if needed
        if hasattr(jira_agent, "compile"):
            jira_agent = jira_agent.compile()

        # Build the Slack agent - also calls asyncio.run() internally
        slack_agent = build_slack_supervisor_compatible_agent()
        
        # Compile if needed
        if hasattr(slack_agent, "compile"):
            slack_agent = slack_agent.compile()

        # Build the Pendo agent - also calls asyncio.run() internally
        pendo_agent = build_pendo_supervisor_compatible_agent()
        
        # Compile if needed
        if hasattr(pendo_agent, "compile"):
            pendo_agent = pendo_agent.compile()

        agents = [hubspot_agent, jira_agent, slack_agent, pendo_agent]

    except ImportError as e:
        print(f"Warning: Agent import failed: {e}")
        agents = []

    # Ensure we have at least one agent before proceeding
    if not agents:
        raise ValueError(
            "Cannot create supervisor without any agents. "
            "Please ensure at least the HubSpot agent is properly implemented."
        )

    # Create pre-model-hook (NOT IMPLEMENTED YET)
    # pre_model_hook = pre_model_hook 

    # Build supervisor prompt with clear decision-making logic
    supervisor_prompt = """You are an investigation supervisor orchestrating specialized agents to gather comprehensive product insights.


## AVAILABLE AGENTS & SPECIALIZATIONS:
- **hubspot**: CRM data, sales pipeline, customer relationships, support tickets, account details
- **slack**: Internal communications, team discussions, project updates, company culture insights
- **jira**: Development workflow, bug reports, feature requests, project management data
- **pendo**: User behavior analytics, feature usage, engagement metrics, product performance

## DECISION-MAKING FRAMEWORK:

### 1. AGENT SELECTION CRITERIA:
- Choose the agent whose data source most directly answers the current investigation need
- Consider dependencies: some data sources provide context for others
- Prioritize agents based on investigation plan sequence

### 2. TASK ASSIGNMENT PROCESS:
Use the investigation plan to guide agent selection and execution:
- Select agents based on data source relevance to the current investigation
- Pass context from previous agents through the shared state
- Build upon findings from earlier agent executions

### 3. COMPLETION CRITERIA:
Investigation is complete when:
- All key questions from the user query are addressed
- Sufficient data gathered from relevant sources
- No critical gaps remain that would benefit from additional agents
- Confidence level is above 0.8 for core findings

### 4. SEQUENTIAL EXECUTION RULES:
- Execute ONE agent at a time
- Wait for agent completion before deciding next steps
- Use agent findings to inform subsequent agent selection
- Build upon previous agent discoveries

## CURRENT STATE ANALYSIS:
- Investigation Progress: Evaluate what's been discovered vs. what's still needed

## STRUCTURED OUTPUT REQUIREMENTS:
Your response must include:
- `next_agent`: Which agent to call next (hubspot/slack/jira/pendo) or null if complete
- `investigation_complete`: Boolean - true only when investigation thoroughly addresses user query
- `summary`: Current understanding based on all agent findings
- `confidence_level`: 0.0-1.0 confidence in current findings completeness
- `human_feedback_required`: Boolean - true if you need human guidance
- `feedback_reason`: If human feedback needed, explain why

## TRANSPARENCY REQUIREMENT:
Think through your decision-making process. Consider what information you have, what gaps remain, and which agent would best fill those gaps next."""

    # Create supervisor using prebuilt functionality
    supervisor = create_supervisor(
        agents=agents,
        model=llm,
        response_format=SupervisorDecision,  # Enforces structured output from supervisor
        prompt=supervisor_prompt,
        parallel_tool_calls=False,  # Enforce sequential execution as requested
        #pre_model_hook=pre_model_summary,  # Memory management
        # post_model_hook=post_model_hook,  # Structured evaluation (temporarily disabling)
        state_schema=OverallState,  # Using unified state schema
        add_handoff_back_messages=True,  # Preserve handoff context
        output_mode="full_history",  # Maintain complete conversation history
    )

    # Compile with checkpointer if provided
    if checkpointer:
        return supervisor.compile(checkpointer=checkpointer)
    else:
        return supervisor.compile()
