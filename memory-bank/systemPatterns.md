# System Patterns - Product Oracle v2

## Architecture Overview

Product Oracle v2 is built on **LangGraph's Supervisor Multi-Agent Architecture**, implementing a sophisticated orchestration system that prioritizes investigation quality through sequential agent execution and cross-data intelligence.

## Core LangGraph Patterns

### Supervisor Architecture Pattern

Product Oracle v2 implements LangGraph's **Supervisor Architecture**, where agents communicate with a single supervisor that makes intelligent decisions about which agent to call next.

#### Key Characteristics:
- **Sequential Execution**: Agents execute one at a time, allowing each to build upon previous findings
- **Centralized Decision-Making**: Supervisor uses structured output to determine next steps
- **Cross-Agent Intelligence**: Later agents receive context from all previous investigations

#### Implementation Pattern:
```python
# Supervisor makes structured decisions using SupervisorDecision model
def supervisor(state: OverallState) -> Command[Literal["hubspot", "slack", "jira", "pendo", END]]:
    response = llm.with_structured_output(SupervisorDecision).invoke(...)
    return Command(goto=response.next_agent)

# Agents return to supervisor after completion  
def hubspot_agent(state: OverallState) -> Command[Literal["supervisor"]]:
    results = conduct_investigation(state)
    return Command(
        goto="supervisor",
        update={"messages": [results]}
    )
```

### Shared State Schemas Pattern

Product Oracle v2 uses LangGraph's **Shared State Schemas** pattern where all subgraphs communicate via a unified state schema (`OverallState`).

#### Benefits:
- **Simplicity**: No state transformation overhead between subgraphs
- **Direct Communication**: Subgraphs directly read/write shared state fields
- **Performance**: Eliminates state transformation processing
- **Maintainability**: Single source of truth for state structure

#### Implementation:
```python
class OverallState(TypedDict):
    """Unified state schema used by all subgraphs"""
    # Core workflow keys
    messages: Annotated[List[AnyMessage], add_messages]
    user_query: str
    investigation_plan: str
    selected_agents: List[str]
    
    # Subgraph-specific keys
    context_questions: Optional[List[str]]  # Brainstorm
    agent_insights: Optional[str]           # Report
    approval_status: Optional[str]          # Approval
    
    # Shared context
    context: Dict[str, RunningSummary]
    investigation_complete: bool
```

### Subgraph Orchestration Pattern

The system implements a **4-phase subgraph orchestration** where each phase handles a specific aspect of the investigation workflow.

#### Architecture:
```
Main Graph (OverallState)
├── Initialize Node (resource loading)
├── Brainstorm Subgraph (investigation planning)
├── Supervisor Subgraph (agent orchestration)  
├── Report Subgraph (insight synthesis)
└── Approval Subgraph (human validation)
```

#### Key Features:
- **Linear Flow**: Each subgraph completes before the next begins
- **Shared Context**: All subgraphs access the same state schema
- **Human Interrupts**: Approval points use `interrupt()` for human input
- **State Persistence**: Automatic checkpointing via LangGraph Server

## Multi-Agent Coordination Patterns

### Sequential Agent Execution

Unlike parallel execution patterns, Product Oracle v2 implements **sequential coordination** for deeper cross-data analysis.

#### Decision Framework:
```python
# Supervisor evaluates context and makes structured decisions
supervisor_prompt = """
## AGENT SELECTION CRITERIA:
- Choose agent whose data source most directly answers current need
- Consider dependencies: some data sources provide context for others
- Prioritize based on investigation plan sequence

## STRUCTURED OUTPUT REQUIREMENTS:
- next_agent: Which agent to call next or null if complete
- investigation_complete: Boolean indicating thoroughness
- summary: Current understanding from all findings
- confidence_level: 0.0-1.0 confidence in completeness
"""
```

### Cross-Agent Intelligence

Each agent receives context from all previous agents, enabling **cumulative intelligence building**.

