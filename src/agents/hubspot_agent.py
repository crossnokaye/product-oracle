"""
HubSpot Agent Implementation
Specialized agent for investigating HubSpot CRM data including sales pipeline,
contacts, accounts, and tickets with mandatory Product pipeline filtering.
"""

from typing import Annotated, TypedDict, Dict, List, Optional, Any
from langchain_core.messages import AnyMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent
from langchain_core.messages.utils import count_tokens_approximately
from pydantic import BaseModel, Field

# Import state schemas
from src.state_schemas import OverallState, AgentTaskCompletion, AgentDataSummary, ToolOutputSummary

# Import MCP tools configuration from centralized location
from src.mcp_servers.hubspot_mcp import setup_mcp_tools


# ========== Memory Management Configuration ==========

async def custom_memory_management_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
    """
    Custom pre_model_hook to manage large tool outputs.
    Examines last 5 messages for context and summarizes tool outputs over 2500 tokens.
    """
    messages = state.get("messages", [])
    
    if not messages:
        return state
    
    # Get the last message
    last_message = messages[-1]
    
    # Only process ToolMessages
    if not isinstance(last_message, ToolMessage):
        return state
    
    # Count tokens in the tool output
    content = last_message.content if isinstance(last_message.content, str) else str(last_message.content)
    token_count = count_tokens_approximately(content)
    
    # If under threshold, return unchanged
    if token_count <= 2500:
        return state
    
    try:
        # Get context from last 5 messages for better summarization
        context_messages = messages[-5:] if len(messages) >= 5 else messages
        context_str = "\n".join([
            f"{msg.__class__.__name__}: {msg.content[:500] if hasattr(msg, 'content') else str(msg)[:500]}" 
            for msg in context_messages[:-1]  # Exclude the tool message itself
        ])
        
        # Get or create LLM instance
        from src.llm_factory import create_llm
        llm = create_llm(model_name="claude-sonnet-4-20250514")
        
        # Create structured summarization prompt
        summary_prompt = f"""You are analyzing a large tool output that needs to be condensed while preserving ALL critical information for a HubSpot investigation.

CONTEXT (Last few messages):
{context_str}

TOOL OUTPUT TO SUMMARIZE:
Tool Name: {last_message.name if hasattr(last_message, 'name') else 'Unknown'}
Original Token Count: {token_count}

{content}

TASK:
Based on the conversation context, extract and organize the most relevant information from this tool output.
Focus on data that directly addresses the investigation at hand.
Preserve ALL metrics, names, dates, IDs, and actionable insights.
Target summary length: Less than 1000 tokens while maintaining data completeness."""

        # Get structured summary using the Pydantic model
        structured_llm = llm.with_structured_output(ToolOutputSummary)
        summary_result = await structured_llm.ainvoke(summary_prompt)
        
        # Format the structured output into a readable summary
        formatted_summary = f"""[SUMMARIZED: {token_count} → ~{count_tokens_approximately(summary_result.summary_content)} tokens]

{summary_result.summary_content}

Key Data Points:
{chr(10).join(f'• {point}' for point in summary_result.key_data_points[:10])}

{f"Metrics: {', '.join(f'{k}: {v}' for k, v in list(summary_result.metrics_preserved.items())[:10])}" if summary_result.metrics_preserved else ""}

{f"Entities: {', '.join(summary_result.entities_mentioned[:10])}" if summary_result.entities_mentioned else ""}

{f"Action Items:{chr(10)}{chr(10).join(f'• {item}' for item in summary_result.action_items[:5])}" if summary_result.action_items else ""}

Data Completeness: {summary_result.data_completeness:.0%}"""
        
        # Modify the content of the existing message in-place to avoid duplicate tool_call_id
        # This preserves the original ToolMessage structure while updating its content
        last_message.content = formatted_summary
        
        # Return the state with the modified message (no need to replace the message)
        return state
        
    except Exception as e:
        # Log error and return original state if summarization fails
        print(f"Warning: Tool output summarization failed: {e}. Proceeding with original message.")
        return state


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
- NEVER USE ANY WRITE TOOLS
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

    # Create the agent
    agent = create_react_agent(
        model=llm,
        tools=mcp_tools,
        state_schema=OverallState,
        # Custom memory management hook for large tool outputs
        pre_model_hook=custom_memory_management_hook,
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


def build_hubspot_supervisor_compatible_agent():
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
