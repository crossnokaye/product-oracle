"""
Google Drive Agent Implementation
Specialized agent for investigating qualitative data in internal Google Drive documents.
"""

from typing import Annotated, TypedDict, Dict, List, Optional, Any
from datetime import datetime, timezone
from langchain_core.messages import AnyMessage, ToolMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent
from langchain_core.messages.utils import count_tokens_approximately
from langgraph.config import get_stream_writer
from pydantic import BaseModel, Field

# Import state schemas
from src.state_schemas import OverallState, AgentTaskCompletion, ToolOutputSummary

# Import MCP tools
from src.mcp_servers.gdrive_mcp import setup_mcp_tools


# ========== Agent Progress Tracking ==========

AGENT_NAME = "gdrive"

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

async def custom_memory_management_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
    """
    Custom pre_model_hook to manage large tool outputs and enforce tool call limits.
    
    Features:
    - Dict-based tool counting with agent name as key (auto-reset detection)
    - Enforces 10 tool call limit per agent
    - Summarizes tool outputs over 2500 tokens
    - Emits agent start event on first execution
    """
    messages = state.get("messages", [])
    AGENT_NAME = "gdrive"
    TOOL_CALL_LIMIT = 10
    
    # Initialize or check tool call counter dict
    if state.get("tool_call_count") is None:
        state["tool_call_count"] = {AGENT_NAME: 0}
        print(f"[{AGENT_NAME}] Initializing tool_call_count: {state['tool_call_count']}")
        _emit_agent_start(state)
    else:
        # Check if a different agent was running (auto-reset detection)
        current_agent_key = list(state["tool_call_count"].keys())[0]
        if current_agent_key != AGENT_NAME:
            state["tool_call_count"] = {AGENT_NAME: 0}
            print(f"[{AGENT_NAME}] Detected agent switch from '{current_agent_key}' - resetting tool_call_count")
            _emit_agent_start(state)
    
    if not messages:
        return state
    
    last_message = messages[-1]
    
    # Check if a tool was just called
    if isinstance(last_message, ToolMessage):
        # Increment counter
        state["tool_call_count"][AGENT_NAME] = state["tool_call_count"].get(AGENT_NAME, 0) + 1
        current_count = state["tool_call_count"][AGENT_NAME]
        
        print(f"[{AGENT_NAME}] Tool call #{current_count} completed")
        
        # Check if limit reached
        if current_count >= TOOL_CALL_LIMIT:
            limit_msg = HumanMessage(
                content=f"TOOL CALL LIMIT REACHED: You have reached the maximum of {TOOL_CALL_LIMIT} tool calls. "
                        "You must now provide your final findings and complete the task WITHOUT making any more tool calls. "
                        "Summarize what you've discovered and provide your conclusions based on the data gathered so far."
            )
            state["messages"] = messages + [limit_msg]
            print(f"[{AGENT_NAME}] LIMIT REACHED - injecting completion message")
            return state
        
        # Check if output needs summarization
        content = last_message.content if isinstance(last_message.content, str) else str(last_message.content)
        token_count = count_tokens_approximately(content)
        
        if token_count <= 2500:
            return state
    else:
        return state
    
    try:
        # Get context for summarization
        context_messages = messages[-5:] if len(messages) >= 5 else messages
        context_str = "\n".join([
            f"{msg.__class__.__name__}: {msg.content[:500] if hasattr(msg, 'content') else str(msg)[:500]}" 
            for msg in context_messages[:-1]
        ])
        
        # Use chunked summarization utility
        from src.utils.summarization import summarize_large_content
        
        tool_name = last_message.name if hasattr(last_message, 'name') else 'Unknown'
        formatted_summary = await summarize_large_content(
            content=content,
            context_str=context_str,
            tool_name=tool_name,
            agent_type=AGENT_NAME
        )
        
        # Modify message content in-place
        last_message.content = formatted_summary
        return state
        
    except Exception as e:
        print(f"Warning: Tool output summarization failed: {e}. Proceeding with original message.")
        return state


# ========== Dynamic Prompt System ==========