#### Context Sharing Pattern:
```python
# Agent receives full investigation context
def slack_agent(state: OverallState):
    # Access previous findings
    hubspot_insights = extract_previous_findings(state.messages, "hubspot")
    
    # Build upon previous discoveries
    investigation_context = f"""
    Previous HubSpot findings: {hubspot_insights}
    Now investigating Slack for related discussions...
    """
    
    # Return enhanced findings
    return {"messages": [enhanced_analysis]}
```

### Structured Output Enforcement

All LLM interactions use **Pydantic models** to ensure consistent, parseable responses.

#### Key Models:
```python
class SupervisorDecision(BaseModel):
    next_agent: Optional[str] = Field(description="Next agent to call")
    investigation_complete: bool = Field(description="Investigation completion status")
    summary: Optional[str] = Field(description="Current findings summary")
    confidence_level: float = Field(ge=0.0, le=1.0, description="Confidence in findings")

class AgentTaskCompletion(BaseModel):
    task_completed: bool = Field(description="Task completion status")
    findings_summary: str = Field(description="Key findings summary")
    confidence_score: float = Field(description="Confidence in findings")
    next_steps: Optional[str] = Field(description="Recommended next steps")
```

## Memory Management Patterns

### LangMem Integration

Product Oracle v2 uses **LangMem** for intelligent context compression and memory management.

#### Memory Strategy:
```python
# Running summary for conversation context
context: Dict[str, RunningSummary]

# Memory management in supervisor
def pre_model_summary(state: OverallState):
    """Compress conversation history before LLM calls"""
    if count_tokens_approximately(state["messages"]) > MAX_TOKENS:
        # Use LangMem to compress while preserving critical information
        compressed = RunningSummary().update(state["messages"])
        return {"context": {"conversation": compressed}}
    return {}
```

### Context Window Management

The system handles large datasets through **intelligent summarization and context preservation**.

#### Techniques:
- **Token Counting**: Monitor context window usage across agent interactions
- **Selective Summarization**: Preserve critical findings while compressing routine interactions
- **Cross-Reference Preservation**: Maintain connections between related findings across agents

## Human-in-the-Loop Patterns

### Strategic Interrupt Points

Product Oracle v2 uses LangGraph's `interrupt()` function at critical decision points to maintain human control.

#### Implementation Pattern:
```python
def approval_node(state: OverallState):
    """Human approval checkpoint"""
    if requires_human_input(state):
        # Pause execution for human review
        interrupt("Human approval required for investigation plan")
    
    # Resume with human input
    user_feedback = state.get("user_feedback")
    return process_approval_decision(user_feedback)
```

### Approval Loop Architecture

The system implements a **revision loop** that allows humans to request changes without losing investigation progress.

#### Flow:
```python
def check_approval(state: OverallState):
    """Route based on approval status"""
    if state.get("approval_status") == "approved":
        return END
    else:
        return "brainstorm"  # Loop back for revision
```

## Error Handling and Resilience Patterns

### Graceful Degradation

The system continues operation with reduced functionality when components fail.

#### Strategies:
```python
# Agent initialization with fallback
try:
    agents = [hubspot_agent, jira_agent, slack_agent, pendo_agent]
except ImportError:
    print("Warning: Some agents unavailable, proceeding with available agents")
    agents = [available_agents]

# Ensure minimum viable system
if not agents:
    raise ValueError("Cannot create supervisor without any agents")
```

### MCP Connection Resilience

Model Context Protocol integrations include **retry logic and timeout handling**.

#### Patterns:
- **Exponential Backoff**: Retry failed MCP calls with increasing delays
- **Circuit Breaker**: Disable failing integrations temporarily
- **Fallback Data**: Use cached data when real-time APIs are unavailable

## State Management Patterns

### Resource Initialization

The system ensures **consistent resource loading** across different execution contexts.

#### Pattern:
```python
def initialize_resources(state: OverallState) -> dict:
    """Defensive resource loading for any execution context"""
    updates = {}
    
    # Extract user query from messages if missing
    if not state.get('user_query'):
        if state.get('messages'):
            updates['user_query'] = state['messages'][0].content
    
    # Load product context if missing
    if not state.get('product_context_summary'):
        updates['product_context_summary'] = PRODUCT_CONTEXT_SUMMARY
    
    return updates
```

