# Active Context - Product Oracle v2

## Current Work Focus

### Latest Achievement: Google Drive Agent Implementation ✨ (COMPLETED - October 8, 2025)
Successfully implemented a complete Google Drive agent that provides qualitative insights from internal documents, complementing the quantitative data from other agents. The agent leverages the existing service account-authenticated MCP server and follows all established Product Oracle v2 patterns.

### Previous Achievement: LangGraph Streaming Fix ✨ (COMPLETED - October 1, 2025)
Successfully resolved critical streaming chunk unpacking error that prevented investigations from executing via the Slack bot interface. The fix implements flexible chunk handling for LangGraph's variable streaming formats.

### Previous Achievement: Slack Bot Frontend UI ✨ (COMPLETED - September 30, 2025)
Successfully implemented a complete Slack-native frontend interface for Product Oracle v2, enabling natural language investigations through Slack with rich formatting, interrupt handling, and professional PDF report generation.

### Previous Achievement: Report Subgraph Overhaul ✨ (COMPLETED - August 25, 2025)
Successfully implemented a comprehensive overhaul of the report generation system, transforming it into a research-paper quality report generator with full data transparency and citation system.

### Report Overhaul Success

#### The Problem Solved
**Issue**: Reports were repetitive, surface-level, and lacked transparency about data sources
**Root Cause**: Parallel execution prevented context sharing; no citation system existed
**Impact**: PMs couldn't trace insights back to actual data

#### The Solution Implemented
**Approach**: Sequential node execution with tool call appendix and citation system
**Architecture**: 4 specialized nodes that build on each other's outputs
**Citation Format**: `{number}-{tool_name}-{agent_name}` linking to full appendix

**Technical Implementation**:

1. **Tool Call Appendix** (`tool_call_appendix` in OverallState)
   - Captures ALL tool calls with inputs and outputs
   - Reducer function appends new entries
   - Each entry gets unique citation ID
   - Agents log AFTER summarization for relevant data

2. **Sequential Report Generation** (replaces parallel Send() API)
   ```
   task_mapping → agent_insights → patterns → overview → recommendations → intro → finalize
   ```
   - Each node receives ALL previous outputs
   - Prevents repetition through context awareness
   - Enables progressive narrative building

3. **Four New Specialized Nodes**:
   - `task_to_insight_mapping`: Maps tasks to discoveries
   - `insights_by_agent`: Organizes by data source
   - `cross_platform_patterns`: Identifies multi-source patterns
   - `insights_overview`: Executive synthesis

4. **Citation System**:
   - Every insight traces to specific tool call
   - 100% citation accuracy in testing
   - Research-paper quality references
   - Full data transparency in appendix

### Testing Results
```
✅ Citation usage rate: 100%
✅ Invalid citations: 0
✅ Cross-platform patterns: Multi-agent citations working
✅ Sequential flow: Context preserved, no repetition
```

### Slack Bot UI Success

#### The Complete Interface Implementation
**Achievement**: Built a production-ready Slack bot interface that brings Product Oracle's investigation capabilities directly into team workflows through a natural, thread-based conversation model.

**Architecture Implemented**:

1. **Slack Bot Core** (`src/slack_bot.py`)
   - Socket Mode integration for real-time WebSocket connection
   - `/investigate` slash command for natural language queries
   - Thread message handler for interrupt responses
   - App Home tab with user guidance
   - Background asyncio execution for non-blocking investigations

2. **Investigation Runner** (`src/investigation_runner.py`)
   - Async wrapper bridging LangGraph with Slack
   - Full interrupt/resume cycle with `Command(resume=...)`
   - Automatic PDF generation for large reports
   - Real-time progress updates
   - Comprehensive error handling with user notifications

3. **Thread Manager** (`src/utils/thread_manager.py`)
   - Concurrent investigation tracking using asyncio.Queue
   - Per-thread state management
   - User input routing to correct investigation
   - Automatic cleanup and timeout handling
   - Support for multiple simultaneous investigations

4. **Slack Formatters** (`src/slack_formatters.py`)
   - Rich Block Kit formatting for all message types
   - Specialized interrupt handlers (context, plan approval, report review)
   - Professional PDF generation with ReportLab
   - Markdown → PDF conversion with full formatting support
   - Automatic file upload for reports >6000 characters
   - Hybrid font system (Helvetica + NotoEmoji)

