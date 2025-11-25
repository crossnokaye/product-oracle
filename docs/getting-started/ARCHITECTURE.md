# Product Oracle Architecture

Understanding how Product Oracle works will help you make the most of its capabilities and troubleshoot issues effectively. This guide explains the system architecture, key design decisions, and how data flows through the investigation process.

---

## Why Architecture Matters

Before diving into installation, it's helpful to understand:
- **How investigations flow** through the system
- **Why the supervisor pattern** was chosen over alternatives
- **How agents coordinate** to deliver cross-platform insights
- **Where your data goes** (and doesn't go)

**Who should read this**: Anyone installing or administering Product Oracle. Technical background helpful but not required.

---

## High-Level System Overview

Product Oracle consists of five major components working together:

```
┌─────────────────────────────────────────────────────────────┐
│                         Slack Bot                            │
│              (User Interface & Orchestration)               │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                   LangGraph Workflow                         │
│           (4-Phase Investigation Orchestration)             │
│                                                              │
│  Brainstorm → Supervisor → Report → (Approval)              │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                   AI Supervisor                              │
│              (Claude Sonnet 4 + LangMem)                    │
│         Sequential Agent Coordination & Memory              │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                Specialized Agents (4)                        │
│   HubSpot  │  Slack  │  Jira  │  Google Drive              │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│              Model Context Protocol (MCP)                    │
│         Standardized Read-Only API Integration              │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                 Business Systems                             │
│   HubSpot  │  Slack  │  Jira  │  Google Drive              │
└─────────────────────────────────────────────────────────────┘
```

**Key Principle**: Data flows **downward** for investigation, then **upward** for synthesis. Your business data never leaves your infrastructure except to query the systems it originated from.

---

## The Supervisor Pattern ⭐

Product Oracle's **defining architectural innovation** is the supervisor pattern—a strategic choice that prioritizes investigation depth over speed.

### Sequential vs Parallel Execution

#### Product Oracle v1: Orchestrator (Parallel)

```
Orchestrator
     │
     ├─────┬─────┬─────┐
     ▼     ▼     ▼     ▼
  HubSpot Slack Jira Pendo
     │     │     │     │
     └─────┴─────┴─────┘
            │
       Aggregator
```

**How it worked**:
- All agents ran simultaneously in parallel
- Fast execution (agents don't wait for each other)
- Results aggregated after all complete

**Limitation**: Agents couldn't see each other's findings. No cross-data intelligence.

#### Product Oracle v2: Supervisor (Sequential)

```
    Supervisor (Claude AI)
         │
    ┌────┴─────────────┐
    ▼                  │
 HubSpot               │
    │                  │
    ▼                  │
 (Decision: What next?)│
    │                  │
    ▼                  │
 Slack                 │
    │                  │
    ▼                  │
 (Decision: Continue?) │
    │                  │
    ▼                  │
 Google Drive          │
    │                  │
    └────────────────┐ │
                     ▼ ▼
              Report Generation
```

**How it works**:
- Supervisor intelligently decides which agent to call next
- Each agent receives context from **all previous investigations**
- Dynamic decision-making based on discoveries
- Agents can validate/contradict/expand on earlier findings

**Benefits**:
- 🧠 **Cross-Data Intelligence**: Later agents make informed decisions based on earlier findings
- 🎯 **Adaptive Investigation**: Can pursue unexpected leads discovered mid-investigation
- 🔍 **Deeper Insights**: Correlates patterns across disconnected data sources
- 🤔 **Human-Like Reasoning**: Investigates like an experienced analyst

**Trade-Off**: Longer runtime (sequential takes more time than parallel)

### Why Choose Supervisor?

Based on user feedback: **"Data efficacy is more important than fast runtimes."**

When you ask complex questions, you want:
- ✅ Comprehensive answers that consider all angles
- ✅ Cross-platform correlations that reveal hidden patterns
- ✅ Confidence that no critical insights were missed

You can tolerate:
- ⏱️ 5-15 minute investigations instead of 2-5 minutes

**Real-World Example**:
- **Question**: "Why are customers churning after using our dashboard?"
- **Parallel approach**: HubSpot finds churn metrics, Slack sees team discussions, Jira shows bug reports—but connections aren't made
- **Supervisor approach**: 
  1. HubSpot reveals 23% abandonment rate
  2. Supervisor decides to investigate Slack for internal context
  3. Slack finds engineering discussing performance issues
  4. Supervisor connects this to Jira's loading time bugs
  5. **Insight**: Performance issues are driving churn (not feature gaps)

---

## 4-Phase Investigation Workflow

Every investigation flows through four distinct phases:

### Phase 1: 🧠 Brainstorm (Planning + Approval)

**Purpose**: Validate investigation scope and plan strategy

**What happens**:
1. User asks question via `@ProductOracle` in Slack
2. AI analyzes query for context and clarity
3. Determines which agents/data sources are relevant
4. Generates investigation plan
5. Posts plan to Slack thread for **human approval**

**Human Interaction**: You approve the plan or provide feedback for refinement

**Why it matters**: Prevents wasted computation on misunderstood queries. Ensures you and the AI are aligned.

**Example Output**:
```
📋 Investigation Plan Review

Query: "What are customers saying about dashboard performance?"

Investigation Strategy:
1. HubSpot: Check support tickets for dashboard complaints
2. Slack: Analyze internal team discussions about performance
3. Google Drive: Review user research on dashboard usage
4. Jira: Look for performance-related bug reports

Estimated time: 8-12 minutes
Data sources: HubSpot, Slack, Google Drive, Jira

✅ Reply 'approve' to proceed or provide feedback
```

### Phase 2: 🎯 Supervisor (Agent Orchestration)

**Purpose**: Execute investigation with intelligent coordination

**What happens**:
1. Agents execute **sequentially** based on plan
2. Supervisor analyzes each agent's findings
3. Decides which agent should investigate next
4. Each agent receives full context from previous investigations
5. Real-time progress updates posted to Slack thread

**Intelligence**: The supervisor can:
- Adapt the investigation path based on discoveries
- Skip agents if findings are already comprehensive
- Pursue unexpected leads that emerge during investigation
- Validate findings across multiple data sources

**Example Progress Updates**:
```
📊 HUBSPOT: Analyzing customer feedback...
📊 HUBSPOT: Complete - found 23 support tickets mentioning slow loading

💬 SLACK: Analyzing team discussions...
💬 SLACK: Complete - engineering team discussing optimization sprint

📄 GOOGLE DRIVE: Reviewing user research...
📄 GOOGLE DRIVE: Complete - research shows speed is top priority

🎫 JIRA: Checking bug reports...
🎫 JIRA: Complete - 3 P1 bugs related to dashboard performance
```

### Phase 3: 📊 Report (Insight Synthesis)

**Purpose**: Synthesize findings into actionable insights

**What happens**:
1. AI correlates findings across all investigated sources
2. Identifies patterns and cross-platform connections
3. Generates structured report with:
   - Executive summary
   - Key findings by data source
   - Cross-platform insights
   - Actionable recommendations
4. Automatic PDF generation for large reports (>6000 characters)

**Output Format**:
- **Small reports**: Formatted Slack blocks in thread
- **Large reports**: Professional PDF with markdown support, uploaded as file attachment

**Example Report Structure**:
```
Investigation: Dashboard Performance Analysis
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📋 Executive Summary
High adoption but concerning abandonment rate driven by 
performance issues...

🔍 Key Findings

HubSpot (CRM Data):
- 23% of users abandon dashboard after first use
- 15% increase in performance-related support tickets

Slack (Team Discussions):
- Engineering team discussing optimization sprint
- Performance issues known but not prioritized

Google Drive (User Research):
- Speed rated as #1 priority in recent survey
- Users value speed over visual polish

Jira (Development):
- 3 P1 bugs related to loading times
- No current sprint allocation for performance work

💡 Cross-Platform Insight
Performance issues are driving abandonment, not feature gaps.
Team is aware but hasn't prioritized due to competing roadmap.

✅ Recommendations
1. Prioritize performance optimization sprint (immediate)
2. Allocate Jira P1 bugs to current sprint
3. Communicate timeline to customers via support tickets
```

### Phase 4: ✅ Approval (Validation & Refinement)

**Status**: ⏳ **Planned for future release** (infrastructure exists, workflow deferred)

**Purpose**: Human validation and iterative refinement

**Planned features**:
- Review synthesized report in Slack
- Request revisions or additional investigation
- Iterative refinement until approval
- Final report archival

**Why deferred**: Complex state management with feedback loops required more development time than MVP allowed. Foundation exists (async queues, state preservation), primarily needs workflow orchestration.

---

## Multi-Agent Architecture

Product Oracle coordinates **four specialized agents**, each expert in a specific business system:

### 🏢 HubSpot Agent

**Data Source**: CRM and customer feedback  
**Tools**: 21+ read-only MCP tools  
**Expertise**: Customer relationships, support patterns, sales pipeline

**What it investigates**:
- Support ticket analysis
- Customer feedback and sentiment
- Deal pipeline and sales data
- Contact history and interactions

**Data Type**: Quantitative metrics + customer communications

### 💬 Slack Agent

**Data Source**: Internal team communication  
**Tools**: 5 MCP tools with large workspace optimization  
**Expertise**: Team sentiment, internal discussions, collaboration patterns

**What it investigates**:
- Channel message history
- Thread discussions
- Team sentiment and concerns
- Internal feedback patterns

**Data Type**: Qualitative team conversations

**Technical Note**: Implements cache bypass for workspaces with 240K+ token cache files

### 🎫 Jira Agent

**Data Source**: Project management and development workflow  
**Tools**: 25+ MCP tools  
**Expertise**: Development priorities, sprint planning, issue tracking

**What it investigates**:
- Bug reports and issue status
- Feature request tracking
- Sprint allocation and velocity
- Project timeline and blockers

**Data Type**: Quantitative project metrics + qualitative issue descriptions

### 📄 Google Drive Agent

**Data Source**: Internal documentation and research  
**Tools**: 3 core MCP tools (search, read files, read spreadsheets)  
**Expertise**: Strategic context, meeting notes, research findings

**What it investigates**:
- Meeting notes and retrospectives
- User research and stakeholder interviews
- Product strategy documents
- Historical context and decisions

**Data Type**: Qualitative insights—the "why" behind the "what"

**Authentication**: Service account-based (no OAuth popup interruptions)

---

## Sequential Coordination Benefits

The supervisor pattern enables agents to work as a **collaborative team** rather than isolated workers:

### Context Sharing

Each agent receives:
- Full investigation history
- Previous agents' findings
- Supervisor's analysis and decisions
- User's original question with refined context

### Dynamic Investigation Paths

The supervisor can:
- **Pursue leads**: If HubSpot reveals unexpected churn, investigate Slack for team awareness
- **Skip redundancy**: If first two agents provide complete answer, skip remaining agents
- **Validate findings**: Use later agents to confirm or challenge earlier discoveries
- **Expand scope**: Add agents not in original plan if discoveries warrant

### Cross-Platform Correlation

Agents validate and expand on each other:
- **Confirmation**: Jira bug reports confirm Slack performance discussions
- **Expansion**: Google Drive research explains "why" behind HubSpot metrics
- **Contradiction**: Slack shows feature is loved despite HubSpot complaints (suggests UX issue, not concept)

---

## Model Context Protocol (MCP)

Product Oracle uses **Model Context Protocol** to standardize all external integrations.

### What is MCP?

MCP is a standardized protocol for connecting AI systems to external data sources. Think of it as a **universal translator** between Product Oracle and your business systems.

**Analogy**: USB-C for data integrations
- Before USB-C: Every device had different cables (chaos)
- After USB-C: One cable works everywhere (standardization)
- MCP does this for API integrations

### Why MCP Matters

**Without MCP**:
```
Product Oracle ─┬─> Custom HubSpot Integration
                ├─> Custom Slack Integration
                ├─> Custom Jira Integration
                └─> Custom Drive Integration

(4 different authentication methods, error handlers, data formats)
```

**With MCP**:
```
Product Oracle ──> MCP Standard ─┬─> HubSpot MCP Server
                                  ├─> Slack MCP Server
                                  ├─> Jira MCP Server
                                  └─> Drive MCP Server

(1 standard interface, consistent patterns across all integrations)
```

### MCP Benefits

1. **Security**: All MCP servers are **read-only by design**
2. **Consistency**: Same authentication and error handling patterns
3. **Extensibility**: Community can contribute new MCP servers
4. **Maintenance**: Updates to individual servers don't break Product Oracle
5. **Platform Potential**: Product Oracle becomes a **platform**, not just a tool

### Read-Only Security Model

Every MCP integration is **read-only**. Product Oracle can:
- ✅ Search and read data
- ✅ Analyze patterns and trends
- ✅ Generate insights from existing data

Product Oracle **cannot**:
- ❌ Modify customer records
- ❌ Create or update tickets
- ❌ Send messages (except as the bot itself)
- ❌ Delete or edit documents

This ensures Product Oracle is safe to deploy organization-wide.

---

## LangGraph Foundation

Product Oracle is built on **LangGraph**, a framework for building stateful, multi-agent AI applications.

### Shared State Pattern

All components share a single state schema (`OverallState`):

```python
OverallState = {
    messages: [...],              # Conversation history
    user_query: "...",           # Original question
    investigation_plan: "...",   # Approved plan
    selected_agents: [...],      # Which agents to use
    agent_insights: {...},       # Findings by agent
    context: {...},              # Compressed memory
    investigation_complete: bool # Status flag
}
```

**Benefits**:
- Every component reads/writes the same state
- No state transformation overhead between phases
- Single source of truth for investigation status
- Automatic state persistence via LangGraph checkpointing

### Human-in-the-Loop Interrupts

LangGraph's `interrupt()` function enables **strategic pause points** for human approval:

```python
def approval_checkpoint(state):
    """Pause for human review"""
    if needs_approval(state):
        interrupt("Human approval required")
    
    # Resume with human input
    user_response = state.get("user_feedback")
    return process_decision(user_response)
```

**Where we use interrupts**:
1. **Brainstorm Phase**: Approve investigation plan
2. **Report Phase** (planned): Approve final report before archival

**How it works in Slack**:
1. Investigation pauses at checkpoint
2. Bot posts formatted message requesting approval
3. You reply in thread with feedback
4. Investigation resumes with your input

### Memory Management with LangMem

**Challenge**: Investigations can generate massive amounts of data (HubSpot might return 10,000 tickets, Slack might find 500 messages)

**Solution**: LangMem's `RunningSummary` compresses context intelligently:

```python
# Before agent call: Compress if needed
if token_count(state.messages) > 150000:
    compressed = RunningSummary().update(state.messages)
    state.context["investigation"] = compressed

# Preserves critical information while staying under 200K token limit
```

**What gets preserved**:
- Key findings and insights
- Cross-platform correlations
- User's original question
- Critical evidence and citations

**What gets compressed**:
- Verbose API responses
- Repetitive data patterns
- Low-relevance findings

---

## Slack Bot Integration

The Slack bot is Product Oracle's user interface, built for natural team collaboration.

### Socket Mode Architecture

Product Oracle uses **Slack's Socket Mode** for real-time communication:

```
Product Oracle ←──── WebSocket ────→ Slack
   (Your Server)                    (Slack Servers)
```

**Benefits**:
- **No public URLs needed**: Works behind firewalls
- **No webhook setup**: No exposed endpoints to secure
- **Real-time**: Instant message delivery via WebSocket
- **Development-friendly**: Same code works locally and in production

**How it works**:
1. Product Oracle establishes WebSocket connection to Slack
2. Slack sends events (mentions, messages) over WebSocket
3. Product Oracle responds directly in the same connection
4. No publicly accessible URLs required

### Thread-Based Conversations

All investigation communication happens in **Slack threads**:

```
Channel: #product-questions
├─ @ProductOracle What are customers saying about feature X?
   └─ [Thread]
       ├─ 🔍 Starting investigation...
       ├─ 📋 Investigation plan [approval request]
       ├─ 📊 HUBSPOT: Analyzing...
       ├─ 💬 SLACK: Analyzing...
       ├─ 🎫 JIRA: Analyzing...
       └─ 📊 Investigation complete [PDF attached]
```

**Benefits**:
- **Organized**: All messages grouped together
- **Contextual**: Easy to follow investigation flow
- **Concurrent**: Multiple investigations don't interfere
- **Persistent**: Full history preserved for reference

### Async/Sync Bridge

**Challenge**: LangGraph uses synchronous interrupts, Slack uses asynchronous messaging

**Solution**: `ThreadManager` bridges the gap:

```python
# Slack bot (async)
@app.event("message")
async def handle_message(event):
    user_input = event["text"]
    await thread_manager.provide_input(thread_id, user_input)

# Investigation runner (sync/async)
async def run_investigation():
    result = graph.invoke(state)  # Sync call
    
    if "__interrupt__" in result:
        # Wait for user input asynchronously
        user_input = await thread_manager.wait_for_input(thread_id)
        
        # Resume with input
        result = graph.invoke(None, Command(resume=user_input))
```

**Key components**:
- `asyncio.Queue` for each thread
- Event-based waiting (no polling)
- Thread-safe concurrent investigation support

### PDF Generation System

For large reports (>6000 characters), Product Oracle automatically generates professional PDFs:

**Features**:
- Full markdown support (headers, bold, italic, code, lists)
- Hybrid font system: Helvetica (text) + NotoEmoji (emojis)
- Automatic formatting and layout
- Citations and evidence preservation

**When it triggers**:
- Report exceeds 6000 characters (Slack block limit)
- User explicitly requests PDF format
- Investigation involves multiple agents with extensive findings

**Fallback strategy**:
1. Try formatted Slack blocks (for small reports)
2. If too large, generate PDF and upload as file
3. If PDF generation fails, send plain text markdown
4. Always ensure user receives results

---

## Data Flow Example

Let's walk through a complete investigation to see how everything works together:

### User Query

```
User in Slack: @ProductOracle Why is feature adoption lower than expected?
```

### Phase 1: Brainstorm

```
1. Slack Bot receives mention
2. Extracts query text
3. Sends to LangGraph workflow
4. AI analyzes query:
   - Topic: Feature adoption analysis
   - Relevant sources: HubSpot (usage), Slack (feedback), Jira (issues)
5. Generates investigation plan
6. Posts to Slack thread for approval
7. **[INTERRUPT - waits for human approval]**
8. User replies: "approve"
9. Investigation resumes
```

### Phase 2: Supervisor

```
Iteration 1: HubSpot Agent
├─ Supervisor decides: "Start with quantitative usage data"
├─ HubSpot agent investigates CRM
├─ Finds: 34% adoption rate, 45% abandonment after first use
└─ Returns findings to supervisor

Supervisor Analysis:
└─ "Low adoption + high abandonment suggests friction"

Iteration 2: Slack Agent
├─ Supervisor decides: "Check internal team awareness"
├─ Slack agent receives HubSpot findings
├─ Searches channels for feature discussions
├─ Finds: Minimal team promotion, no training provided
└─ Returns findings

Supervisor Analysis:
└─ "Low awareness may explain low adoption"

Iteration 3: Jira Agent
├─ Supervisor decides: "Check for technical barriers"
├─ Jira agent receives HubSpot + Slack context
├─ Searches for feature-related bugs
├─ Finds: 7 P2 usability bugs, 2 P1 crashes
└─ Returns findings

Supervisor Analysis:
└─ "Technical issues explain abandonment"

Decision: Investigation complete (sufficient findings)
```

### Phase 3: Report

```
1. Report generator receives all findings
2. Correlates across data sources:
   - Low adoption (HubSpot) ← Low awareness (Slack)
   - High abandonment (HubSpot) ← Usability bugs (Jira)
3. Generates structured insights:
   - Root cause: Lack of internal promotion + technical issues
   - Supporting evidence from each source
   - Actionable recommendations
4. Formats as professional report
5. Checks size (8500 characters → too large for Slack blocks)
6. Generates PDF with markdown formatting
7. Uploads to Slack thread
```

### Final Output

```
Product Oracle in Slack:
📊 Investigation Complete

PDF: feature_adoption_analysis.pdf (attached above)

Key Insight: Low adoption driven by insufficient internal promotion.
High abandonment caused by usability bugs discovered in testing.

Recommendations:
1. Launch internal training campaign (immediate)
2. Prioritize P1 crash bugs in current sprint
3. Create feature documentation for customer success team

Investigation time: 11 minutes
Data sources: HubSpot, Slack, Jira
```

---

## Key Technical Decisions

Understanding why certain architectural choices were made:

### 1. Structured Outputs (Pydantic Models)

**Problem**: AI responses are unpredictable strings, leading to parsing errors

**Solution**: Every AI decision uses Pydantic-validated structured outputs

```python
class SupervisorDecision(BaseModel):
    next_agent: Optional[str]        # Which agent to call
    investigation_complete: bool     # Are we done?
    summary: str                     # Current understanding
    confidence_level: float          # 0.0-1.0 confidence

# LLM forced to return this exact structure
decision = llm.with_structured_output(SupervisorDecision).invoke(prompt)
```

**Impact**: Eliminates fragile string parsing, ensures reliable coordination

### 2. Sequential Over Parallel

**Problem**: Parallel execution is faster but misses cross-data correlations

**Solution**: Sequential execution with intelligent coordination

**Trade-off accepted**: Longer runtime (10-15 min vs 3-5 min) for significantly better insights

### 3. Read-Only MCP Integration

**Problem**: Write access creates security and liability concerns

**Solution**: All integrations are read-only by design

**Impact**: Safe to deploy organization-wide, no risk of data modification

### 4. Slack-Native Interface

**Problem**: Custom web apps require training and context switching

**Solution**: Deliver through Slack where teams already work

**Impact**: Zero training required, natural workflow integration

### 5. Async/Sync Bridge

**Problem**: LangGraph (sync) must work with Slack bot (async)

**Solution**: `ThreadManager` with asyncio.Queue bridges the gap

**Impact**: Seamless integration despite different programming models

---

## Security & Privacy

### Where Your Data Goes

✅ **Your data stays in your infrastructure**:
- Product Oracle runs on your machine/server
- API keys stored in your environment variables
- Investigation results stored locally

✅ **API calls go to legitimate services**:
- Anthropic (Claude API) for AI reasoning
- Your HubSpot/Slack/Jira accounts for data retrieval
- (Optional) LangSmith for observability

❌ **Your data does NOT**:
- Get sent to third-party analytics
- Get stored in external databases
- Get shared with other Product Oracle users
- Leave your infrastructure except to query the services you already use

### Read-Only Access Model

Product Oracle uses **read-only API tokens** for all business system integrations:

**Can do**:
- Search and read existing data
- Analyze patterns and generate insights
- Return synthesized findings

**Cannot do**:
- Modify customer records
- Create, update, or delete tickets
- Send messages (except as the bot itself in Slack)
- Change system configurations

### Authentication Security

- API keys stored as environment variables (never in code)
- No credentials logged or transmitted to external services
- Slack Socket Mode uses encrypted WebSocket connection
- Google Drive uses service account (no user OAuth)

---

## Next Steps

Now that you understand the architecture:

👉 **[Prerequisites Check](PREREQUISITES.md)** - Verify you have everything needed

👉 **[Installation Guide](../installation/LOCAL_SETUP.md)** - Begin setup process

👉 **[MCP Configuration](../configuration/mcp-servers/OVERVIEW.md)** - Deep dive on agent configuration

---

**Questions about architecture?** Check the [FAQ](../reference/FAQ.md) or open an issue on [GitHub](https://github.com/AsherJN/product-oracle/issues).