### Configuration Management

Environment-aware configuration enables **seamless deployment across contexts**.

#### Factory Pattern:
```python
def create_llm(temperature=0.1):
    """Environment-aware LLM initialization"""
    if os.getenv('AWS_REGION'):
        return ChatBedrock(model="anthropic.claude-3-5-sonnet-20241022-v2:0")
    else:
        return ChatAnthropic(model="claude-3-5-sonnet-20241022")
```

## Slack Bot Integration Patterns

### @Mention Invocation Pattern

Product Oracle v2 uses **@mention-based invocation** for a unified, conversational interface across all contexts.

#### Design Philosophy:
- **Unified Pattern**: Same invocation method works in channels and DMs
- **Conversational**: @mention feels like talking to a team member, not issuing commands
- **Future-Ready**: Foundation for multimodal file attachment support
- **Intuitive**: Aligns with modern AI assistant paradigm (ChatGPT, Claude)

#### Implementation Pattern:
```python
@app.event("app_mention")
async def handle_mention(event, say, client):
    """Handle @ProductOracle mentions in any channel"""
    # Extract query by removing bot mention with regex
    text = event.get('text', '')
    query = re.sub(r'<@[A-Z0-9]+>\s*', '', text).strip()
    
    # Provide helpful guidance if query is empty
    if not query:
        await say(
            thread_ts=event['ts'],
            text="Example: @ProductOracle What are customers saying?"
        )
        return
    
    # Start investigation (same flow as before)
    result = await say(
        text=f"🔍 Starting investigation: {query}",
        blocks=create_investigation_start_blocks(query)
    )
    
    asyncio.create_task(
        run_investigation_with_error_handling(...)
    )
```

#### Query Extraction Logic:
```python
# Regex removes Slack's <@USERID> mention format
# Example: "<@U12345> query text" → "query text"
query = re.sub(r'<@[A-Z0-9]+>\s*', '', text).strip()

# Handles @mention anywhere in message:
# "@ProductOracle query" ✅
# "Hey @ProductOracle query" ✅
# "I wonder @ProductOracle what customers think" ✅
```

#### Benefits Over Slash Commands:
1. **Works Everywhere**: Same pattern in public channels, private channels, and DMs
2. **No Configuration**: No slash command to install or manage
3. **More Natural**: Conversational invocation vs command-driven
4. **File Support**: @mentions support file attachments (future feature)
5. **Discoverable**: Users can @mention like any team member
6. **Thread-Friendly**: Creates natural conversation threads

#### Migration from Slash Commands:
**Old Pattern (Removed)**:
```python
@app.command("/stage-investigate")
async def handle_investigate(ack, command, say):
    await ack()
    query = command.get('text', '')
    # ... start investigation
```

**New Pattern (Current)**:
```python
@app.event("app_mention")
async def handle_mention(event, say, client):
    query = extract_query_from_mention(event['text'])
    # ... start investigation (same logic)
```

#### User Experience:
```
Channels:
  @ProductOracle What are customers saying about feature X?

DMs:
  What are customers saying about feature X?
  (No @mention needed in DMs)
```

### Socket Mode Architecture

Product Oracle v2 uses **Slack's Socket Mode** for real-time bidirectional communication without requiring public webhooks.

#### Key Components:
```python
# Socket Mode setup with async handler
app = AsyncApp(
    token=os.environ.get("SLACK_BOT_TOKEN"),
    app_token=os.environ.get("SLACK_APP_TOKEN")
)

handler = AsyncSocketModeHandler(app, os.environ["SLACK_APP_TOKEN"])
await handler.start_async()
```

#### Benefits:
- **No Public URLs**: Works behind firewalls, no webhook setup needed
- **Real-Time**: WebSocket connection for instant message delivery
- **Development-Friendly**: Same code works locally and in production
- **Secure**: No exposed endpoints to protect

### Thread-Based Conversation Pattern

All investigation communication happens within **Slack threads** for organization and context preservation.