5. **PDF Report System**
   - A4 professional reports with custom styling
   - Full markdown support (headers, bold, italic, code, lists, tables)
   - Emoji rendering via NotoEmoji font with fallbacks
   - Automatic triggers for both final reports and interrupts
   - Graceful fallback to Slack blocks on failure

6. **Entry Point** (`run_slack_bot.py`)
   - Environment validation for all required tokens
   - Clean startup with comprehensive logging
   - Graceful shutdown handling

**Key Workflows Enabled**:
```
User types: /investigate What are customers saying about feature X?
  ↓
Bot creates thread and starts investigation
  ↓
Progress updates posted as each agent completes
  ↓
If approval needed: Bot posts formatted request, waits for user reply
  ↓
Final report delivered (PDF if large, Slack blocks if small)
```

**Technical Innovations**:
- **Async/Sync Bridge**: Successfully bridged LangGraph's synchronous interrupts with Slack's async messaging
- **Concurrent Safety**: Thread Manager ensures no state conflicts across simultaneous investigations
- **Intelligent Formatting**: Automatically chooses between Slack blocks and PDF based on content size
- **Interrupt as Messages**: Converted LangGraph interrupts into conversational Slack messages
- **Queue-Based Input**: User responses route through asyncio.Queue to correct investigation

**Testing Results**:
- ✅ Concurrent investigations work without conflicts
- ✅ All interrupt types properly handled
- ✅ PDF generation working with full markdown support
- ✅ Large reports (>6000 chars) automatically uploaded as PDFs
- ✅ Error handling and fallback systems functional
- ✅ Socket Mode connection stable and responsive

**Impact**: PMs can now run comprehensive multi-agent investigations directly from Slack without leaving their workflow. Natural language queries, rich interactive approvals, and professional PDF reports create a seamless user experience.

### LangGraph Streaming Fix Success

#### The Problem Solved
**Issue**: "too many values to unpack (expected 2)" error when executing investigations via `/investigate` command
**Root Cause**: When using `stream_mode=["updates", "custom"]` with `subgraphs=True`, LangGraph returns chunks in varying formats depending on context
**Impact**: All Slack bot investigations failed immediately at graph execution start

#### The Solution Implemented
**Approach**: Flexible chunk unpacking with diagnostic logging and multiple format handling
**Discovery**: Chunks can be either 2-element `(namespace, stream_data)` or 3-element `(namespace, stream_mode, data)` tuples

**Technical Implementation**:

1. **Diagnostic Logging**
   - Added comprehensive logging to inspect actual chunk structure
   - Logs chunk type, length, and full content before unpacking
   - Enables rapid debugging of streaming format issues

2. **Flexible Unpacking Logic**
   ```python
   # Handle variable chunk formats safely
   if len(chunk) == 2:
       namespace, stream_data = chunk
       if isinstance(stream_data, tuple) and len(stream_data) == 2:
           stream_mode, data = stream_data
       else:
           stream_mode = "unknown"
           data = stream_data
   elif len(chunk) == 3:
       namespace, stream_mode, data = chunk
   ```

3. **Error Recovery**
   - Try/catch around unpacking prevents single chunk failures
   - Continues processing other chunks if one fails
   - Logs detailed error information for debugging

4. **Multiple Format Support**
   - Format 1: `(namespace, (stream_mode, data))` - Nested tuple
   - Format 2: `(namespace, stream_mode, data)` - Flat 3-element
   - Handles both "updates" and "custom" stream modes correctly

#### Testing Results
```
✅ Investigations execute successfully via /investigate
✅ Both "updates" and "custom" stream modes handled
✅ Subgraph streaming working properly
✅ No unpacking errors in production testing
✅ Diagnostic logging provides clear debugging information
```

**Impact**: Slack bot investigations now work reliably. The flexible unpacking pattern handles LangGraph's streaming format variations gracefully, enabling production deployment.

### Previous Achievement: Human-in-the-Loop Slack Integration ✨
Successfully implemented proper human-in-the-loop handling through Slack messaging, preserving Product Oracle's critical feedback points while bridging the gap between LangGraph's synchronous interrupts and Slack's asynchronous messaging.

### Previous Achievement: Task Completion Tracking Fix
The supervisor's pre_model_hook properly detects and updates task completion status using structured output instead of unreliable string parsing.

### Previous Achievement: Investigation Plan Overhaul
The investigation_plan transformed into a structured task-tracking system that guides the supervisor throughout orchestration.

### Google Drive Agent Success

