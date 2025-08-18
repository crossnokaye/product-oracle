"""
Pendo Agent Implementation
Specialized agent for investigating product analytics including user behavior,
feature adoption, page usage patterns, and customer engagement metrics.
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
from src.mcp_servers.pendo_mcp import setup_mcp_tools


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
        summary_prompt = f"""You are analyzing a large tool output that needs to be condensed while preserving ALL critical information for a product analytics investigation.

CONTEXT (Last few messages):
{context_str}

TOOL OUTPUT TO SUMMARIZE:
Tool Name: {last_message.name if hasattr(last_message, 'name') else 'Unknown'}
Original Token Count: {token_count}

{content}

TASK:
Based on the conversation context, extract and organize the most relevant information from this tool output.
Focus on data that directly addresses the product analytics investigation at hand.
Preserve ALL user behavior, features, metrics, dates, IDs, and actionable insights.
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

    # Create the agent
    agent = create_react_agent(
        model=llm,
        tools=mcp_tools,
        state_schema=OverallState,
        # Custom memory management hook for large tool outputs
        pre_model_hook=custom_memory_management_hook,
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