#### Thread Management:
```python
# Start investigation in thread
result = await say(
    text="🔍 Starting investigation...",
    blocks=create_blocks(query)
)
thread_ts = result['ts']  # Use as thread identifier

# All subsequent messages use thread_ts
await say(
    thread_ts=thread_ts,
    text="Progress update..."
)
```

#### Benefits:
- **Organized**: All investigation messages grouped together
- **Contextual**: Easy to follow conversation flow
- **Concurrent**: Multiple investigations in same channel don't interfere
- **Persistent**: Full investigation history preserved

### Async/Sync Bridge Pattern

Bridges **LangGraph's synchronous interrupts** with **Slack's asynchronous messaging** using asyncio queues.

#### Implementation:
```python
class ThreadManager:
    def __init__(self):
        self.user_inputs: Dict[str, asyncio.Queue] = {}
        self.waiting_for_input: Set[str] = set()
    
    async def provide_user_input(self, thread_ts: str, user_input: str):
        """Called by Slack message handler"""
        await self.user_inputs[thread_ts].put(user_input)
    
    async def wait_for_input(self, thread_ts: str) -> str:
        """Called by investigation runner"""
        return await self.user_inputs[thread_ts].get()
```

#### Flow:
1. Investigation encounters LangGraph interrupt
2. Post formatted message to Slack thread
3. Mark thread as waiting for input
4. Investigation awaits on asyncio.Queue.get()
5. User replies in thread
6. Message handler detects reply, adds to queue
7. Investigation resumes with Command(resume=user_input)

### Concurrent Investigation Management

**ThreadManager** enables multiple simultaneous investigations without state conflicts.

#### Tracking Pattern:
```python
# Each thread_ts gets independent resources
self.active_investigations[thread_ts] = asyncio.Event()
self.user_inputs[thread_ts] = asyncio.Queue()

# Thread-safe state access
def is_waiting_for_input(self, thread_ts: str) -> bool:
    return thread_ts in self.waiting_for_input
```

#### Key Features:
- **Independent State**: Each investigation has own queue and tracking
- **No Conflicts**: thread_ts as unique key prevents collisions
- **Automatic Cleanup**: Resources freed when investigation completes
- **Timeout Support**: Optional timeout handling for stale investigations

### Rich Message Formatting Pattern

**Slack Block Kit** provides rich, interactive message formatting for all communication.

#### Formatter Organization:
```python
# Specialized formatters for each message type
format_interrupt_message(interrupt_data)  # Handles all interrupt types
format_context_questions(value)           # Context clarification
format_plan_approval(value)               # Investigation plan approval
format_report_review(value)               # Report review with approval
format_final_report(result)               # Final report with sections
format_agent_update(agent_name, status)   # Progress updates
```

#### Block Kit Patterns:
- **Headers**: Distinctive section headers with emojis
- **Sections**: Formatted text with markdown support
- **Dividers**: Visual separation between sections
- **Context**: Metadata and guidance text
- **Truncation**: Automatic handling of Slack's 3000 char limit

### LangGraph Streaming Pattern

**Flexible Chunk Unpacking** for handling LangGraph's variable streaming formats with diagnostic logging.

#### Problem Context:
When using multiple stream modes (`stream_mode=["updates", "custom"]`) with subgraphs (`subgraphs=True`), LangGraph returns chunks in varying formats that must be handled flexibly.

#### Chunk Format Variations:
```python
# Format 1: Nested tuple (2 elements)
chunk = (namespace, (stream_mode, data))

# Format 2: Flat tuple (3 elements)  
chunk = (namespace, stream_mode, data)

# Format 3: 2 elements with non-tuple stream_data
chunk = (namespace, data)  # stream_data is not a tuple
```

