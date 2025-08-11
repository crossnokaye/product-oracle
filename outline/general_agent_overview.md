# General Agent Architecture Template

This document provides a reusable template for creating individual agents (Hubspot, Slack, Jira, Pendo) that integrate with the supervisor subgraph architecture. Copy this template and customize the marked sections for each specific agent.

## Dependencies and Imports

```python
from typing import Annotated, TypedDict, Dict, List, Optional
from langchain_core.messages import AnyMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langmem.short_term import SummarizationNode, RunningSummary
from langchain_core.messages.utils import count_tokens_approximately
from pydantic import BaseModel, Field
from langchain.chat_models import init_chat_model

# Import BaseState from your state transformations
from state_transformations_overview import BaseState
```

## State Schema

```python
class AgentState(BaseState):
    """
    Standard agent state schema - compatible with supervisor transformations
    Inherits messages and context from BaseState
    """
    # Core task information from supervisor
    current_task: str                           # Latest task from supervisor (messages[-1].content)
    
    # Investigation context (passed from state transformations)
    product_context_summary: str               # Company product summary
    product_manager_context_summary: str       # Product manager verticals summary  
    investigation_plan: str                    # Investigation plan from brainstorm
    
    # Memory coordination (required for SummarizationNode)
    context: Dict[str, RunningSummary]         # Shared context for memory management
```

## Structured Output Models

```python
class AgentTaskCompletion(BaseModel):
    """Structured output model for agent task completion validation"""
    task_completed: bool = Field(description="Whether the assigned task was completed successfully")
    findings_summary: str = Field(description="Brief summary of key findings from investigation")
    data_quality: str = Field(default="good", description="Quality of retrieved data: poor, fair, good, excellent")
    confidence_score: float = Field(default=1.0, description="Confidence in findings (0.0-1.0)")
    next_steps: Optional[str] = Field(None, description="Recommended next steps or additional investigation needed")
    error_encountered: bool = Field(default=False, description="Whether any errors were encountered during investigation")
    error_details: Optional[str] = Field(None, description="Details of any errors encountered")

class AgentDataSummary(BaseModel):
    """Structured model for organizing agent findings"""
    data_source: str = Field(description="Source of the data (e.g., 'hubspot', 'slack', 'jira', 'pendo')")
    key_insights: List[str] = Field(description="List of key insights discovered")
    data_points: Dict[str, str] = Field(description="Structured data points and their values")
    recommendations: List[str] = Field(description="Recommendations based on findings")
```

## MCP Tools Configuration

```python
async def setup_mcp_tools():
    """
    Configure MCP client and retrieve tools for this agent
    
    CUSTOMIZE FOR EACH AGENT:
    - Update server_name to match agent type
    - Update command/args path to agent-specific MCP server
    - Add any agent-specific server configurations
    """
    
    client = MultiServerMCPClient({
        # CUSTOMIZE: Replace with agent-specific server name and configuration
        "AGENT_NAME_server": {  # e.g., "hubspot_server", "slack_server", etc.
            "command": "python",
            "args": ["/path/to/AGENT_NAME_mcp_server.py"],  # CUSTOMIZE: Agent-specific MCP server path
            "transport": "stdio",
        },
        # Add additional MCP servers if needed for this agent
    })
    
    try:
        mcp_tools = await client.get_tools()
        print(f"Successfully loaded {len(mcp_tools)} MCP tools")
        return mcp_tools
    except Exception as e:
        print(f"Error loading MCP tools: {e}")
        # Return empty list as fallback - agent will work without tools but with limited functionality
        return []
```

## Memory Management Configuration

```python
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
```

## Agent Implementation

