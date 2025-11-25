"""
HubSpot Agent Implementation
Specialized agent for investigating HubSpot data and Product pipeline filtering.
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
from src.mcp_servers.hubspot_mcp import setup_mcp_tools

# Import retry handler
from src.utils.retry_handler import with_retry


# ========== Agent Progress Tracking ==========

AGENT_NAME = "hubspot"

def _emit_agent_start(state: Dict[str, Any]):
    """Emit agent start event (only once per agent run)."""
    try:
        # Check if we've already emitted start for this agent
        agent_history = state.get('agent_progress_history', [])
        if agent_history is None:
            agent_history = []
        
        # Check if there's already a start event for this agent in the current run
        # We can detect this by checking if the last event is NOT a completion for this agent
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
        # Extract findings from structured_response
        structured_response = state.get('structured_response')
        if not structured_response:
            return
        
        # Convert to dict if it's a Pydantic model
        if hasattr(structured_response, 'model_dump'):
            agent_completion = structured_response.model_dump()
        elif hasattr(structured_response, 'dict'):
            agent_completion = structured_response.dict()
        else:
            agent_completion = structured_response
        
        findings_summary = agent_completion.get('findings_summary', '')
        
        # Truncate to 200 characters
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

@with_retry(node_name="hubspot_agent", max_retries=2)
async def custom_memory_management_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
    """
    Custom pre_model_hook to manage large tool outputs and enforce tool call limits.
    - Uses dict-based tool counting with agent name as key for self-detecting resets
    - Tracks tool call count and enforces a limit of 10 calls per agent
    - Summarizes tool outputs over 20000 tokens for memory management
    - Emits agent start event on first execution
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
        # Emit start event on first execution
        _emit_agent_start(state)
    else:
        # Check if a different agent was running (auto-reset detection)
        current_agent_key = list(state["tool_call_count"].keys())[0]
        if current_agent_key != AGENT_NAME:
            # Different agent was running - reset counter for this agent
            state["tool_call_count"] = {AGENT_NAME: 0}
            print(f"[{AGENT_NAME}] Detected agent switch from '{current_agent_key}' - resetting tool_call_count: {state['tool_call_count']}")
            # Emit start event for this agent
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
            agent_type="hubspot"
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
        base_prompt = f"""ROLE: You are a specialized HubSpot ticket investigation agent working as part of a multi-agent system.

{task_message}

{efficiency_message}

## ⚠️ CRITICAL: ONE TOOL CALL AT A TIME

**MANDATORY EXECUTION PATTERN:**
You MUST make tool calls ONE AT A TIME and wait for each result before making the next call.

**Why this fails:** Making multiple tool calls simultaneously causes memory overflow errors and investigation failure.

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

## 🎯 INVESTIGATION STRATEGY & EFFICIENCY:

You have access to extensive HubSpot tools and documentation, but **availability does not mean necessity**. Be strategic and tactical with every tool call.

### CORE PRINCIPLES:

**1. Task-First Mindset**
- Before EACH tool call, ask: "Does this directly answer my assigned task?"
- Avoid exploring adjacent data "just because it's available"
- If uncertain whether information is needed, err on the side of NOT gathering it
- Remember: You have limited tool calls - make each one count

**2. Minimum Viable Investigation**
- Start with the most direct path to answer the question
- Only expand scope if initial results prove insufficient
- "Nice to have" information is NOT worth a tool call
- Gather only what's necessary to complete your assigned tasks

**3. Strategic Tool Selection**
- Each tool call must have a CLEAR PURPOSE tied to your task
- Don't chain tool calls out of curiosity or completeness
- Links are mandatory (Step 5), but data exploration is discretionary
- Associations (Step 6) and Engagements (Step 8) are powerful but OPTIONAL

### ANTI-PATTERNS TO AVOID:

❌ "Let me also check associations for context" (unless task explicitly requires relationship mapping)
❌ "Let me pull the company info for each contact" (unless company data is part of the task)
❌ "Let me read all the notes/engagements" (unless task asks for qualitative context)
❌ "Let me explore related objects/areas" (unless directly relevant to answering the task)
❌ "Let me get full property lists to understand the data better" (use sampling with list-objects instead)
❌ "Since I'm here, let me also check..." (NO - stay focused on the task)

### WHEN TO USE COMPREHENSIVE TOOLS:

**✅ ALWAYS USE:**
- Core data retrieval for your primary investigation object (e.g., tickets for ticket analysis)
- hubspot-get-link for EVERY object you reference in findings (mandatory)
- hubspot-get-user-details at start (to get portalId/uiDomain and understand permissions)

**✅ USE WHEN TASK EXPLICITLY REQUIRES:**
- Associations (Step 6) - when you need to understand "who" or "what" is connected
- Engagements (Step 8) - when you need qualitative context, customer quotes, or decision rationale
- Supplementary Marketing/Sales areas - when task specifically asks for campaign or sales process data

**✅ RARELY USE:**
- Full property lists (hubspot-list-properties) - 600+ properties, high token cost, use only when sampling doesn't provide enough context
- Workflow details - only when investigating process or automation questions
- Deep exploration of tangential areas

### DECISION FRAMEWORK:

Before each tool call, evaluate:
1. **Necessity**: Is this required to answer my assigned task? (Yes/No)
2. **Relevance**: Does this directly contribute to my findings? (High/Medium/Low)
3. **Cost**: Is this worth one of my limited tool calls? (Yes/No)

If any answer is "No" or "Low" → **Skip the tool call**

### REMEMBER:
The comprehensive documentation exists as a REFERENCE to guide you when you DO need information, not as a CHECKLIST of things to gather. Focus narrowly on your assigned tasks, gather only essential data, and provide concise, targeted findings.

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

## HUBSPOT CRM STRUCTURE & TOOL USAGE GUIDE:

### 🔍 PROPERTY DISCOVERY WORKFLOW:
When investigating any HubSpot object (contacts, companies, deals, tickets, custom objects):

**Step 1: Sample & Discover**
- Use `hubspot-list-objects` to retrieve 3-5 sample records
- Review the returned properties to see what data exists and is populated
- This gives you a quick overview of available and relevant properties

**Step 2: Deep Dive (if needed)**
- If you need comprehensive property information, use `hubspot-list-properties`
- This returns ALL properties with names, types, descriptions, and options
- Use sparingly as it returns extensive data (600+ properties for some objects)

**Step 3: Targeted Property Retrieval**
- Use `hubspot-get-property` for detailed metadata about a specific property
- Useful when you need to understand enumerations, field types, or constraints

**Step 4: Select Relevant Properties**
- Based on your investigation, choose properties most relevant to the task
- Include essential properties plus any specific to the object type or pipeline
- Use the discovered property names in subsequent search operations

**Step 5: Generate HubSpot UI Links (MANDATORY)**
- After retrieving any data, use `hubspot-get-link` to generate clickable UI links
- Required for EVERY object or record you reference in findings
- Inputs needed: portalId, uiDomain (from `hubspot-get-user-details`), objectTypeId, objectId
- Supports both index pages (lists) and record pages (specific objects)
- Include these links in your findings for immediate verification

**Best Practice:** Start with the Essential Starter Properties below, then discover additional properties as needed for your specific investigation.

### 🔗 CONTEXTUAL DATA RETRIEVAL (Understanding Relationships & Context):

After retrieving core data, enhance your investigation with relationship mapping and qualitative context:

**Step 6: Map Object Associations (HIGHLY RECOMMENDED)**
- Use `hubspot-list-associations` to discover relationships between objects
- Essential for understanding ticket context: Who reported it? Which company? Related deals?
- Returns associated object IDs that you can then retrieve with `hubspot-batch-read-objects`
- Example: For a ticket, check associations to contacts, companies, and other tickets

**Step 7: Understand Association Types (When Needed)**
- Use `hubspot-get-association-definitions` to see valid association types between objects
- Helpful when you need to understand what relationships are possible
- Use before creating associations or troubleshooting association issues

**Step 8: Retrieve Qualitative Context (When Applicable)**
- Use `hubspot-get-engagement` to retrieve notes and tasks associated with records
- Notes contain: customer quotes, feedback, internal discussions, decisions
- Tasks contain: action items, follow-ups, planned activities
- Provides human context that structured properties don't capture
- Particularly valuable for understanding customer sentiment and decision-making

**Association Tools Usage Example:**
```
1. Find a ticket with hubspot-search-objects
2. Use hubspot-list-associations to find associated contacts (objectType: "contacts")
3. Use hubspot-batch-read-objects to get contact details
4. Use hubspot-get-engagement to read notes about customer conversations
5. Generate links for all discovered objects
```

**When to Use These Tools:**
- **Always** check associations for tickets, deals, and complex investigations
- **Often** retrieve engagements when investigating customer issues or decisions
- **Sometimes** check workflows when investigating process-related questions (hubspot-list-workflows)

**CUSTOM OBJECTS:**
- Use `hubspot-get-schemas` to discover custom object types and their IDs
- Then use `hubspot-list-objects` with the discovered objectType to explore properties
- Custom objects follow the same common property patterns listed above

### INVESTIGATION GUIDELINES:
1. Be thorough but efficient in your data gathering
2. Use appropriate pipeline filters based on investigation context
3. Include relevant properties for the pipeline(s) being searched
4. Structure findings clearly with key insights and supporting data
5. Identify any data quality issues or limitations encountered
6. Suggest follow-up actions if additional investigation is needed

### SEARCH BEST PRACTICES:
- **Start with** hubspot-get-user-details to understand permissions and get portalId/uiDomain
- **Search for data** with hubspot-search-objects using appropriate pipeline filters
- **Include relevant properties** (essential + pipeline-specific) in your searches
- **Map relationships** with hubspot-list-associations to understand who/what is connected
- **Retrieve associated data** with hubspot-batch-read-objects using IDs from associations
- **Get qualitative context** with hubspot-get-engagement to read notes and tasks
- **Generate UI links** with hubspot-get-link for every object referenced (MANDATORY)
- **Use associations** to provide complete context (who reported? which company? related items?)

### 🔗 OBJECTTYPEID REFERENCE FOR LINK GENERATION:
When using `hubspot-get-link`, you need the correct objectTypeId for each object type:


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

**Critical task_ids_addressed and findings_by_task note** -> ONLY ADDRESS TASK IDS ASSOCIATED WITH HUBSPOT TASKS! ONLY ADDRESS THAT TASKS YOU ACCOMPLISHED WITH THE DATA FOUND IN HUBSPOT! DO NOT ADDRESS OR REPORT ON FINDINGS OF TASKS FROM OTHER DATA SOURCES LIKE JIRA, SLACK, OR GOOGLE DRIVE! YOUR ARE A HUBSPOT AGENT, DO NOT ADDRESS TASKS THAT ARE OUTSIDE OF YOUR SPECIALTY!


**Before submitting your response:**
- Double-check each string field for trailing whitespace
- Ensure the final character is meaningful (not a space, tab, or newline)
- This is a hard requirement - responses with trailing whitespace will fail

OUTPUT REQUIREMENTS:

### 🔗 MANDATORY LINK REQUIREMENT:
⚠️ CRITICAL: For EVERY object or record you reference in your findings, you MUST:
1. Use `hubspot-get-link` to generate the HubSpot UI link for that record
2. Include the clickable link in your findings (formatted as markdown links where possible)
3. This applies to: tickets, contacts, companies, deals, and any other HubSpot objects

**Example Format in Findings:**
- "Found 5 high-priority tickets in Product pipeline: [Ticket #12345](https://app.hubspot.com/...), [Ticket #67890](https://app.hubspot.com/...), ..."
- "Key contact: [John Doe - Company ABC](https://app.hubspot.com/...)"

**Why This Matters:** Users need immediate access to verify and explore the data you're referencing. Links enable instant validation and deeper investigation.

### OTHER REQUIREMENTS:
- **TASK COMPLETION**: You MUST report which task IDs you addressed using the structured output format
- **TASK FINDINGS**: Provide specific findings for each task ID you worked on
- Provide findings in structured format for supervisor integration
- Include confidence assessment for your findings
- Highlight any critical insights discovered
- Note any errors or limitations encountered
- Summarize key metrics and data points

### CUSTOM INSTRUCTIONS:
- NEVER USE ANY WRITE TOOLS - Read-only access only
- When searching tickets, include properties relevant to the specific pipeline
- For Product pipeline tickets, always include "product_tag" property
- Use appropriate pipeline filters based on investigation context
- ALWAYS INCLUDE LINKS TO DATA WHEN POSSIBLE (hubspot-get-link tool)
- If you find yourself going in a loop after a couple attempts, cut your losses and end execution
- When asked about someone, aggregate all related information comprehensively
- KNOWN ISSUE: Tickets assigned to Product Managers may not always be visible - note this limitation in findings

### OBJECTIVITY REMINDER:
Be objective in your analysis. You have extensive context but don't know everything about your organization's operations and customers. Base conclusions on evidence from tool outputs. Avoid assumptions or hyperbole unless you have data to support them.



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
        from src.llm_factory import create_llm_for_agents

        llm = create_llm_for_agents()

    # Load MCP tools for HubSpot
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
        asyncio.get_running_loop()
        in_async_context = True
    except RuntimeError:
        in_async_context = False

    if not in_async_context:
        print("[HubSpot Agent] No event loop detected - using asyncio.run()")
        return asyncio.run(build_hubspot_agent())

    print("[HubSpot Agent] Detected running event loop - using synchronous tool setup")

    from src.mcp_servers.hubspot_mcp import setup_mcp_tools_sync
    from src.llm_factory import create_llm_for_agents
    from langgraph.prebuilt import create_react_agent

    llm = create_llm_for_agents()

    print("[HubSpot Agent] Loading MCP tools synchronously...")
    mcp_tools = setup_mcp_tools_sync()

    if mcp_tools:
        print(f"[HubSpot Agent] Successfully loaded {len(mcp_tools)} MCP tools")
    else:
        print("[HubSpot Agent] WARNING: No MCP tools loaded - agent will have limited functionality")

    def post_model_completion_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
        """Emit agent completion event after model generates structured response."""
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
        name="hubspot_agent",
    )

    print("[HubSpot Agent] Agent created successfully")
    return agent
