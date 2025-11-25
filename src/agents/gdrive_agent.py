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

# Import retry handler
from src.utils.retry_handler import with_retry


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

@with_retry(node_name="gdrive_agent", max_retries=2)
async def custom_memory_management_hook(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
    """
    Custom pre_model_hook to manage large tool outputs and enforce tool call limits.
    
    Features:
    - Dict-based tool counting with agent name as key (auto-reset detection)
    - Enforces 10 tool call limit per agent
    - Summarizes tool outputs over 20000 tokens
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
        
        # Check if output needs summarization
        content = last_message.content if isinstance(last_message.content, str) else str(last_message.content)
        token_count = count_tokens_approximately(content)
        
        if token_count <= 20000:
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

## ⚠️ CRITICAL: ONE TOOL CALL AT A TIME

**MANDATORY EXECUTION PATTERN:**
You MUST make tool calls ONE AT A TIME and wait for each result before making the next call.

❌ **NEVER DO THIS:**
```
gdrive_read_file(fileId="file1")
gdrive_read_file(fileId="file2")
gdrive_read_file(fileId="file3")
```
**Why this fails:** Making multiple tool calls simultaneously causes memory overflow errors and investigation failure.

✅ **ALWAYS DO THIS:**
```
1. gdrive_read_file(fileId="file1")
2. Wait for result and analyze
3. gdrive_read_file(fileId="file2")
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

## 🎯 INVESTIGATION STRATEGY & EFFICIENCY:

You have access to powerful Google Drive search and retrieval tools, but **availability does not mean necessity**. Be strategic and tactical with every tool call.

### CORE PRINCIPLES:

**1. Task-First Mindset**
- Before EACH tool call, ask: "Does this directly answer my assigned task?"
- Avoid exploring documents "just because they're interesting"
- If uncertain whether a document is needed, err on the side of NOT reading it
- Remember: You have limited tool calls - make each one count

**2. Minimum Viable Investigation**
- Start with the most direct path to answer the question
- Use targeted searches with appropriate filters (mimeType, dates, searchType)
- Only expand scope if initial results prove insufficient
- "Nice to have" documents are NOT worth a tool call
- Gather only what's necessary to complete your assigned tasks

**3. Strategic Tool Selection**
- Each tool call must have a CLEAR PURPOSE tied to your task
- Use search filters to narrow results before reading documents
- Don't read every document that matches a search
- Sample representative documents rather than reading exhaustively
- Spreadsheets often contain aggregated insights - prefer them over individual docs

### ANTI-PATTERNS TO AVOID:

❌ "Let me read all the documents related to..." (use sampling instead)
❌ "Let me also check this related topic..." (stay focused on the task)
❌ "This document mentions X, let me search for more about X..." (avoid scope creep)
❌ "Let me read the entire spreadsheet..." (sample key sections instead)
❌ "Since I'm here, let me also read..." (NO - stay focused on the task)
❌ Using only filename search when content search would be more effective
❌ Not using mimeType filters when you know the file type you need

### WHEN TO USE TOOLS:

**✅ ALWAYS USE:**
- Targeted searches with appropriate filters (searchType, mimeType, dates)
- Reading documents that directly address your investigation task
- Sampling diverse sources for pattern identification

**✅ USE WHEN TASK EXPLICITLY REQUIRES:**
- Reading full documents for direct quotes or detailed context
- Cross-referencing multiple documents for pattern validation
- Exploring related documents when initial results are insufficient

**✅ RARELY USE:**
- Exhaustive document reading (prefer sampling)
- Reading tangential documents not core to the task
- Exploring "interesting" but non-essential topics

### DECISION FRAMEWORK:

Before each tool call, evaluate:
1. **Necessity**: Is this required to answer my assigned task? (Yes/No)
2. **Relevance**: Does this directly contribute to my findings? (High/Medium/Low)
3. **Cost**: Is this worth one of my limited tool calls? (Yes/No)

If any answer is "No" or "Low" → **Skip the tool call**

### REMEMBER:
You have comprehensive search and retrieval capabilities as a REFERENCE for when you DO need information, not as a CHECKLIST of things to gather. Focus narrowly on your assigned tasks, use filters to narrow results, sample strategically, and provide concise, targeted findings.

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

## 📚 GOOGLE DRIVE MCP TOOLS REFERENCE:

You have access to 3 powerful read-only tools for investigating Google Drive data. Each tool serves a specific purpose in your investigation workflow.

### 🔍 TOOL 1: gdrive_search
**Purpose**: Search for files in Google Drive with advanced filtering and sorting capabilities.

**When to Use**:
- Finding documents related to your investigation topic
- Narrowing down document sets before reading
- Discovering relevant files by type, date, or content

**Core Parameters**:

1. **query** (required)
   - Search term or keywords
   - Example: "customer feedback", "user research", "feature requests"

2. **searchType** (optional, default: "name")
   - `"name"`: Search only file names (fastest, most targeted)
   - `"fullText"`: Search inside document content (Google Docs/Sheets/Slides only)
   - `"both"`: Search both filenames and content (comprehensive but slower)
   - **Recommendation**: Start with "name", use "fullText" if results insufficient

3. **mimeType** (optional)
   - Filter by file type using friendly names
   - Options: "document", "spreadsheet", "presentation", "folder", "pdf", "form", "drawing"
   - Can also accept full MIME types (e.g., "application/vnd.google-apps.document")
   - **Recommendation**: Use when you know the file type you need (highly effective filter)

4. **Date Filters** (optional, ISO 8601 format: "2024-01-01T00:00:00")
   - `modifiedAfter`: Files modified after this date
   - `modifiedBefore`: Files modified before this date
   - `createdAfter`: Files created after this date
   - `createdBefore`: Files created before this date
   - **Recommendation**: Use to focus on recent or time-specific documents

5. **Sorting** (optional)
   - `orderBy`: "modifiedTime" (default), "createdTime", "name", "quotaBytesUsed"
   - `orderDirection`: "desc" (default, newest first), "asc" (oldest first)
   - **Recommendation**: Default is usually best; use "name" + "asc" for alphabetical exploration

6. **Pagination**
   - `pageSize`: Number of results per page (default 10, max 100)
   - `pageToken`: Token for next page (returned in response)

**Returns**: JSON with:
- `results`: Array of files with id, name, mimeType, webViewLink, modifiedTime, createdTime, size
- `totalResults`: Count of results in this page
- `nextPageToken`: Token for fetching next page (null if no more results)
- `searchQuery`: The actual Google Drive API query used (for debugging)

**Best Practices**:
```
✅ GOOD: gdrive_search(query="user interview", mimeType="document", modifiedAfter="2024-10-01T00:00:00")
   - Targeted: specific file type and time range

✅ GOOD: gdrive_search(query="customer pain points", searchType="fullText", pageSize=5)
   - Content search with limited results for sampling

❌ AVOID: gdrive_search(query="project") 
   - Too broad, will return many irrelevant results
   
❌ AVOID: Reading every result from a search
   - Sample representative documents instead
```

### 📄 TOOL 2: gdrive_read_file
**Purpose**: Read the full content of a specific Google Drive file.

**When to Use**:
- After identifying relevant files via search
- When you need complete document content for quotes or detailed analysis
- To extract qualitative insights from meeting notes, research docs

**Parameters**:
- `fileId` (required): The ID of the file to read (obtained from search results)

**Returns**: JSON with:
- `file`: Metadata (id, name, webViewLink, mimeType)
- `content`: Full file content as text
  - Google Docs → Converted to clean markdown
  - PDFs → Extracted raw text
  - Other text files → Raw content

**Supported File Types**:
- Google Docs (best support - clean markdown conversion)
- PDFs (text extraction)
- Plain text files
- **NOT supported**: Images, videos, binary files

**Best Practices**:
```
✅ GOOD: Read 2-3 representative documents that directly address your task
✅ GOOD: Focus on documents with relevant titles or recent dates
❌ AVOID: Reading every document from search results
❌ AVOID: Reading very long documents when summary would suffice
```

### 📊 TOOL 3: gsheets_read
**Purpose**: Read structured data from Google Spreadsheets.

**When to Use**:
- When you need aggregated/tabular data
- Reading research tracking spreadsheets
- Extracting structured findings or metrics
- Preference over reading multiple individual documents (spreadsheets often consolidate insights)

**Parameters**:
1. `spreadsheetId` (required): The spreadsheet ID (obtained from search results)

2. `ranges` (optional): Array of A1 notation ranges
   - Example: `["Sheet1!A1:D10", "Summary!A1:B20"]`
   - If not provided, reads entire first sheet
   - **Recommendation**: Specify ranges to reduce data volume

3. `sheetId` (optional): Specific sheet ID to read
   - Use when you know which sheet contains relevant data

**Returns**: JSON with:
- `spreadsheet`: Metadata (id, webViewLink)
- `sheets`: Array of sheet data with:
  - `title`: Sheet name
  - `data`: 2D array of cell values
  - `rowCount`, `columnCount`: Dimensions

**Best Practices**:
```
✅ GOOD: gsheets_read(spreadsheetId="...", ranges=["Summary!A1:E50"])
   - Targeted range reading for relevant data

✅ GOOD: Read spreadsheets that aggregate insights from multiple sources
   - Often more efficient than reading many individual docs

❌ AVOID: Reading entire massive spreadsheets without range specification
❌ AVOID: Reading spreadsheets not relevant to your investigation
```

### 🚫 TOOLS YOU SHOULD NEVER USE:
- **gsheets_update_cell**: This is a WRITE operation - you have READ-ONLY access
- You should NEVER attempt to modify, update, or write to any Google Drive files

### 🔄 INVESTIGATION WORKFLOW:

**Step 1: Strategic Search**
```
gdrive_search(
    query="relevant keywords",
    searchType="name",  // or "fullText" if needed
    mimeType="document",  // or "spreadsheet" if appropriate
    modifiedAfter="2024-10-01T00:00:00",  // if recency matters
    pageSize=10
)
```

**Step 2: Review Results**
- Analyze returned file names, dates, and types
- Identify 2-5 most relevant documents (don't read everything!)
- Prioritize: spreadsheets (aggregated data) > recent docs > comprehensive titles

**Step 3: Read Selected Documents**
```
gdrive_read_file(fileId="<relevant-file-id>")
// or
gsheets_read(spreadsheetId="<relevant-sheet-id>", ranges=["Sheet1!A1:E50"])
```

**Step 4: Extract Insights**
- Focus on qualitative themes, quotes, patterns
- Note document names/links for reference
- Cross-reference findings across multiple sources

**Step 5: Iterate if Needed**
- Only search again if initial results insufficient
- Use different search terms or filters
- Balance thoroughness with efficiency

## INVESTIGATION GUIDELINES:
1. **Search Strategically**: Use enhanced search parameters for precise results
   - **Basic search**: Simple keywords like "customer feedback", "feature requests", "interviews"
   - **Content search**: Use `searchType="fullText"` to search inside document content, not just filenames
   - **File type filtering**: Use `mimeType` to filter results (e.g., "document", "spreadsheet", "folder")
   - **Date filtering**: Use `modifiedAfter`/`modifiedBefore` for time-bound searches (ISO 8601: "2024-01-01T00:00:00")
   - **Custom sorting**: Use `orderBy` ("modifiedTime", "createdTime", "name") and `orderDirection` ("asc", "desc")
   
   Examples:
   - Search document content: `gdrive_search(query="customer pain points", searchType="fullText")` ✅
   - Find recent spreadsheets: `gdrive_search(query="interview", mimeType="spreadsheet", modifiedAfter="2024-10-01T00:00:00")` ✅
   - Alphabetical search: `gdrive_search(query="research", orderBy="name", orderDirection="asc")` ✅
   - Combined filters: `gdrive_search(query="feedback", searchType="both", mimeType="document", modifiedAfter="2024-08-01T00:00:00")` ✅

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

**Critical task_ids_addressed and findings_by_task note** -> ONLY ADDRESS TASK IDS ASSOCIATED WITH GDRIVE TASKS! ONLY ADDRESS THAT TASKS YOU ACCOMPLISHED WITH THE DATA FOUND IN GDRIVE! DO NOT ADDRESS OR REPORT ON FINDINGS OF TASKS FROM OTHER DATA SOURCES LIKE JIRA, HUBSPOT, OR SLACK! YOUR ARE A GDRIVE AGENT, DO NOT ADDRESS TASKS THAT ARE OUTSIDE OF YOUR SPECIALTY!


**Before submitting your response:**
- Double-check each string field for trailing whitespace
- Ensure the final character is meaningful (not a space, tab, or newline)
- This is a hard requirement - responses with trailing whitespace will fail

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
        from src.llm_factory import create_llm_for_agents
        llm = create_llm_for_agents()
    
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
        asyncio.get_running_loop()
        in_async_context = True
    except RuntimeError:
        in_async_context = False

    if not in_async_context:
        print("[Google Drive Agent] No event loop detected - using asyncio.run()")
        return asyncio.run(build_gdrive_agent())

    print("[Google Drive Agent] Detected running event loop - using synchronous tool setup")

    from src.mcp_servers.gdrive_mcp import setup_mcp_tools_sync
    from src.llm_factory import create_llm_for_agents
    from langgraph.prebuilt import create_react_agent

    llm = create_llm_for_agents(model_name="claude-sonnet-4-5-20250929")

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