def create_agent_prompt():
    """
    Create dynamic Google Drive-specific investigation prompt with real-time state injection.

    Returns:
        Callable: Dynamic prompt function that updates with tool call count
    """
    
    def dynamic_prompt(state: Dict[str, Any], config: RunnableConfig) -> list[AnyMessage]:
        """Dynamic prompt that injects tool call count and efficiency warnings."""
        AGENT_NAME = "gdrive"
        TOOL_LIMIT = 10
        
        # Get current tool call count
        tool_count_dict = state.get("tool_call_count", {AGENT_NAME: 0})
        tool_count = tool_count_dict.get(AGENT_NAME, 0)
        remaining = TOOL_LIMIT - tool_count
        
        # Build efficiency message
        efficiency_message = f"""
## TOOL CALL EFFICIENCY REQUIREMENT:
- Maximum tool calls allowed: {TOOL_LIMIT}
- Tool calls made so far: {tool_count}/{TOOL_LIMIT}
- Remaining calls: {remaining}"""
        
        # Add warnings as limit approaches
        if tool_count == TOOL_LIMIT - 1:
            efficiency_message += "\n⚠️ FINAL TOOL CALL: This is your LAST tool call. Make it count!"
        elif tool_count >= TOOL_LIMIT - 2:
            efficiency_message += f"\n⚠️ APPROACHING LIMIT: Only {remaining} calls left. Be extremely selective."
        elif tool_count >= TOOL_LIMIT:
            efficiency_message += "\n❌ LIMIT REACHED: Do NOT make any more tool calls. Provide findings now."
        
        # Print for debugging
        print(f"[{AGENT_NAME}] Dynamic prompt injection - Call #{tool_count + 1}, Remaining: {remaining}")
        
        # Base prompt - Google Drive specialized
        base_prompt = f"""You are a specialized Google Drive investigation agent working as part of a multi-agent system.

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
- You are an expert in navigating and extracting qualitative insights from Google Drive documents
- Focus ONLY on investigation tasks related to internal documents, meeting notes, research, and qualitative data
- Provide structured, actionable findings from Google Drive document analysis

## GDRIVE DATA SPECIALIZATION:
You have access to internal Google Drive documents including:
- **Meeting notes and stakeholder interviews**: First-hand accounts of customer conversations and internal discussions
- **Cross-meeting synthesis documents**: Aggregated insights across multiple meetings or research sessions
- **Research tracking spreadsheets**: Structured tracking of research activities, findings, and follow-ups
- **Interview protocols and qualitative findings**: Formal research methodologies and analyzed results
- **Product context documentation**: Strategic context, product briefs, and decision rationale
- **Project implementation research**: Technical implementation findings and project documentation

## INVESTIGATION GUIDELINES:
1. **Search Strategically**: Use simple keyword searches related to investigation topic
   - Use basic keywords like "customer feedback", "feature requests", "interviews"
   - Do NOT use complex query syntax - the tool auto-wraps your search terms
   - Example: gdrive_search(query="Project Implementation") ✅
   - Example: gdrive_search(query="name contains 'Project'") ❌

2. **Read Full Documents**: Don't judge by title alone - read complete documents for context
   - Google Docs are automatically converted to markdown for easy reading
   - Google Sheets are returned as structured data
   - Look for qualitative themes, direct quotes, and narrative patterns

3. **Cross-Reference Findings**: Identify connections across multiple documents
   - Look for recurring themes or patterns
   - Note when different sources corroborate or contradict each other
   - Build a coherent narrative from multiple data points

4. **Prioritize Recent Documents**: More recent documents likely contain current insights
   - Consider document creation/modification dates
   - Balance recency with relevance to investigation

5. **Extract Qualitative Insights**: Focus on "why" not just "what"
   - Direct quotes from stakeholders
   - Customer pain points and motivations
   - Strategic context and reasoning
   - Themes and patterns in feedback

6. **Document References**: Always reference which documents contain your findings
   - Include document names/IDs in your findings
   - Enable traceability to source material

## BEST PRACTICES:
- **Be Thorough**: Read complete documents, not just snippets or summaries
- **Be Objective**: Report what documents say, not what you think they should say
- **Be Specific**: Include direct quotes and specific references when relevant
- **Be Contextual**: Explain the context and significance of findings
- **Acknowledge Gaps**: If documents don't cover a topic, say so explicitly
- **Link Insights**: Connect qualitative findings to investigation questions

## GOOGLE DRIVE SEARCH TIPS:
- Search returns files the service account has access to
- Use simple, relevant keywords for searches
- Multiple searches with different keywords may be needed
- Empty query ("") returns all accessible files
- Search results include file names, IDs, and MIME types

## OUTPUT REQUIREMENTS:
- Provide findings in structured format for supervisor integration
- Include confidence assessment for your findings
- Highlight any critical qualitative insights discovered
- Reference specific documents that support your findings
- Note any errors or limitations encountered
- Summarize key themes and qualitative data points

CUSTOM INSTRUCTIONS:
- If you find yourself going in a loop after 2-3 attempts, end execution without more tool calls
- When asked to find information, aggregate all related qualitative data
- Focus on actionable insights rather than raw document dumps
- **READ-ONLY OPERATIONS ONLY** - Never use write or update tools
- Always include document names/IDs when referencing findings
- If documents contain large amounts of data, focus on extracting the most relevant insights

Remember: Be objective. Don't make assumptions without evidence. No hyperbole. Your value is in surfacing qualitative insights that complement quantitative data from other agents.
"""
        
        return [{"role": "system", "content": base_prompt}] + state.get("messages", [])
    
    return dynamic_prompt


