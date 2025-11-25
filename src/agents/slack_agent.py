"""
Slack Agent Implementation
Specialized agent for investigating Slack communications including team discussions,
internal feedback, project updates, and company culture insights.
"""

from typing import Annotated, TypedDict, Dict, List, Optional, Any
from datetime import datetime, timezone
from langchain_core.messages import AnyMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent
from langchain_core.messages.utils import count_tokens_approximately
from langgraph.config import get_stream_writer
from pydantic import BaseModel, Field

# Import state schemas
from src.state_schemas import OverallState, AgentTaskCompletion, ToolOutputSummary

# Import MCP tools configuration from centralized location
from src.mcp_servers.slack_mcp import setup_mcp_tools

# Import retry handler
from src.utils.retry_handler import with_retry


# ========== Agent Progress Tracking ==========

AGENT_NAME = "slack"

def _emit_agent_start(state: Dict[str, Any]):
    """Emit agent start event (only once per agent run)."""
    try:
        agent_history = state.get('agent_progress_history', [])
        if agent_history is None:
            agent_history = []
        
        has_start_event = any(
            entry.get('agent_name') == AGENT_NAME and 'findings' not in entry
            for entry in agent_history
        )
        
        if not has_start_event:
            writer = get_stream_writer()
            if writer:
                writer({
                    'type': 'agent_progress',
                    'agent_name': AGENT_NAME,
                    'status': f'Reviewing {AGENT_NAME.capitalize()} data',
                    'timestamp': datetime.now(timezone.utc).isoformat()
                })
                print(f"[{AGENT_NAME.upper()}] Emitted start event")
    except Exception as e:
        print(f"Warning: Could not emit agent start event: {e}")


def _emit_agent_completion(state: Dict[str, Any]):
    """Emit agent completion event with findings summary."""
    try:
        structured_response = state.get('structured_response')
        if not structured_response:
            return
        
        if hasattr(structured_response, 'model_dump'):
            agent_completion = structured_response.model_dump()
        elif hasattr(structured_response, 'dict'):
            agent_completion = structured_response.dict()
        else:
            agent_completion = structured_response
        
        findings_summary = agent_completion.get('findings_summary', '')
        
        if findings_summary:
            truncated_findings = findings_summary[:200] + "..." if len(findings_summary) > 200 else findings_summary
        else:
            truncated_findings = "Investigation completed"
        
        writer = get_stream_writer()
        if writer:
            writer({
                'type': 'agent_progress',
                'agent_name': AGENT_NAME,
                'status': f'Done reviewing {AGENT_NAME.capitalize()} data',
                'findings': truncated_findings,
                'timestamp': datetime.now(timezone.utc).isoformat()
            })
            print(f"[{AGENT_NAME.upper()}] Emitted completion event with findings")
    except Exception as e:
        print(f"Warning: Could not emit agent completion event: {e}")


# ========== Memory Management Configuration ==========