#### Flexible Unpacking Implementation:
```python
async for chunk in self.graph.astream(
    state,
    config,
    stream_mode=["updates", "custom"],
    subgraphs=True
):
    # Debug logging for inspection
    logger.info(f"DEBUG: Received chunk type: {type(chunk)}, length: {len(chunk)}")
    logger.info(f"DEBUG: Chunk content: {chunk}")
    
    # Flexible unpacking with error handling
    try:
        if len(chunk) == 2:
            namespace, stream_data = chunk
            if isinstance(stream_data, tuple) and len(stream_data) == 2:
                stream_mode, data = stream_data
            else:
                # stream_data is not a tuple, treat as data directly
                stream_mode = "unknown"
                data = stream_data
        elif len(chunk) == 3:
            # Alternative format: flat 3-element tuple
            namespace, stream_mode, data = chunk
        else:
            logger.error(f"Unexpected chunk format with {len(chunk)} elements")
            continue
    except Exception as unpack_error:
        logger.error(f"Error unpacking chunk: {unpack_error}")
        continue
    
    # Process based on stream_mode
    if stream_mode == "custom":
        # Handle custom events
        ...
    elif stream_mode == "updates":
        # Handle state updates
        ...
```

#### Key Benefits:
- **Resilient**: Handles multiple chunk formats without failing
- **Debuggable**: Comprehensive logging shows exact chunk structure
- **Error Recovery**: Continues processing if individual chunks fail
- **Production Ready**: Gracefully handles LangGraph format variations

#### When to Use:
- When combining multiple stream modes in LangGraph
- When using `subgraphs=True` with streaming
- Any time chunk format may vary based on execution context
- Production systems requiring robust streaming reliability

### PDF Generation Pattern

**ReportLab** integration for professional PDF reports when content exceeds Slack's limits.

#### Automatic Triggering:
```python
def should_upload_as_file(result: Dict[str, Any]) -> bool:
    """Determine if report needs PDF"""
    final_report = result.get("final_report", "")
    return len(final_report) > 6000  # Conservative threshold
```

#### Generation Pipeline:
```python
# 1. Parse markdown to ReportLab elements
elements = _parse_markdown_to_elements(markdown_text)

# 2. Build PDF with custom styling
doc = SimpleDocTemplate(temp_pdf_path, pagesize=A4)
doc.build(elements)

# 3. Upload to Slack
upload_response = await app_client.files_upload_v2(
    channel=channel,
    file=temp_pdf_path,
    thread_ts=thread_ts
)
```

#### Markdown Support:
- **Headers**: H1-H6 with custom styling
- **Text Formatting**: Bold, italic, inline code
- **Lists**: Bullet points and numbered lists
- **Code Blocks**: Syntax highlighted
- **Emoji**: Hybrid font system (Helvetica + NotoEmoji)

#### Hybrid Font System:
```python
# Regular text uses Helvetica
body_style = ParagraphStyle(
    'CustomBody',
    fontName='Helvetica',
    fontSize=11
)

# Emojis wrapped with NotoEmoji font tags
text = wrap_emojis_with_font_tags(text)  # Inline font switching
```

## Integration Patterns

### MCP Server Architecture

Product Oracle v2 standardizes external integrations through **Model Context Protocol (MCP)**.

#### Benefits:
- **Standardized Interface**: Consistent API patterns across business systems
- **Read-Only Safety**: All integrations are read-only for security
- **Tool Encapsulation**: Each MCP server provides specialized tools for its domain

#### Implementation:
```python
# Each agent uses its specialized MCP server
hubspot_agent = build_agent_with_mcp_server("hubspot")
slack_agent = build_agent_with_mcp_server("slack")
jira_agent = build_agent_with_mcp_server("jira")
pendo_agent = build_agent_with_mcp_server("pendo")
```

## Performance Patterns

### Async Execution

The system leverages **asyncio patterns** for efficient resource utilization.

#### Patterns:
```python
# Main execution with async/await
async def main():
    graph = build_main_graph(subgraphs)
    result = await graph.ainvoke(initial_state, config=config)
    return result

# Streaming for real-time updates
async for event in graph.astream(state, config):
    handle_progress_update(event)
```

### Caching Strategy

**Strategic caching** reduces redundant API calls and improves response times.

#### Levels:
- **File-based Caching**: Cache large MCP responses to disk
- **Memory Caching**: Keep frequently accessed data in memory
- **Context Preservation**: Maintain investigation context across sessions

---

*These system patterns represent the architectural foundation that enables Product Oracle v2 to deliver sophisticated investigation capabilities while maintaining reliability, transparency, and human control.*
