"""
Jira Agent Implementation
Specialized agent for investigating Jira project management data including issues,
sprints, epics, projects, and development workflows.
"""

from typing import Annotated, TypedDict, Dict, List, Optional, Any
from datetime import datetime
from langchain_core.messages import AnyMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent
from langchain_core.messages.utils import count_tokens_approximately
from pydantic import BaseModel, Field

# Import state schemas
from src.state_schemas import OverallState, AgentTaskCompletion, ToolOutputSummary

# Import MCP tools configuration from centralized location
from src.mcp_servers.jira_mcp import setup_mcp_tools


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
    AGENT_NAME = "jira"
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
        
        # Get the original content before any summarization
        content = last_message.content if isinstance(last_message.content, str) else str(last_message.content)
        token_count = count_tokens_approximately(content)
        
        # If under threshold, log original and return unchanged
        if token_count <= 2500:
            # Log original content to appendix since no summarization needed
            tool_call_count = len(state.get("tool_call_appendix", [])) + 1
            citation_id = f"{tool_call_count}-{last_message.name if hasattr(last_message, 'name') else 'unknown'}-{AGENT_NAME}"
            
            # Extract tool input
            tool_input = {}
            if len(messages) >= 2:
                prev_msg = messages[-2]
                if hasattr(prev_msg, 'tool_calls') and prev_msg.tool_calls:
                    for tool_call in prev_msg.tool_calls:
                        if isinstance(tool_call, dict):
                            tool_input = tool_call.get('args', {})
                            break
            
            # Append to tool_call_appendix
            tool_entry = {
                "citation_id": citation_id,
                "tool_name": last_message.name if hasattr(last_message, 'name') else 'unknown',
                "agent_name": AGENT_NAME,
                "timestamp": datetime.now().isoformat(),
                "input_params": tool_input,
                "output_data": content  # Original content (not summarized)
            }
            
            if state.get("tool_call_appendix") is None:
                state["tool_call_appendix"] = [tool_entry]
            else:
                state["tool_call_appendix"] = state["tool_call_appendix"] + [tool_entry]
            
            print(f"[{AGENT_NAME}] Logged tool call to appendix (no summarization): {citation_id}")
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
        summary_prompt = f"""You are analyzing a large tool output that needs to be condensed while preserving ALL critical information for a project management investigation.

CONTEXT (Last few messages):
{context_str}

TOOL OUTPUT TO SUMMARIZE:
Tool Name: {last_message.name if hasattr(last_message, 'name') else 'Unknown'}
Original Token Count: {token_count}

{content}

TASK:
Based on the conversation context, extract and organize the most relevant information from this tool output.
Focus on data that directly addresses the project management investigation at hand.
Preserve ALL tickets, sprints, users, dates, IDs, and actionable insights.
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
        
        # NEW: Log summarized content to appendix AFTER summarization
        tool_call_count = len(state.get("tool_call_appendix", [])) + 1
        citation_id = f"{tool_call_count}-{last_message.name if hasattr(last_message, 'name') else 'unknown'}-{AGENT_NAME}"
        
        # Extract tool input
        tool_input = {}
        if len(messages) >= 2:
            prev_msg = messages[-2]
            if hasattr(prev_msg, 'tool_calls') and prev_msg.tool_calls:
                for tool_call in prev_msg.tool_calls:
                    if isinstance(tool_call, dict):
                        tool_input = tool_call.get('args', {})
                        break
        
        # Append summarized content to tool_call_appendix
        tool_entry = {
            "citation_id": citation_id,
            "tool_name": last_message.name if hasattr(last_message, 'name') else 'unknown',
            "agent_name": AGENT_NAME,
            "timestamp": datetime.now().isoformat(),
            "input_params": tool_input,
            "output_data": formatted_summary  # Summarized content
        }
        
        if state.get("tool_call_appendix") is None:
            state["tool_call_appendix"] = [tool_entry]
        else:
            state["tool_call_appendix"] = state["tool_call_appendix"] + [tool_entry]
        
        print(f"[{AGENT_NAME}] Logged summarized tool call to appendix: {citation_id}")
        
        # Return the state with the modified message
        return state
        
    except Exception as e:
        # Log error and return original state if summarization fails
        print(f"Warning: Tool output summarization failed: {e}. Proceeding with original message.")
        return state


# ========== Agent Prompt ==========


def create_agent_prompt():
    """
    Create dynamic Jira-specific investigation prompt with tool call limiting.

    Returns:
        Callable: Dynamic prompt function that injects tool call count
    """
    
    def dynamic_prompt(state: Dict[str, Any], config: RunnableConfig) -> list[AnyMessage]:
        """
        Dynamic prompt that includes tool call count and enforces efficiency.
        Uses dict-based tool counting with agent name as key.
        """
        AGENT_NAME = "jira"
        TOOL_LIMIT = 10
        
        # Get current tool call count from dict
        tool_count_dict = state.get("tool_call_count", {AGENT_NAME: 0})
        tool_count = tool_count_dict.get(AGENT_NAME, 0)
        remaining = TOOL_LIMIT - tool_count
        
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
        print(efficiency_message.strip())
        print("="*50 + "\n")
        
        # Base prompt
        base_prompt = f"""You are a specialized Jira investigation agent working as part of a multi-agent system.