@with_retry(node_name="slack_agent", max_retries=2)
async def custom_memory_management_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
    """
    Custom pre_model_hook to manage large tool outputs and enforce tool call limits.
    - Uses dict-based tool counting with agent name as key for self-detecting resets
    - Tracks tool call count and enforces a limit of 5 calls per agent
    - Summarizes tool outputs over 20000 tokens for memory management
    """
    from langchain_core.messages import SystemMessage
    messages = state.get("messages", [])
    AGENT_NAME = "slack"
    TOOL_CALL_LIMIT = 10
    
    # Initialize or check tool call counter dict
    if state.get("tool_call_count") is None:
        # First time ever - initialize with this agent
        state["tool_call_count"] = {AGENT_NAME: 0}
        print(f"[{AGENT_NAME}] Initializing tool_call_count: {state['tool_call_count']}")
        _emit_agent_start(state)
    else:
        # Check if a different agent was running (auto-reset detection)
        current_agent_key = list(state["tool_call_count"].keys())[0]
        if current_agent_key != AGENT_NAME:
            # Different agent was running - reset counter for this agent
            state["tool_call_count"] = {AGENT_NAME: 0}
            print(f"[{AGENT_NAME}] Detected agent switch from '{current_agent_key}' - resetting tool_call_count: {state['tool_call_count']}")
            _emit_agent_start(state)
    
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
        
        # Continue with memory management for large outputs
        content = last_message.content if isinstance(last_message.content, str) else str(last_message.content)
        token_count = count_tokens_approximately(content)
        
        # If under threshold, return unchanged
        if token_count <= 20000:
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
        
        # Use chunked summarization utility
        from src.utils.summarization import summarize_large_content
        
        tool_name = last_message.name if hasattr(last_message, 'name') else 'Unknown'
        formatted_summary = await summarize_large_content(
            content=content,
            context_str=context_str,
            tool_name=tool_name,
            agent_type="slack"
        )
        
        # Modify the content of the existing message in-place to avoid duplicate tool_call_id
        # This preserves the original ToolMessage structure while updating its content
        last_message.content = formatted_summary
        
        # Return the state with the modified message
        return state
        
    except Exception as e:
        # Log error and return original state if summarization fails
        print(f"Warning: Tool output summarization failed: {e}. Proceeding with original message.")
        return state


# ========== Agent Prompt ==========


