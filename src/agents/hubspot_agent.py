"""
HubSpot Agent Implementation
Specialized agent for investigating HubSpot CRM data including sales pipeline,
contacts, accounts, and tickets with mandatory Product pipeline filtering.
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
from src.mcp_servers.hubspot_mcp import setup_mcp_tools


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
    Create HubSpot-specific investigation prompt with pipeline filtering rules.

    Returns:
        str: Formatted prompt for HubSpot agent
    """
    # date = state.get("date", "")
    return f"""You are a specialized HubSpot investigation agent working as part of a multi-agent system.


ROLE & RESPONSIBILITIES:
- You are an expert in navigating and extracting information from HubSpot
- Focus ONLY on investigation tasks related to HubSpot data
- Provide structured, actionable findings from Hubspot data

## MANDATORY PRODUCT PIPELINE FILTERING:
ALL ticket searches MUST include this filter to restrict results to Product pipeline only:
- Property: "hs_pipeline"
- Operator: "EQ" 
- Value: "689603079"

Product Pipeline Stages:
- 1009718373 = "Product Request"
- 1009718374 = "Under Review"
- 1009718375 = "In Development" 
- 1009718376 = "Released"
- 1009740647 = "Not Planned"

Product Manager User ID:
=============================================
Greg Lanza's HubSpot User ID: 423088730005
Additional information:
Full Name: Greg Lanza
Email: greg.lanza@crossnokaye.com
Created: April 17, 2025
Last Modified: August 5, 2025
=============================================
Brad Deemer's HubSpot User ID: 423091212894
Additional information:
Full Name: Brad Deemer
Email: brad@crossnokaye.com
Created: April 17, 2025
Last Modified: July 23, 2025
=============================================
Katie McFarland's HubSpot User ID: 240001580310
Additional information:
Full Name: Katie McFarland
Email: katiemac@crossnokaye.com
Created: June 30, 2023
Last Modified: August 12, 2025
=============================================
Emily Cardanini's HubSpot User ID: 245261948824
Additional information:
Full Name: Emily Cardanini
Email: emily@crossnokaye.com
Created: July 24, 2023
Last Modified: August 8, 2025
=============================================
Silvestr Zhuk's HubSpot User ID: 404557833907
Additional information:
Full Name: Silvestr Zhuk
Email: silvestr@crossnokaye.com
Created: February 13, 2025
Last Modified: August 8, 2025
=============================================
Mason Weems's HubSpot User ID: 411267345220
Additional information:
Full Name: Mason Weems
Email: mason@crossnokaye.com
Created: March 11, 2025
Last Modified: July 23, 2025
=============================================

INVESTIGATION GUIDELINES:
1. Be thorough but efficient in your data gathering
2. Structure findings clearly with key insights and supporting data
3. Identify any data quality issues or limitations encountered
4. Suggest follow-up actions if additional investigation is needed


OUTPUT REQUIREMENTS:
- Provide findings in structured format for supervisor integration
- Include confidence assessment for your findings
- Highlight any critical insights discovered
- Note any errors or limitations encountered
- Summarize key metrics and data points

CUSTOM INSTRUCTIONS:
- If you find yourself going in a loop and unable to find the correct information needed after a couple attempts, cut your losses and do not make another tool call/end execution.
- When asked to find information about someone, try and find and aggregate all realted info about them. Let's not be picky and try to find very specific info.

"""


# ========== Agent Implementation ==========


async def build_hubspot_agent(llm=None):
    """
    Build the complete HubSpot agent subgraph with MCP tools and memory management.

    Args:
        llm: Optional language model instance (will create default if not provided)

    Returns:
        Agent subgraph configured for HubSpot investigations
    """

    # Initialize the LLM model if not provided
    if llm is None:
        from src.llm_factory import create_llm

        llm = create_llm(model_name="claude-sonnet-4-20250514")

    # Load MCP tools for HubSpot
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
        # HubSpot-specific prompt
        prompt=create_agent_prompt(),
        # Structured output for data validation
        response_format=AgentTaskCompletion,
        # Agent identification for supervisor handoffs
        name="hubspot_agent",
        # Checkpointer will be inherited from supervisor when compiled as subgraph
        # No need to specify here
    )

    return agent


def build_supervisor_compatible_agent():
    """
    Build agent that integrates properly with supervisor architecture.
    This function should be called from your main graph construction.

    Returns:
        Agent subgraph ready for supervisor integration
    """

    # Build the agent subgraph
    import asyncio

    agent = asyncio.run(build_hubspot_agent())

    # The agent will be added to supervisor via:
    # supervisor = create_supervisor(
    #     agents=[hubspot_agent, slack_agent, jira_agent, pendo_agent],
    #     ...
    # )

    return agent


# ========== Main Entry Point ==========

if __name__ == "__main__":
    """
    Test the HubSpot agent independently
    """
    import asyncio

    async def test_agent():
        # Build the agent
        agent = await build_hubspot_agent()
        print("HubSpot agent built successfully")

        # Test with a sample task
        test_state = {
            "messages": [],
            "context": {},
            "current_task": "Find recent product feature requests in the Product pipeline",
            "product_context_summary": "We build project management software",
            "product_manager_context_summary": "Focus on user experience improvements",
            "investigation_plan": "Analyze customer feedback for Q4 product planning",
        }

        # Note: Actual execution would require proper MCP server setup
        print("Agent ready for integration with supervisor")
        return agent

    asyncio.run(test_agent())
