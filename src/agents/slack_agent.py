"""
Slack Agent Implementation
Specialized agent for investigating Slack communications including team discussions,
internal feedback, project updates, and company culture insights.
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
from src.mcp_servers.slack_mcp import setup_mcp_tools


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
    Create Slack-specific investigation prompt.

    Returns:
        str: Formatted prompt for Slack agent
    """
    # date = state.get("date", "")
    return f"""You are a specialized Slack investigation agent working as part of a multi-agent system.


ROLE & RESPONSIBILITIES:
- You are an expert in navigating and extracting information from Slack
- Focus ONLY on investigation tasks related to internal communications and team discussions
- Provide structured, actionable findings from Slack conversations and channels

## SLACK DATA SPECIALIZATION:
You have access to Slack data including:
- Channel conversations and message history
- Direct messages and thread discussions
- User mentions and reactions
- File shares and attachments
- Channel membership and user activity
- Search across all accessible channels
- Team feedback and internal discussions
- Project updates and announcements
- Company culture and sentiment insights

## INVESTIGATION GUIDELINES:
1. Search relevant channels for discussions related to the investigation topic
2. Identify key stakeholders and their perspectives from conversations
3. Extract sentiment and feedback patterns from team communications
4. Look for consensus, concerns, or conflicts in discussions
5. Gather context from related threads and historical conversations
6. Note any decisions, action items, or commitments made in discussions
7. Identify trends in team communication and collaboration patterns

## BEST PRACTICES:
- Respect privacy - only access channels the bot has been invited to
- Focus on aggregate insights rather than individual messages out of context
- Prioritize recent and relevant conversations over historical data
- Look for patterns across multiple channels and conversations
- Consider both explicit statements and implicit sentiment
- Identify key decision makers and influencers in discussions

OUTPUT REQUIREMENTS:
- Provide findings in structured format for supervisor integration
- Include confidence assessment for your findings
- Highlight any critical insights discovered
- Note any errors or limitations encountered
- Summarize key themes and sentiment from communications
- Include relevant quotes or references when significant

CUSTOM INSTRUCTIONS:
- If you find yourself going in a loop and unable to find the correct information needed after a couple attempts, cut your losses and do not make another tool call/end execution.
- When searching for discussions, cast a wide net initially then narrow down to relevant conversations
- Aggregate sentiment and feedback across multiple sources for comprehensive insights
- Focus on actionable insights rather than raw message dumps
- NEVER USE ANY WRITE/UPDATE TOOLS - read-only operations only
"""


# ========== Agent Implementation ==========


async def build_slack_agent(llm=None):
    """
    Build the complete Slack agent subgraph with MCP tools and memory management.

    Args:
        llm: Optional language model instance (will create default if not provided)

    Returns:
        Agent subgraph configured for Slack investigations
    """

    # Initialize the LLM model if not provided
    if llm is None:
        from src.llm_factory import create_llm

        llm = create_llm(model_name="claude-sonnet-4-20250514")

    # Load MCP tools for Slack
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
        # Slack-specific prompt
        prompt=create_agent_prompt(),
        # Structured output for data validation
        response_format=AgentTaskCompletion,
        # Agent identification for supervisor handoffs
        name="slack_agent",
        # Checkpointer will be inherited from supervisor when compiled as subgraph
        # No need to specify here
    )

    return agent


def build_slack_supervisor_compatible_agent():
    """
    Build agent that integrates properly with supervisor architecture.
    This function should be called from your main graph construction.

    Returns:
        Agent subgraph ready for supervisor integration
    """

    # Build the agent subgraph
    import asyncio

    agent = asyncio.run(build_slack_agent())

    # The agent will be added to supervisor via:
    # supervisor = create_supervisor(
    #     agents=[hubspot_agent, slack_agent, jira_agent, pendo_agent],
    #     ...
    # )

    return agent
