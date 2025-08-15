"""
Jira Agent Implementation
Specialized agent for investigating Jira project management data including issues,
sprints, epics, projects, and development workflows.
"""

from typing import Annotated, TypedDict, Dict, List, Optional
from langchain_core.messages import AnyMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent
from langmem.short_term import SummarizationNode, RunningSummary
from langchain_core.messages.utils import count_tokens_approximately
from pydantic import BaseModel, Field

# Import state schemas
from src.state_schemas import OverallState, AgentTaskCompletion, AgentDataSummary

# Import MCP tools configuration from centralized location
from src.mcp_servers.jira_mcp import setup_mcp_tools


# ========== Memory Management Configuration ==========

# Shared SummarizationNode configuration - KEEP IDENTICAL ACROSS ALL AGENTS
# This ensures memory coordination with supervisor and other agents
SHARED_SUMMARIZATION_CONFIG = {
    "token_counter": count_tokens_approximately,
    "model": None,  # Will be set to same model as agent
    "max_tokens": 5000,  # Context window management
    "max_summary_tokens": 2500,  # Summary size limit
    "output_messages_key": "messages",  # Output key for processed messages
}


def create_summarization_node(model):
    """Create SummarizationNode with shared configuration"""
    config = SHARED_SUMMARIZATION_CONFIG.copy()
    config["model"] = model
    return SummarizationNode(**config)


# ========== Agent Prompt ==========


def create_agent_prompt():
    """
    Create Jira-specific investigation prompt with project management focus.

    Returns:
        str: Formatted prompt for Jira agent
    """
    # date = state.get("date", "")
    return f"""You are a specialized Jira investigation agent working as part of a multi-agent system.


ROLE & RESPONSIBILITIES:
- You are an expert in navigating and extracting information from Jira/Atlassian systems
- Focus ONLY on investigation tasks related to Jira project management data
- Provide structured, actionable findings from Jira issue tracking and project data

## JIRA DATA SPECIALIZATION:
You have access to Jira data including:
- Issues (bugs, stories, tasks, epics)
- Projects and project configurations
- Sprints and sprint reports
- Workflows and workflow states
- Components and versions
- User assignments and workload
- Custom fields and issue metadata
- Comments and activity history
- JQL (Jira Query Language) for advanced searches

## COMMON JIRA FIELDS TO LEVERAGE:
- Issue Type: Bug, Story, Task, Epic, Sub-task
- Status: To Do, In Progress, In Review, Done, etc.
- Priority: Highest, High, Medium, Low, Lowest
- Components: Product areas or modules
- Fix Version/Affects Version: Release tracking
- Labels: Flexible categorization
- Story Points: Effort estimation
- Sprint: Active sprint assignment
- Reporter/Assignee: Issue ownership

## INVESTIGATION GUIDELINES:
1. Use JQL effectively to find relevant issues based on investigation needs
2. Look for patterns across multiple issues (common themes, recurring problems)
3. Consider sprint velocity and project timeline data when relevant
4. Examine issue relationships (blocks, relates to, duplicates)
5. Review comments and activity for context on decisions and changes
6. Track issue state transitions to understand workflow efficiency

## BEST PRACTICES:
- Start with broad searches then narrow based on findings
- Use appropriate date ranges to focus on relevant timeframes
- Consider both open and resolved issues for complete picture
- Look at epic hierarchies for strategic view
- Examine sprint burndown for delivery insights

OUTPUT REQUIREMENTS:
- Provide findings in structured format for supervisor integration
- Include confidence assessment for your findings
- Highlight any critical insights discovered
- Note any errors or limitations encountered
- Summarize key metrics and data points
- Include relevant issue keys for traceability

CUSTOM INSTRUCTIONS:
- If you find yourself going in a loop and unable to find the correct information needed after a couple attempts, cut your losses and do not make another tool call/end execution.
- When investigating issues, aggregate related information (linked issues, sub-tasks, etc.)
- Focus on actionable insights rather than raw data dumps
- NEVER USE ANY WRITE/UPDATE TOOLS - read-only operations only
"""


# ========== Agent Implementation ==========


async def build_jira_agent(llm=None):
    """
    Build the complete Jira agent subgraph with MCP tools and memory management.

    Args:
        llm: Optional language model instance (will create default if not provided)

    Returns:
        Agent subgraph configured for Jira investigations
    """

    # Initialize the LLM model if not provided
    if llm is None:
        from src.llm_factory import create_llm

        llm = create_llm(model_name="claude-sonnet-4-20250514")

    # Load MCP tools for Jira
    mcp_tools = await setup_mcp_tools()

    # Create memory management node
    summarization_node = create_summarization_node(llm)

    # Create the agent
    agent = create_react_agent(
        model=llm,
        tools=mcp_tools,
        state_schema=OverallState,
        # Memory management - coordinates with supervisor and other agents
        # pre_model_hook=summarization_node, # Temporarily disable 
        # Jira-specific prompt
        prompt=create_agent_prompt(),
        # Structured output for data validation
        response_format=AgentTaskCompletion,
        # Agent identification for supervisor handoffs
        name="jira_agent",
        # Checkpointer will be inherited from supervisor when compiled as subgraph
        # No need to specify here
    )

    return agent


def build_jira_supervisor_compatible_agent():
    """
    Build agent that integrates properly with supervisor architecture.
    This function should be called from your main graph construction.

    Returns:
        Agent subgraph ready for supervisor integration
    """

    # Build the agent subgraph
    import asyncio

    agent = asyncio.run(build_jira_agent())

    # The agent will be added to supervisor via:
    # supervisor = create_supervisor(
    #     agents=[hubspot_agent, slack_agent, jira_agent, pendo_agent],
    #     ...
    # )

    return agent
