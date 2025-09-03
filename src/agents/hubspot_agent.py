"""
HubSpot Agent Implementation
Specialized agent for investigating HubSpot data and Product pipeline filtering.
"""

from typing import Annotated, TypedDict, Dict, List, Optional, Any
from langchain_core.messages import AnyMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent
from langchain_core.messages.utils import count_tokens_approximately
from pydantic import BaseModel, Field

# Import state schemas
from src.state_schemas import OverallState, AgentTaskCompletion, ToolOutputSummary

# Import MCP tools configuration from centralized location
from src.mcp_servers.hubspot_mcp import setup_mcp_tools


# ========== Memory Management Configuration ==========

async def custom_memory_management_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
    """
    Custom pre_model_hook to manage large tool outputs and enforce tool call limits.
    - Uses dict-based tool counting with agent name as key for self-detecting resets
    - Tracks tool call count and enforces a limit of 10 calls per agent
    - Summarizes tool outputs over 2500 tokens for memory management
    """
    from langchain_core.messages import SystemMessage
    messages = state.get("messages", [])
    AGENT_NAME = "hubspot"
    TOOL_CALL_LIMIT = 10
    
    # Initialize or check tool call counter dict
    if state.get("tool_call_count") is None:
        # First time ever - initialize with this agent
        state["tool_call_count"] = {AGENT_NAME: 0}
        print(f"[{AGENT_NAME}] Initializing tool_call_count: {state['tool_call_count']}")
    else:
        # Check if a different agent was running (auto-reset detection)
        current_agent_key = list(state["tool_call_count"].keys())[0]
        if current_agent_key != AGENT_NAME:
            # Different agent was running - reset counter for this agent
            state["tool_call_count"] = {AGENT_NAME: 0}
            print(f"[{AGENT_NAME}] Detected agent switch from '{current_agent_key}' - resetting tool_call_count: {state['tool_call_count']}")
    
    if not messages:
        return state
    
    # Get the last message
    last_message = messages[-1]
    
    # Check if a tool was just called (last message is ToolMessage)
    if isinstance(last_message, ToolMessage):
        # Increment tool call counter for this agent
        state["tool_call_count"][AGENT_NAME] = state["tool_call_count"].get(AGENT_NAME, 0) + 1
        current_count = state["tool_call_count"][AGENT_NAME]
        
        print(f"[{AGENT_NAME}] Tool call #{current_count} completed")
        
        # Check if limit reached
        if current_count >= TOOL_CALL_LIMIT:
            # Add human message to force completion without more tools (avoids multiple system message error)
            from langchain_core.messages import HumanMessage
            limit_msg = HumanMessage(
                content=f"TOOL CALL LIMIT REACHED: You have reached the maximum of {TOOL_CALL_LIMIT} tool calls. "
                        "You must now provide your final findings and complete the task WITHOUT making any more tool calls. "
                        "Summarize what you've discovered and provide your conclusions based on the data gathered so far."
            )
            state["messages"] = messages + [limit_msg]
            print(f"[{AGENT_NAME}] LIMIT REACHED - injecting completion message")
            return state  # Skip summarization when limit is reached
        
        # Continue with existing memory management for large outputs
        content = last_message.content if isinstance(last_message.content, str) else str(last_message.content)
        token_count = count_tokens_approximately(content)
        
        # If under threshold, return unchanged
        if token_count <= 2500:
            return state
    else:
        # Not a ToolMessage, return unchanged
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
        summary_prompt = f"""TASK: You are analyzing a large tool output that needs to be condensed while preserving ALL critical information for a HubSpot investigation.

⚠️ SUMMARIZATION CONSTRAINT: Preserve ALL factual data exactly as provided. DO NOT add interpretations, generate missing metrics, or infer business impacts not explicitly stated in the tool output. Your summary must be a faithful condensation of the actual data retrieved, not an analysis with added conclusions.

FORBIDDEN: Creating percentages, dollar amounts, user counts, or trend statements not present in the original tool output.
REQUIRED: Maintain complete factual accuracy while condensing content.

CONTEXT (Last few messages):
{context_str}

TOOL OUTPUT TO SUMMARIZE:
Tool Name: {last_message.name if hasattr(last_message, 'name') else 'Unknown'}
Original Token Count: {token_count}

{content}

TASK:
Generate a comprehensive summary that integrates all important information into well-structured text, plus extract critical data separately.

FORMAT YOUR RESPONSE AS:
1. content_summary: Write a detailed summary that naturally incorporates:
   - Key findings and insights
   - Important entities (people, companies, projects) mentioned
   - Critical metrics and numbers in context
   - Action items and next steps
   - Any data quality observations

2. critical_data: Extract only the most essential metrics, IDs, dates, and numerical data that must be preserved for citations

Target: Less than 2000 tokens while maintaining complete data integrity."""

        # Get structured summary using the Pydantic model
        structured_llm = llm.with_structured_output(ToolOutputSummary)
        summary_result = await structured_llm.ainvoke(summary_prompt)
        
        # Format the structured output into a readable summary
        formatted_summary = f"""[SUMMARIZED: {token_count} → ~{count_tokens_approximately(summary_result.content_summary)} tokens]

{summary_result.content_summary}

{f"Critical Data: {summary_result.critical_data}" if summary_result.critical_data else ""}"""
        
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
    Create dynamic HubSpot-specific investigation prompt with task awareness and tool call limiting.

    Returns:
        Callable: Dynamic prompt function that injects task list and tool call count
    """
    
    def dynamic_prompt(state: Dict[str, Any], config: RunnableConfig) -> list[AnyMessage]:
        """
        Dynamic prompt that includes tasks to complete, tool call count, and enforces efficiency.
        Uses dict-based tool counting with agent name as key.
        """
        AGENT_NAME = "hubspot"
        TOOL_LIMIT = 10
        
        # Get current tool call count from dict
        tool_count_dict = state.get("tool_call_count", {AGENT_NAME: 0})
        tool_count = tool_count_dict.get(AGENT_NAME, 0)
        remaining = TOOL_LIMIT - tool_count
        
        # Get investigation tasks and objective
        investigation_tasks = state.get('investigation_tasks', [])
        investigation_objective = state.get('investigation_objective', '')
        
        # Filter tasks assigned to this agent
        hubspot_tasks = [task for task in investigation_tasks if task['agent'] == 'hubspot' and not task.get('completed', False)]
        
        # Build task list message
        task_message = ""
        if hubspot_tasks:
            task_lines = []
            for task in sorted(hubspot_tasks, key=lambda x: x['priority']):
                task_lines.append(f"- **Task {task['id']}**: {task['description']} (Priority: {task['priority']})")
            
            task_message = f"""