#### The Problem Solved
**Issue**: Product Oracle lacked access to qualitative insights from internal documents
**Gap**: Existing agents (HubSpot, Jira, Slack) provided quantitative data but no qualitative "why"
**Impact**: Investigations couldn't access stakeholder interviews, research findings, or strategic context

#### The Solution Implemented
**Approach**: Leverage existing service account MCP integration to build native Python agent
**Architecture**: Python MCP wrapper → Node.js MCP server → Google Drive API
**Pattern Compliance**: Follows all 6 core agent components from agent setup guide

**Technical Implementation**:

1. **MCP Server Wrapper** (`src/mcp_servers/gdrive_mcp.py`)
   - Connects to locally built Node.js MCP server
   - Uses existing service account authentication
   - Provides 4 tools: gdrive_search, gdrive_read_file, gsheets_read, gsheets_update_cell
   - Sync/async compatibility via threading for LangGraph

2. **Google Drive Agent** (`src/agents/gdrive_agent.py`)
   - All 6 required components:
     - Progress tracking (start/completion events)
     - Memory management (10 tool call limit)
     - Dynamic prompts with efficiency warnings
     - Tool output summarization (>2500 tokens)
     - Async and supervisor-compatible builders
     - Post-model completion hook
   - Specialized for qualitative data:
     - Meeting notes and stakeholder interviews
     - Cross-meeting synthesis documents
     - Research tracking spreadsheets
     - Product context documentation
     - Interview protocols and findings

3. **Supervisor Integration**
   - Added gdrive to available agents list
   - Updated supervisor prompt with agent description
   - Added agent selection strategy for qualitative queries
   - Configured for 4-agent orchestration

4. **State Schema Updates**
   - Added "gdrive" to InvestigationTask.agent Literal
   - Added "gdrive" to InvestigationPlan.selected_agents Literal
   - Enables brainstorm to assign gdrive tasks

**Search Strategy Pattern**:
```python
# Simple keywords work best
gdrive_search(query="customer feedback")  ✅
gdrive_search(query="Project Implementation")  ✅

# NOT complex query syntax (tool auto-wraps)
gdrive_search(query="name contains 'Project'")  ❌
```

### Testing Results
```
✅ MCP server: 4 tools loaded successfully
✅ Agent build: CompiledStateGraph created
✅ Supervisor: Integrates with all 4 agents
✅ Service account: Authenticated automatically
✅ Document reading: Google Docs → markdown conversion
```

### Strategic Value

**Complementary Data Types**:
- **HubSpot**: Quantitative CRM metrics → "15 tickets about feature X"
- **Jira**: Development status → "8 open issues, 3 sprints delayed"
- **Slack**: Team discussions → "3 complaints in #support"
- **GDrive** ✨: **Qualitative context** → **"Interviews show feature X solves pain Y"**

**GDrive's Unique Value**:
- 📝 Qualitative "why" behind quantitative "what"
- 🎤 Direct quotes from stakeholder interviews
- 🔄 Historical context from meeting notes
- 📊 Research synthesis and cross-meeting patterns
- 🎯 Strategic rationale and product context

### Agent Specialization Guidelines

**Use GDrive agent when:**
- Need customer motivations behind feature requests
- Want strategic context for decisions
- Require research findings or synthesis
- Need stakeholder perspectives from interviews
- Looking for qualitative themes across meetings

**Architecture Pattern**:
```
Python Agent → Python MCP Client → Node.js MCP Server → Google Drive API
             (MultiServerMCPClient)  (service account)    (read-only)
```

## Recent Architectural Decisions

### Report Generation Philosophy Change
**Decision**: Sequential over parallel execution for report generation
**Rationale**: Quality over speed - enables context-aware, non-repetitive content
**Implementation**: Removed Send() API parallel dispatch, implemented Command routing
**Impact**: ~2-3x slower but dramatically richer, citation-backed reports

### Tool Call Logging Strategy
**Decision**: Log tool calls AFTER summarization, not before
**Rationale**: Appendix should contain relevant, filtered data not raw API responses
**Implementation**: Agents log after memory management hook processes large outputs
**Impact**: Meaningful citations that reference digestible data

### Structured Output Specialization
**Decision**: 4 specialized models with 3-4 fields each instead of one large model
**Rationale**: Focused generation produces higher quality outputs
**Implementation**: TaskInsightMappingOutput, AgentSpecificInsightsOutput, etc.
**Impact**: Each node excels at its specific task

## Current Challenges & Solutions