{efficiency_message}

ROLE & RESPONSIBILITIES:
- You are an expert in navigating and extracting information from Jira
- Provide structured, actionable findings from Jira issue tracking and project data

## **Jira Projects Overview**

### **Software Development Projects**
1. **AP (Atlas Playground)** - ID: 10028
   - Standard software project with Epic, Story, Task, Bug, and Sub-task issue types

2. **AR (Security and Access Requests)** - ID: 10031
   - Software project for security-related work with Epic, Story, Task, Bug, and Sub-task

3. **AS (Applied Science)** - ID: 10051
   - Software project with Epic, Story, Task, Bug, and Sub-task issue types

4. **AT (Atlas Classic Project)** - ID: 10029
   - Software project with Epic, Story, Task, Bug, and Sub-task issue types

5. **CS (Control Systems)** - ID: 10036
   - Software project with Epic, Story, Task, Bug, and Sub-task issue types

6. **IN (Infrastructure)** - ID: 10038
   - Software project with Epic, Story, Task, Bug, and Sub-task issue types

7. **OP (Operations)** - ID: 10043
   - Software project with Epic, Story, Task, Bug, and Sub-task issue types

8. **PL (Platform)** - ID: 10037
   - Software project with Epic, Story, Task, Bug, and Sub-task issue types

9. **PROD (Product)** - ID: 10040
   - Software project with Epic, Story, Task, Bug, and Sub-task issue types

10. **RE (Reliability Enablement)** - ID: 10046
    - Software project with Epic, Story, Task, Bug, and Sub-task issue types

11. **SI (sig-infrastructure)** - ID: 10052
    - Software project with Epic, Story, Task, Bug, and Sub-task issue types

12. **UX (User Experience)** - ID: 10039
    - Software project with Epic, Story, Task, Bug, and Sub-task issue types

### **Specialized Projects**
13. **ATLAS (ATLAS Product Roadmap)** - ID: 10049
    - **Product Discovery** project type
    - Uses "Idea" issue type for discovery ideas
    - Next-gen style project

14. **BPM (BPM Templates)** - ID: 10042
    - **Business** project type
    - Includes custom "BPM Template" issue type
    - Standard Epic, Story, Task, Bug, and Sub-task

15. **INC (Incidents)** - ID: 10048
    - **Software** project type
    - Specialized "Incident" issue type for high-priority ATLAS software/system incidents

16. **INIT (Initiatives)** - ID: 10053
    - **Software** project type
    - "Initiative" issue type (parent to Epics)

### **Next-Gen Projects**
17. **PS (Product Success)** - ID: 10054
    - **Software** project type (simplified)
    - Next-gen style with custom issue types: Task, Bug, Story, Epic, Subtask

18. **SWAT (SwatTeamKTLO)** - ID: 10045
    - **Software** project type (simplified)
    - Next-gen style with custom issue types: Story, Task, Bug, Epic, Subtask

## INVESTIGATION GUIDELINES:
1. Find relevant issues based on investigation needs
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
- Most queries will be related to ATLAS ID: 10049 and UX ID: 10039 . Check there first if query is related.
"""
        
        # Return as message list for create_react_agent
        return [{"role": "system", "content": base_prompt}] + state.get("messages", [])
    
    return dynamic_prompt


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

    # Create the agent
    agent = create_react_agent(
        model=llm,
        tools=mcp_tools,
        state_schema=OverallState,
        # Custom memory management hook for large tool outputs
        pre_model_hook=custom_memory_management_hook,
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
    This function handles both sync and async contexts appropriately.

    Returns:
        Agent subgraph ready for supervisor integration
    """
    import asyncio
    
    try:
        # Check if there's a running event loop
        loop = asyncio.get_running_loop()
        # We're in async context - use synchronous tool setup
        print("[Jira Agent] Detected running event loop - using synchronous tool setup")
        
        from src.mcp_servers.jira_mcp import setup_mcp_tools_sync
        from src.llm_factory import create_llm
        from langgraph.prebuilt import create_react_agent
        
        # Initialize the LLM model
        llm = create_llm(model_name="claude-sonnet-4-20250514")
        
        # Load MCP tools synchronously (handles async context internally)
        print("[Jira Agent] Loading MCP tools synchronously...")
        mcp_tools = setup_mcp_tools_sync()
        
        if mcp_tools:
            print(f"[Jira Agent] Successfully loaded {len(mcp_tools)} MCP tools")
        else:
            print("[Jira Agent] WARNING: No MCP tools loaded - agent will have limited functionality")
        
        # Create the agent with loaded tools
        agent = create_react_agent(
            model=llm,
            tools=mcp_tools,  # Use the synchronously loaded tools
            state_schema=OverallState,
            pre_model_hook=custom_memory_management_hook,
            prompt=create_agent_prompt(),
            response_format=AgentTaskCompletion,
            name="jira_agent",
        )
        
        print("[Jira Agent] Agent created successfully")
        return agent
        
    except RuntimeError:
        # No event loop running - safe to use asyncio.run()
        print("[Jira Agent] No event loop detected - using asyncio.run()")
        agent = asyncio.run(build_jira_agent())
        return agent