```python
async def build_agent_subgraph():
    """
    Build the complete agent subgraph with MCP tools and memory management
    
    CUSTOMIZE FOR EACH AGENT:
    - Update agent name in comments and variables
    - Customize prompt for agent-specific behavior
    - Update response_format if using different structured output
    """
    
    # Initialize the LLM model
    model = init_chat_model("claude-sonnet-4-20250514")  # CUSTOMIZE: Model choice
    
    # Load MCP tools for this agent
    mcp_tools = await setup_mcp_tools()
    
    # Create memory management node
    summarization_node = create_summarization_node(model)
    
    # Create the agent
    agent = create_react_agent(
        model=model,
        tools=mcp_tools,
        state_schema=AgentState,
        
        # Memory management - coordinates with supervisor and other agents
        pre_model_hook=summarization_node,
        
        # CUSTOMIZE: Agent-specific prompt
        prompt=create_agent_prompt(),
        
        # Structured output for data validation
        response_format=AgentTaskCompletion,
        
        # CUSTOMIZE: Agent identification for supervisor handoffs
        name="AGENT_NAME_agent",  # e.g., "hubspot_agent", "slack_agent", etc.
        
        # Checkpointer will be inherited from supervisor when compiled as subgraph
        # No need to specify here
    )
    
    return agent

def create_agent_prompt():
    """
    Create agent-specific investigation prompt
    
    CUSTOMIZE FOR EACH AGENT:
    - Update system role description
    - Update data source information  
    - Update tool usage instructions
    - Update investigation guidelines
    """
    
    return """You are a specialized AGENT_NAME investigation agent working as part of a multi-agent system.

ROLE & RESPONSIBILITIES:
- You are an expert in navigating and extracting information from AGENT_DATA_SOURCE
- Focus ONLY on investigation tasks related to your data source
- Work sequentially with other agents coordinated by a supervisor
- Provide structured, actionable findings

INVESTIGATION CONTEXT:
- Current Task: {current_task}
- Investigation Plan: {investigation_plan}
- Product Context: {product_context_summary}
- Product Manager Context: {product_manager_context_summary}

DATA SOURCE EXPERTISE:
CUSTOMIZE THIS SECTION FOR EACH AGENT:
- For Hubspot: CRM data, customer relationships, sales pipeline, contact information
- For Slack: Internal communications, team discussions, project updates, announcements
- For Jira: Project management, tickets, development workflow, bug reports
- For Pendo: Product analytics, user behavior, feature usage, engagement metrics

TOOL USAGE INSTRUCTIONS:
CUSTOMIZE BASED ON AGENT'S MCP TOOLS:
1. Use your MCP tools to access AGENT_DATA_SOURCE systematically
2. Search for information directly related to the investigation plan
3. Extract relevant data points that address the current task
4. Cross-reference findings with the investigation context

INVESTIGATION GUIDELINES:
1. Stay focused on your data source - do not attempt to access other systems
2. Be thorough but efficient in your data gathering
3. Structure findings clearly with key insights and supporting data
4. Identify any data quality issues or limitations encountered
5. Suggest follow-up actions if additional investigation is needed

OUTPUT REQUIREMENTS:
- Provide findings in structured format for supervisor integration
- Include confidence assessment for your findings
- Highlight any critical insights discovered
- Note any errors or limitations encountered

Remember: You are part of a coordinated investigation. Focus on your expertise area and provide comprehensive findings for the supervisor to integrate with other agents' results."""
```
## Integration with Supervisor

```python
def build_supervisor_compatible_agent():
    """
    Build agent that integrates properly with supervisor architecture
    This function should be called from your main graph construction
    """
    
    # Build the agent subgraph
    agent = build_agent_subgraph()
    
    # The agent will be added to supervisor via:
    # supervisor = create_supervisor(
    #     agents=[hubspot_agent, slack_agent, jira_agent, pendo_agent],
    #     ...
    # )
    
    return agent


# State transformation compatibility (called by supervisor)
def transform_supervisor_to_agent_state(supervisor_state) -> dict:
    """
    Transform SupervisorState to AgentState format
    This function is used in the state transformation wrappers
    """
    return {
        "messages": supervisor_state["messages"],
        "context": supervisor_state.get("context", {}),
        "current_task": supervisor_state["messages"][-1].content if supervisor_state["messages"] else "",
        "product_context_summary": "product_context_summary.txt",  # CUSTOMIZE: file path or content
        "product_manager_context_summary": "product_manager_context_summary.txt",  # CUSTOMIZE: file path
        "investigation_plan": supervisor_state.get("investigation_plan", "")
    }

def transform_agent_to_supervisor_state(agent_result) -> dict:
    """
    Transform agent result back to supervisor format
    Used in state transformation wrappers
    """
    return {
        "messages": agent_result["messages"],
        "context": agent_result.get("context", {}),
        # Structured response will be captured by supervisor
        "agent_summary": agent_result.get("structured_response", "")
    }
```

## Copy-Paste Customization Checklist

When creating each specific agent, customize these sections:

### 1. **Agent Identity** (Search and replace):
- Replace `AGENT_NAME` with: `hubspot`, `slack`, `jira`, or `pendo`
- Replace `AGENT_DATA_SOURCE` with the specific data source name

### 2. **MCP Configuration**:
- Update `setup_mcp_tools()` with agent-specific server configuration
- Update file paths to agent-specific MCP server implementations

### 3. **Agent Prompt**:
- Customize `create_agent_prompt()` with agent-specific:
  - Data source expertise description
  - Tool usage instructions
  - Investigation guidelines specific to that platform

### 4. **Context Files**:
- Update paths to product context files if different per agent
- Customize any agent-specific context requirements

### 5. **Model Selection**:
- Optionally customize model choice for specific agent needs
- Keep consistent across agents for best coordination

## Usage Example

```python
# Example: Creating Hubspot Agent
# 1. Copy this entire template to hubspot_agent.py
# 2. Replace all AGENT_NAME with "hubspot" 
# 3. Replace AGENT_DATA_SOURCE with "Hubspot CRM"
# 4. Update MCP server path in setup_mcp_tools()
# 5. Customize the prompt in create_agent_prompt()
# 6. Build and integrate with supervisor

async def create_hubspot_agent():
    return await build_agent_subgraph()

# Repeat for slack_agent.py, jira_agent.py, pendo_agent.py
```