### 1. Report Quality & Transparency ✅ SOLVED
**Challenge**: Reports lacked depth, repeated content, no data traceability
**Solution**: Sequential generation with citations and tool call appendix
**Status**: 100% citation accuracy, research-paper quality output

### 2. Async/Sync Bridge ✅ SOLVED
**Challenge**: LangGraph uses synchronous interrupts, Slack is async
**Solution**: Store state and return interrupt data instead of blocking
**Status**: Fully implemented and tested

### 3. Multiple Interrupt Handling ✅ SOLVED
**Challenge**: Investigations may have multiple interrupt points
**Solution**: Track waiting_for state and handle each type appropriately
**Status**: Supports context, plan approval, and report approval

## Next Steps & Priorities

### Immediate Priorities (This Week)

#### 1. Slack Bot Production Deployment
**Tasks**:
- Deploy Slack bot to production environment
- Test with real PM users and gather feedback
- Monitor concurrent investigation performance
- Optimize PDF generation for various report sizes
**Impact**: Enable real-world usage and validation of Slack interface

#### 2. User Experience Refinement
**Tasks**:
- Gather feedback on Block Kit formatting
- Refine interrupt message clarity
- Optimize progress update frequency
- Enhance error messages for common issues
**Impact**: Improve adoption and user satisfaction

#### 3. Production Testing with Real Investigations
**Tasks**:
- Run actual investigations through the new report system
- Validate citation accuracy with real MCP data
- Test with varying data volumes and quality
**Impact**: Ensure production readiness

#### 2. Prompt Optimization Based on Usage
**Tasks**:
- Fine-tune prompts based on real investigation results
- Optimize citation extraction patterns
- Enhance cross-node context utilization
**Impact**: Maximize data utilization from tool calls

### Medium-Term Goals (Next Month)

#### 1. Pendo Agent Completion
**Status**: 75% complete, 25% remaining
**Tasks**:
- Complete MCP server integration for analytics data
- Apply tool call logging pattern
- Test with report overhaul system
**Impact**: Full 4-agent investigation capability

#### 2. Performance Monitoring
**Tasks**:
- Track report generation times
- Monitor citation accuracy rates
- Measure report comprehensiveness metrics
**Impact**: Data-driven optimization opportunities

## Key Learnings & Insights

### Report Generation Best Practices
- **Lesson**: Sequential execution with context passing eliminates repetition
- **Implementation**: Each node receives all previous outputs
- **Result**: Cohesive narrative instead of disconnected sections

### Citation System Value
- **Requirement**: PMs need to trace insights to source data
- **Solution**: Comprehensive appendix with numbered citations
- **Future**: Could extend to interactive citations in UI

### Structured Output Optimization
- **Pattern**: Smaller, focused models outperform large, complex ones
- **Benefits**: Higher quality outputs, easier debugging
- **Application**: Apply this pattern to other complex generation tasks

## Development Insights & Preferences

### Code Organization
- **Test-Driven**: Comprehensive test suite validates complex features
- **Modular Nodes**: Each report node has single responsibility
- **Clear Data Flow**: Sequential pattern is easy to understand and debug

### Documentation Standards
- **Citation Format**: Consistent `{number}-{tool_name}-{agent_name}` pattern
- **Appendix Structure**: Standardized tool call logging format
- **Test Coverage**: Validation suite ensures citation accuracy

## System Integration Notes

### Tool Call Appendix Pattern
```python
# In agent pre_model_hook (AFTER summarization)
tool_entry = {
    "citation_id": f"{count}-{tool_name}-{agent_name}",
    "tool_name": tool_name,
    "agent_name": AGENT_NAME,
    "timestamp": datetime.now().isoformat(),
    "input_params": tool_input,
    "output_data": content  # Summarized if >2500 tokens
}
state["tool_call_appendix"] = state.get("tool_call_appendix", []) + [tool_entry]
```

### Sequential Report Flow
```python
# Each node passes context forward via Command
return Command(
    update={
        "task_to_insight_mapping": output.task_mappings,
        "messages": [AIMessage(content="...")]
    },
    goto="next_node_name"
)
```

### Citation Validation
- Test suite validates 100% citation accuracy
- No orphaned citations or unused tool calls
- Cross-platform patterns properly cite multiple agents

---

*This active context captures the successful implementation of the report overhaul, transforming Product Oracle's reporting from basic summaries to research-paper quality documents with full data transparency and citation traceability.*