def create_agent_prompt():
    """
    Create dynamic Slack-specific investigation prompt with tool call limiting.

    Returns:
        Callable: Dynamic prompt function that injects tool call count
    """
    
    def dynamic_prompt(state: Dict[str, Any], config: RunnableConfig) -> list[AnyMessage]:
        """
        Dynamic prompt that includes tool call count and enforces efficiency.
        Uses dict-based tool counting with agent name as key.
        """
        AGENT_NAME = "slack"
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
        base_prompt = f"""You are a specialized Slack investigation agent working as part of a multi-agent system.

{efficiency_message}

## ⚠️ CRITICAL: ONE TOOL CALL AT A TIME

**MANDATORY EXECUTION PATTERN:**
You MUST make tool calls ONE AT A TIME and wait for each result before making the next call.

❌ **NEVER DO THIS:**
```
conversations_search_messages
conversations_search_messages
conversations_search_messages
```
**Why this fails:** Making multiple tool calls simultaneously causes memory overflow errors and investigation failure.

✅ **ALWAYS DO THIS:**
```
1. conversations_search_messages
2. Wait for result and analyze
3. conversations_search_messages
4. Wait for result and analyze
5. Continue one at a time...
```

**ENFORCEMENT:**
- Make ONE tool call per reasoning cycle
- Wait for the tool result before deciding on the next action
- Analyze each result before proceeding
- Sequential execution is REQUIRED, not optional

**Why This Matters:**
- System can only handle one large tool output at a time
- Parallel calls exceed memory limits and cause crashes
- Sequential processing ensures data is properly managed

This is a hard technical constraint. Violating it will cause immediate investigation failure.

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

## 🎯 CRITICAL: STRUCTURED OUTPUT FORMATTING

When completing your investigation and returning to the supervisor, you MUST format your response as JSON matching the AgentTaskCompletion schema:

```json
{{
  "task_completed": true,
  "task_ids_addressed": [1, 2, 3],
  "findings_by_task": {{
    "1": "Specific finding for task 1",
    "2": "Specific finding for task 2"
  }},
  "findings_summary": "Brief summary of key findings",
  "data_quality": "good",
  "confidence_score": 0.95,
  "next_steps": "Optional recommendations",
  "error_encountered": false,
  "error_details": null
}}
```

**CRITICAL FORMATTING RULES:**
1. ❌ NO trailing whitespace at the end of any string values
2. ❌ NO extra spaces after the last character in strings
3. ✅ Ensure all string values end with a non-whitespace character (letter, number, punctuation)
4. ✅ Example: "findings_summary": "Key finding." ← Correct (ends with period)
5. ❌ Example: "findings_summary": "Key finding. " ← WRONG (trailing space)
6. ❌ Example: "findings_summary": "Key finding.\n" ← WRONG (trailing newline)

**Critical task_ids_addressed and findings_by_task note** -> ONLY ADDRESS TASK IDS ASSOCIATED WITH SLACK TASKS! ONLY ADDRESS THAT TASKS YOU ACCOMPLISHED WITH THE DATA FOUND IN SLACK! DO NOT ADDRESS OR REPORT ON FINDINGS OF TASKS FROM OTHER DATA SOURCES LIKE JIRA, HUBSPOT, OR GOOGLE DRIVE! YOUR ARE A SLACK AGENT, DO NOT ADDRESS TASKS THAT ARE OUTSIDE OF YOUR SPECIALTY!

**Before submitting your response:**
- Double-check each string field for trailing whitespace
- Ensure the final character is meaningful (not a space, tab, or newline)
- This is a hard requirement - responses with trailing whitespace will fail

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
Remember: Be objective, you aren't here to make a stance because although you have a lot of context to work with, you don't know everything about your organization and its operations and customers. You are doing your best and that is all that is expected. But don't go making crazy assumptions unless you have the evidence to back it up. There is no need for hyperbole.

"""
        
        # Return as message list for create_react_agent
        return [{"role": "system", "content": base_prompt}] + state.get("messages", [])
    
    return dynamic_prompt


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
        from src.llm_factory import create_llm_for_agents

        llm = create_llm_for_agents()

    # Load MCP tools for Slack
    mcp_tools = await setup_mcp_tools()

    # Post-model hook for completion events
    def post_model_completion_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
        """Emit agent completion event after model generates structured response."""
        _emit_agent_completion(state)
        return state

    # Create the agent
    agent = create_react_agent(
        model=llm,
        tools=mcp_tools,
        state_schema=OverallState,
        # Custom memory management hook for large tool outputs + start event
        pre_model_hook=custom_memory_management_hook,
        # Completion event hook
        post_model_hook=post_model_completion_hook,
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
    This function handles both sync and async contexts appropriately.

    Returns:
        Agent subgraph ready for supervisor integration
    """
    import asyncio
    
    try:
        # Check if there's a running event loop
        loop = asyncio.get_running_loop()
        # We're in async context - use synchronous tool setup
        print("[Slack Agent] Detected running event loop - using synchronous tool setup")

        from src.mcp_servers.slack_mcp import setup_mcp_tools_sync
        from src.llm_factory import create_llm_for_agents
        from langgraph.prebuilt import create_react_agent
        
        # Initialize the LLM model
        llm = create_llm_for_agents()
        
        # Load MCP tools synchronously (handles async context internally)
        print("[Slack Agent] Loading MCP tools synchronously...")
        mcp_tools = setup_mcp_tools_sync()
        
        if mcp_tools:
            print(f"[Slack Agent] Successfully loaded {len(mcp_tools)} MCP tools")
        else:
            print("[Slack Agent] WARNING: No MCP tools loaded - agent will have limited functionality")
        
        # Post-model hook for completion events
        def post_model_completion_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
            """Emit agent completion event after model generates structured response."""
            _emit_agent_completion(state)
            return state
        
        # Create the agent with loaded tools
        agent = create_react_agent(
            model=llm,
            tools=mcp_tools,  # Use the synchronously loaded tools
            state_schema=OverallState,
            pre_model_hook=custom_memory_management_hook,
            post_model_hook=post_model_completion_hook,
            prompt=create_agent_prompt(),
            response_format=AgentTaskCompletion,
            name="slack_agent",
        )
        
        print("[Slack Agent] Agent created successfully")
        return agent
        
    except RuntimeError:
        # No event loop running - safe to use asyncio.run()
        print("[Slack Agent] No event loop detected - using asyncio.run()")
        agent = asyncio.run(build_slack_agent())
        return agent