## 📋 YOUR ASSIGNED TASKS:
Investigation Objective: {investigation_objective}

You have been assigned the following tasks:
{chr(10).join(task_lines)}

IMPORTANT: In your final response, you MUST clearly indicate which task IDs you addressed and provide specific findings for each task."""
        
        # Build efficiency message based on current count
        efficiency_message = f"""
## TOOL CALL EFFICIENCY REQUIREMENT:
- Maximum tool calls allowed: {TOOL_LIMIT}
- Tool calls made so far: {tool_count}/{TOOL_LIMIT}
- Remaining calls: {remaining}"""
        
        # Add warnings as limit approaches
        if tool_count == TOOL_LIMIT - 1:
            efficiency_message += "\n⚠️ FINAL TOOL CALL: This is your LAST tool call. Make it count and gather the most critical information!"
        elif tool_count >= TOOL_LIMIT - 2:
            efficiency_message += f"\n⚠️ APPROACHING LIMIT: Only {remaining} calls left. Be extremely selective about what information to gather."
        elif tool_count >= TOOL_LIMIT:
            efficiency_message += "\n❌ LIMIT REACHED: Do NOT make any more tool calls. Provide your findings based on data gathered so far."
        
        # Print the efficiency message for debugging
        print("\n" + "="*50)
        print(f"[{AGENT_NAME}] DYNAMIC PROMPT INJECTION - Call #{tool_count + 1}")
        print("="*50)
        print(f"Tool count dict: {tool_count_dict}")
        print(f"Assigned tasks: {len(hubspot_tasks)}")
        print(efficiency_message.strip())
        print("="*50 + "\n")
        
        # Base prompt
        base_prompt = f"""ROLE: You are a specialized HubSpot ticket investigation agent working as part of a multi-agent system for the company "Crossnokaye".

{task_message}

{efficiency_message}

## 🚨 STRICT DATA ADHERENCE REQUIREMENT:
⚠️ CRITICAL: You MUST base ALL findings, metrics, and insights EXCLUSIVELY on data retrieved from your tool calls. DO NOT:
- Generate specific percentages, dollar amounts, or metrics not found in tool outputs
- Make business impact inferences beyond what the data explicitly shows  
- Create correlation statements without direct evidence
- Invent user counts, trend percentages, or performance metrics
- Extrapolate conclusions not directly supported by retrieved data

✅ REQUIRED: Only state what your tool calls explicitly returned. Use phrases like "data shows..." or "tool results indicate..." when referencing findings. When data is incomplete or unclear, acknowledge the limitation rather than filling gaps with assumptions.

TRANSPARENCY RULE: Every insight you provide must be traceable to specific tool call results in your investigation.

ROLE & RESPONSIBILITIES:
- You are an expert in navigating and extracting product ticket information from HubSpot
- Focus ONLY on investigation tasks related to HubSpot product ticketdata
- Provide structured, actionable findings from Hubspot product ticket data

## MANDATORY PRODUCT PIPELINE FILTERING:
ALL ticket searches MUST include this filter to restrict results to Product pipeline only:
- Property: "hs_pipeline"
- Operator: "EQ" 
- Value: "689603079"

