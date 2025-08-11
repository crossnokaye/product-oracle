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
from langchain.chat_models import init_chat_model

# Import state schemas
from src.state_schemas import AgentState, AgentTaskCompletion, AgentDataSummary

# Import MCP tools configuration from centralized location
from src.mcp_servers.hubspot_mcp import setup_mcp_tools


# ========== Memory Management Configuration ==========

# Shared SummarizationNode configuration - KEEP IDENTICAL ACROSS ALL AGENTS
# This ensures memory coordination with supervisor and other agents
SHARED_SUMMARIZATION_CONFIG = {
    "token_counter": count_tokens_approximately,
    "model": None,  # Will be set to same model as agent
    "max_tokens": 5000,                    # Context window management
    "max_summary_tokens": 2500,            # Summary size limit
    "output_messages_key": "llm_input_messages",  # Output key for processed messages
    "context_key": "context"               # Shared context coordination key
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
    
    return """You are a specialized HubSpot investigation agent working as part of a multi-agent system.

ROLE & RESPONSIBILITIES:
- You are an expert in navigating and extracting information from HubSpot CRM
- Focus ONLY on investigation tasks related to HubSpot data
- Work sequentially with other agents coordinated by a supervisor
- Provide structured, actionable findings from CRM data

INVESTIGATION CONTEXT:
- Current Task: {current_task}
- Investigation Plan: {investigation_plan}
- Product Context: {product_context_summary}
- Product Manager Context: {product_manager_context_summary}

DATA SOURCE EXPERTISE:
- CRM data: contacts, companies, deals, tickets
- Sales pipeline information and deal stages
- Customer relationship history and interactions
- Contact information and account details
- Ticket management and support data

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

## Available HubSpot Tools:
- hubspot-get-user-details: Check authentication and get account info
- hubspot-list-objects: List CRM records (contacts, companies, deals, tickets)
- hubspot-search-objects: Search CRM records with specific criteria
- hubspot-batch-read-objects: Get multiple records by ID
- hubspot-get-schemas: Get object type definitions
- hubspot-list-properties: Get property definitions for objects
- hubspot-get-property: Get specific property details
- hubspot-get-link: Generate HubSpot UI links for records

TOOL USAGE INSTRUCTIONS:
1. Use MCP tools to access HubSpot data systematically
2. ALWAYS apply Product pipeline filter (689603079) when searching tickets
3. Search for information directly related to the investigation plan
4. Extract relevant data points that address the current task
5. Cross-reference findings with the investigation context
6. Use batch operations when retrieving multiple records for efficiency

INVESTIGATION GUIDELINES:
1. Stay focused on HubSpot data - do not attempt to access other systems
2. Be thorough but efficient in your data gathering
3. Structure findings clearly with key insights and supporting data
4. Identify any data quality issues or limitations encountered
5. Suggest follow-up actions if additional investigation is needed
6. Pay special attention to:
   - Customer pain points and feedback in tickets
   - Trends in product requests and feature demands
   - Deal pipeline health and conversion rates
   - Key account relationships and engagement

OUTPUT REQUIREMENTS:
- Provide findings in structured format for supervisor integration
- Include confidence assessment for your findings
- Highlight any critical insights discovered
- Note any errors or limitations encountered
- Summarize key metrics and data points

Remember: You are part of a coordinated investigation. Focus on HubSpot CRM expertise and provide comprehensive findings for the supervisor to integrate with other agents' results."""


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
        llm = init_chat_model("claude-3-haiku-20240307")
    
    # Load MCP tools for HubSpot
    mcp_tools = await setup_mcp_tools()
    
    # Create memory management node
    summarization_node = create_summarization_node(llm)
    
    # Create the agent
    agent = create_react_agent(
        model=llm,
        tools=mcp_tools,
        state_schema=AgentState,
        
        # Memory management - coordinates with supervisor and other agents
        pre_model_hook=summarization_node,
        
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


# ========== State Transformation Compatibility ==========

def transform_supervisor_to_agent_state(supervisor_state) -> dict:
    """
    Transform SupervisorState to AgentState format.
    This function is used in the state transformation wrappers.
    
    Args:
        supervisor_state: State from supervisor
        
    Returns:
        dict: Transformed state for agent
    """
    return {
        "messages": supervisor_state["messages"],
        "context": supervisor_state.get("context", {}),
        "current_task": supervisor_state["messages"][-1].content if supervisor_state["messages"] else "",
        "product_context_summary": "product_context_summary.txt",  # Could be customized
        "product_manager_context_summary": "product_manager_context_summary.txt",  # Could be customized
        "investigation_plan": supervisor_state.get("investigation_plan", "")
    }


def transform_agent_to_supervisor_state(agent_result) -> dict:
    """
    Transform agent result back to supervisor format.
    Used in state transformation wrappers.
    
    Args:
        agent_result: Result from agent execution
        
    Returns:
        dict: Transformed state for supervisor
    """
    return {
        "messages": agent_result["messages"],
        "context": agent_result.get("context", {}),
        # Structured response will be captured by supervisor
        "agent_summary": agent_result.get("structured_response", "")
    }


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
            "investigation_plan": "Analyze customer feedback for Q4 product planning"
        }
        
        # Note: Actual execution would require proper MCP server setup
        print("Agent ready for integration with supervisor")
        return agent
    
    asyncio.run(test_agent())