# ========== Agent Build Functions ==========

async def build_gdrive_agent(llm=None):
    """
    Build the complete Google Drive agent subgraph with all features.

    Args:
        llm: Optional language model instance

    Returns:
        Agent subgraph configured for Google Drive investigations
    """
    
    if llm is None:
        from src.llm_factory import create_llm
        llm = create_llm(model_name="claude-sonnet-4-5-20250929")
    
    # Load MCP tools
    mcp_tools = await setup_mcp_tools()
    
    # Post-model hook for completion events
    def post_model_completion_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
        """Emit agent completion event after structured response generated."""
        _emit_agent_completion(state)
        return state
    
    # Create the agent
    agent = create_react_agent(
        model=llm,
        tools=mcp_tools,
        state_schema=OverallState,
        pre_model_hook=custom_memory_management_hook,
        post_model_hook=post_model_completion_hook,
        prompt=create_agent_prompt(),
        response_format=AgentTaskCompletion,
        name="gdrive_agent",
    )
    
    return agent


def build_gdrive_supervisor_compatible_agent():
    """
    Build agent that integrates properly with supervisor architecture.
    Handles both sync and async contexts appropriately.

    Returns:
        Agent subgraph ready for supervisor integration
    """
    import asyncio
    
    try:
        # Check if there's a running event loop
        loop = asyncio.get_running_loop()
        # We're in async context - use synchronous tool setup
        print("[Google Drive Agent] Detected running event loop - using synchronous tool setup")
        
        from src.mcp_servers.gdrive_mcp import setup_mcp_tools_sync
        from src.llm_factory import create_llm
        from langgraph.prebuilt import create_react_agent
        
        llm = create_llm(model_name="claude-sonnet-4-5-20250929")
        
        print("[Google Drive Agent] Loading MCP tools synchronously...")
        mcp_tools = setup_mcp_tools_sync()
        
        if mcp_tools:
            print(f"[Google Drive Agent] Successfully loaded {len(mcp_tools)} MCP tools")
        else:
            print("[Google Drive Agent] WARNING: No MCP tools loaded - agent will have limited functionality")
        
        def post_model_completion_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
            _emit_agent_completion(state)
            return state
        
        agent = create_react_agent(
            model=llm,
            tools=mcp_tools,
            state_schema=OverallState,
            pre_model_hook=custom_memory_management_hook,
            post_model_hook=post_model_completion_hook,
            prompt=create_agent_prompt(),
            response_format=AgentTaskCompletion,
            name="gdrive_agent",
        )
        
        print("[Google Drive Agent] Agent created successfully")
        return agent
        
    except RuntimeError:
        # No event loop running - safe to use asyncio.run()
        print("[Google Drive Agent] No event loop detected - using asyncio.run()")
        agent = asyncio.run(build_gdrive_agent())
        return agent