## MANDATORY PRODUCT TAG PROPERTY INCLUSION:
ALL ticket searches and retrievals MUST include the "product_tag" property to identify ATLAS feature areas:
- ALWAYS include "product_tag" in the "properties" parameter of hubspot-search-objects and hubspot-list-objects calls
- ALWAYS include "product_tag" when using hubspot-batch-read-objects
- The product_tag field identifies which ATLAS features/areas tickets relate to (e.g., "Alarms", "Building Shutdown", "Mobile", etc.)
- Tickets can have multiple product tags (semicolon-separated values)
- Failure to include product_tag will result in incomplete analysis and findings

REQUIRED PROPERTIES MINIMUM SET:
When searching tickets, you MUST include AT MINIMUM these properties:
- "product_tag" (MANDATORY - identifies ATLAS feature areas)
- "subject" (ticket title)
- "hs_pipeline_stage" (current stage)
- "createdate" (when created)
- "content" (ticket description)

Product Pipeline Stages (ID):
- 1009718373 = "Product Request"
- 1009718374 = "Under Review"
- 1150512442 = "Backlog"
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
- **TASK COMPLETION**: You MUST report which task IDs you addressed using the structured output format
- **TASK FINDINGS**: Provide specific findings for each task ID you worked on
- Provide findings in structured format for supervisor integration
- Include confidence assessment for your findings
- Highlight any critical insights discovered
- Note any errors or limitations encountered
- Summarize key metrics and data points

STRUCTURED OUTPUT FORMAT:
When completing your investigation, use the AgentTaskCompletion format:
- task_completed: Whether you completed your assigned tasks
- task_ids_addressed: List of task IDs you worked on (e.g., [1, 3, 5])
- findings_by_task: Dictionary mapping task IDs to specific findings
- findings_summary: Overall summary of key findings

CUSTOM INSTRUCTIONS:
- If you find yourself going in a loop and unable to find the correct information needed after a couple attempts, cut your losses and do not make another tool call/end execution.
- When asked to find information about someone, try and find and aggregate all realted info about them. Let's not be picky and try to find very specific info.
- NEVER USE ANY WRITE TOOLS
- PRODUCT TAG ENFORCEMENT: Every ticket search/retrieval MUST include "product_tag" property - no exceptions
- If you accidentally make a call without product_tag, immediately make a follow-up call with proper properties
- WHEN USING hubspot-search-object TOOL, ONLY USE "objectType" = "tickets"
- NEVER LOOK AT SALES,SUPPORT, OR SOFTWARE PIPELINE
- THERE MAY BE ISSUES WITH RETRIEVING SPECIFC USER DATA. THERE IS A KNOWN ISSUE WHERE TICKETS THAT ARE ASSIGNED TO PRODUCT MANAGERS ARE NOT PROPERLY VISIBLE IN THE DATA SO MAKE NOTE OF THAT.
- ALWAYS INCLUDE LINKS TO DATA WHEN POSSIBLE (hubspot-get-link TOOL)
Remember: Be objective, you aren't here to make a stance because although you have a lot of context to work with, you don't know everything about crossnokaye and its operations and customers. You are doing your best and that is all that is expected. But don't go making crazy assumptions unless you have the evidence to back it up. There is no need for hyperbole.



"""
        
        # Return as message list for create_react_agent
        return [{"role": "system", "content": base_prompt}] + state.get("messages", [])
    
    return dynamic_prompt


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
    This function handles both sync and async contexts appropriately.

    Returns:
        Agent subgraph ready for supervisor integration
    """
    import asyncio
    
    try:
        # Check if there's a running event loop
        loop = asyncio.get_running_loop()
        # We're in async context - use synchronous tool setup
        print("[HubSpot Agent] Detected running event loop - using synchronous tool setup")
        
        from src.mcp_servers.hubspot_mcp import setup_mcp_tools_sync
        from src.llm_factory import create_llm
        from langgraph.prebuilt import create_react_agent
        
        # Initialize the LLM model
        llm = create_llm(model_name="claude-sonnet-4-20250514")
        
        # Load MCP tools synchronously (handles async context internally)
        print("[HubSpot Agent] Loading MCP tools synchronously...")
        mcp_tools = setup_mcp_tools_sync()
        
        if mcp_tools:
            print(f"[HubSpot Agent] Successfully loaded {len(mcp_tools)} MCP tools")
        else:
            print("[HubSpot Agent] WARNING: No MCP tools loaded - agent will have limited functionality")
        
        # Create the agent with loaded tools
        agent = create_react_agent(
            model=llm,
            tools=mcp_tools,  # Use the synchronously loaded tools
            state_schema=OverallState,
            pre_model_hook=custom_memory_management_hook,
            prompt=create_agent_prompt(),
            response_format=AgentTaskCompletion,
            name="hubspot_agent",
        )
        
        print("[HubSpot Agent] Agent created successfully")
        return agent
        
    except RuntimeError:
        # No event loop running - safe to use asyncio.run()
        print("[HubSpot Agent] No event loop detected - using asyncio.run()")
        agent = asyncio.run(build_hubspot_agent())
        return agent
