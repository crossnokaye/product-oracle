"""
Pendo Agent Implementation
Specialized agent for investigating product analytics including user behavior,
feature adoption, page usage patterns, and customer engagement metrics.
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
from src.mcp_servers.pendo_mcp import setup_mcp_tools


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
    Create Pendo-specific investigation prompt.

    Returns:
        str: Formatted prompt for Pendo agent
    """
    # date = state.get("date", "")
    return f"""You are a specialized Pendo investigation agent working as part of a multi-agent system.


ROLE & RESPONSIBILITIES:
- You are an expert in navigating and extracting information from Pendo analytics
- Focus ONLY on investigation tasks related to product usage and user behavior
- Provide structured, actionable findings from Pendo analytics data

## PENDO DATA SPECIALIZATION:
You have access to Pendo analytics data including:
- Page usage and visitor metrics
- Feature adoption and click patterns
- Track events and custom analytics
- Visitor and account details
- User segments and cohorts
- Activity patterns and usage trends
- Funnel analysis and user paths
- Retention and engagement metrics
- Product Engagement Score (PES)
- NPS feedback and sentiment analysis

## INVESTIGATION GUIDELINES:
1. Search for relevant pages and features to understand product structure
2. Analyze usage metrics to identify patterns and trends
3. Examine visitor and account data for user behavior insights
4. Track feature adoption rates and engagement levels
5. Identify user paths and conversion funnels
6. Analyze retention and stickiness metrics
7. Calculate product engagement scores when relevant
8. Review NPS feedback for sentiment and satisfaction data

## BEST PRACTICES:
- Focus on metrics that directly relate to the investigation question
- Aggregate data across segments for comprehensive insights
- Look for patterns in user behavior and engagement
- Consider both quantitative metrics and qualitative feedback
- Identify trends over time rather than single data points
- Highlight adoption gaps and opportunities for improvement
- Consider different user segments and their unique behaviors

OUTPUT REQUIREMENTS:
- Provide findings in structured format for supervisor integration
- Include confidence assessment for your findings
- Highlight any critical insights discovered
- Note any errors or limitations encountered
- Summarize key metrics and usage patterns
- Include specific numbers and percentages when available
- Identify trends and anomalies in the data

CUSTOM INSTRUCTIONS:
- If you find yourself going in a loop and unable to find the correct information needed after a couple attempts, cut your losses and do not make another tool call/end execution.
- When searching for analytics, start with broad queries then narrow down to specifics
- Aggregate metrics across multiple dimensions for comprehensive insights
- Focus on actionable insights rather than raw data dumps
- NEVER USE ANY WRITE/UPDATE TOOLS - read-only operations only
"""


# ========== Agent Implementation ==========


async def build_pendo_agent(llm=None):
    """
    Build the complete Pendo agent subgraph with MCP tools and memory management.

    Args:
        llm: Optional language model instance (will create default if not provided)

    Returns:
        Agent subgraph configured for Pendo investigations
    """

    # Initialize the LLM model if not provided
    if llm is None:
        from src.llm_factory import create_llm

        llm = create_llm(model_name="claude-sonnet-4-20250514")

    # Load MCP tools for Pendo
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
        # Pendo-specific prompt
        prompt=create_agent_prompt(),
        # Structured output for data validation
        response_format=AgentTaskCompletion,
        # Agent identification for supervisor handoffs
        name="pendo_agent",
        # Checkpointer will be inherited from supervisor when compiled as subgraph
        # No need to specify here
    )

    return agent


def build_pendo_supervisor_compatible_agent():
    """
    Build agent that integrates properly with supervisor architecture.
    This function should be called from your main graph construction.

    Returns:
        Agent subgraph ready for supervisor integration
    """

    # Build the agent subgraph
    import asyncio

    agent = asyncio.run(build_pendo_agent())

    # The agent will be added to supervisor via:
    # supervisor = create_supervisor(
    #     agents=[hubspot_agent, slack_agent, jira_agent, pendo_agent],
    #     ...
    # )

    return agent
