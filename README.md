# Product Oracle v2

**AI-Powered Multi-Agent Investigation System for Product Managers**

![Product Oracle v2 Architecture](resources/product-oracle-v2.png)

## Overview

Product Oracle v2 is a sophisticated multi-agent investigation system that helps product managers gather comprehensive insights from multiple data sources through AI-powered orchestration. Building on the foundation of Product Oracle v1, this system represents a complete architectural evolution designed to maximize investigation quality and cross-data insights.

Product Oracle v2 uses a **4-phase orchestrated workflow** with specialized business system integration:

1. **🧠 Brainstorm Phase**: Context validation and investigation planning with human approval
2. **🎯 Supervisor Phase**: Sequential agent execution with intelligent cross-data orchestration  
3. **📊 Report Phase**: Structured insight generation and actionable recommendations
4. **✅ Approval Phase**: Human-in-the-loop review with revision capabilities

---

## Architectural Evolution: From Orchestrator to Supervisor

The defining characteristic of Product Oracle v2 is its complete overhaul from v1's **orchestrator architecture** to a **supervisor architecture**—a strategic decision that prioritizes investigation quality over raw speed.

### Product Oracle v1: Orchestrator Pattern
![Orchestrator Architecture](resources/orchestrator.png)

**How it worked:**
- Orchestrator determined which data sources to check
- All agents ran in **parallel** simultaneously
- Results were aggregated and packaged into a report

**Pros:** ⚡ Faster runtime due to parallel execution  
**Cons:** 🔍 Limited cross-data analysis—agents couldn't build on each other's findings

### Product Oracle v2: Supervisor Pattern  
![Supervisor Architecture](resources/supervisor.png)

**How it works:**
- Supervisor acts as an intelligent **investigator**
- Agents execute **sequentially** based on findings
- Each agent builds upon previous discoveries
- Dynamic decision-making about what to investigate next

**Pros:** 🧠 Stronger cross-data insights and investigation depth  
**Cons:** ⏱️ Longer runtime due to sequential processing

### Strategic Decision

Based on user feedback that **data efficacy was more important than fast runtimes**, Product Oracle v2 adopts the supervisor architecture to enable:

- **Cross-agent intelligence**: Later agents can use insights from earlier investigations
- **Dynamic investigation paths**: The AI chooses what to investigate next based on what it learns
- **Deeper insights**: Advanced iterative investigation capabilities
- **Human-like reasoning**: The system thinks and investigates like an experienced product manager

---

## The 4-Phase Investigation Workflow

### 1. 🧠 Brainstorm Phase *(New in v2)*

**Purpose**: Ensure proper investigation planning and scope alignment

**Process**:
- Analyzes user queries for context and clarity
- Validates against ATLAS product information and PM vertical matrix
- Collaboratively refines investigation plan with the user
- Determines if sufficient context exists to proceed

**Human Interaction**: User approves or modifies the investigation plan before execution

### 2. 🎯 Supervisor Phase *(Revolutionary Architecture)*

**Purpose**: Intelligent agent orchestration with cross-data insights

**Process**:
- Sequential agent execution based on investigation plan
- Dynamic decision-making about which agent to call next
- Each agent receives context from all previous investigations
- Builds comprehensive understanding through iterative discovery

**Intelligence**: The supervisor analyzes each agent's findings and strategically determines the next investigation step

### 3. 📊 Report Phase

**Purpose**: Synthesize findings into structured, actionable insights

**Process**:
- Cross-platform data analysis and correlation
- Structured insight generation with clear hierarchies
- Actionable recommendations tailored for product managers
- Executive summary with supporting evidence

**Output**: Comprehensive reports designed for immediate decision-making

### 4. ✅ Approval Phase

**Purpose**: Human-in-the-loop validation and refinement

**Process**:
- User reviews synthesized findings and recommendations
- Opportunity to request revisions or additional investigation
- Iterative refinement until user approval
- Final report generation and archival

**Control**: Users maintain agency throughout the process with meaningful approval points

---

## System Status

### 🚀 **Production Ready Components**
- ✅ **Core Architecture**: Shared state subgraph pattern with LangGraph
- ✅ **Supervisor**: Multi-agent orchestration with 3 active agents
- ✅ **Slack Bot Interface**: Complete Socket Mode implementation with rich formatting
- ✅ **PDF Report Generation**: Professional reports with ReportLab and markdown support
- ✅ **HubSpot Agent**: 21+ MCP tools for CRM data access
- ✅ **Jira Agent**: 25+ MCP tools for project management data  
- ✅ **Slack Agent**: 5 MCP tools with cache bypass solution
- ✅ **Resource Loading**: Product context and PM matrix integration
- ✅ **Memory Management**: LangMem integration for context preservation
- ✅ **Concurrent Investigations**: Thread-safe multi-user support

### 🔧 **In Development**
- ⏳ **Pendo Agent**: Analytics and user behavior data (25% remaining)
- ⏳ **Brainstorm Subgraph**: Investigation planning interface
- ⏳ **Report Subgraph**: Insight synthesis and recommendations
- ⏳ **Approval Subgraph**: Human-in-the-loop review workflows

### 📊 **Current Capabilities**
- **Slack-Native Interface**: Natural language investigations via `/investigate` command
- **Thread-Based Conversations**: All investigation context organized in Slack threads
- **Real-Time Progress Updates**: Live status notifications as agents work
- **Professional PDF Reports**: Automatic generation for large investigations (>6000 chars)
- **Rich Block Kit Formatting**: Interactive messages with sections, dividers, and emojis
- **Multi-Agent Investigations**: Sequential orchestration across HubSpot, Jira, and Slack
- **Context Window Management**: Handles large datasets (240K+ tokens) with cache bypass
- **Concurrent Investigations**: Multiple PMs can run investigations simultaneously
- **Comprehensive Error Handling**: Multiple fallback mechanisms for reliability

---

## Multi-Agent Architecture

### Specialized Data Source Agents

Product Oracle v2 coordinates four specialized agents, each expert in specific business systems:

#### 🏢 **HubSpot Agent** 
- **Purpose**: CRM data, customer feedback, sales insights
- **Tools**: 21+ read-only MCP tools for comprehensive data access
- **Expertise**: Customer relationship analysis, sales pipeline insights

#### 💬 **Slack Agent** ✅ *Production Ready*
- **Purpose**: Internal communication analysis, team discussions
- **Tools**: 5 MCP tools with cache bypass solution for large workspaces
- **Expertise**: Team sentiment, internal feedback, discussion patterns
- **Recent Fix**: Implemented cache bypass solution to handle 240K+ token cache files

#### 🎫 **Jira Agent** 
- **Purpose**: Project management data, feature requests, bug tracking
- **Tools**: Issue search, sprint analysis, workflow insights
- **Expertise**: Development priorities, feature demand analysis

#### 📈 **Pendo Agent**
- **Purpose**: Product analytics, user behavior, feature usage
- **Tools**: Usage analytics, funnel analysis, user journey mapping
- **Expertise**: User behavior insights, feature performance metrics

### Sequential Coordination Benefits

Unlike v1's parallel execution, the supervisor pattern enables:

- **Contextual Investigation**: Each agent receives insights from previous agents
- **Strategic Prioritization**: The supervisor determines optimal investigation order
- **Cross-Source Correlation**: Agents can validate findings across different data sources
- **Adaptive Scope**: Investigation can expand or focus based on discoveries

---

## Key Improvements from Product Oracle v1

### 🧠 **Enhanced Cross-Data Analysis**
- **v1**: Agents worked in isolation, limited cross-correlation
- **v2**: Sequential execution enables agents to build on each other's findings
- **Impact**: Deeper insights through intelligent data correlation

### 🎯 **Investigation Planning (Brainstorm Phase)**
- **v1**: Direct execution based on user query
- **v2**: Collaborative planning phase ensures proper scope and context
- **Impact**: Higher quality investigations with better user alignment

### 🔄 **Dynamic Investigation Pattern**
- **v1**: Static workflow with predetermined steps
- **v2**: Dynamic investigation with adaptive decision-making
- **Impact**: More natural, intelligent investigation experience

### 📡 **Transparency and Progress Updates**
- **v1**: Limited visibility into investigation process
- **v2**: Real-time progress updates throughout orchestration
- **Impact**: Users understand what's happening and why

### 🏗️ **Ecosystem Foundation**
- **v1**: Standalone investigation system
- **v2**: Platform architecture supporting additional AI automations
- **Impact**: Scalable foundation for expanding PM automation capabilities

### 📱 **Modern User Experience**
- **v1**: Manual interaction through LangGraph Studio
- **v2**: Slack bot interface with natural conversation flow
- **Impact**: Seamless integration into existing PM workflows

---

## Slack Bot Interface ✅ **Now Available**

Product Oracle v2 is delivered as a **production-ready Slack bot** that provides:

- **Natural Language Queries**: Ask complex product questions using `/investigate` command
- **Real-Time Updates**: Progress notifications throughout the investigation process
- **Interactive Approvals**: Approve investigation plans and reports via thread replies
- **Professional PDF Reports**: Automatic generation and upload for comprehensive investigations
- **Thread-Based Conversations**: All investigation context preserved in organized threads
- **Concurrent Investigations**: Support for multiple PMs investigating simultaneously
- **Rich Formatting**: Beautiful Block Kit messages with sections, dividers, and emojis

### Implementation Highlights

**Socket Mode Architecture**: Real-time WebSocket connection without requiring webhooks or public URLs
- Secure behind-firewall deployment
- Development and production use the same code
- No exposed endpoints to manage

**Async/Sync Bridge**: Seamlessly connects LangGraph's synchronous interrupts with Slack's asynchronous messaging
- asyncio.Queue for user input routing
- Thread-safe concurrent investigation management
- No state conflicts between investigations

**PDF Generation System**: Professional reports with ReportLab integration
- Full markdown support (headers, bold, italic, code, lists, tables)
- Hybrid font system (Helvetica + NotoEmoji) for emoji rendering
- Automatic triggering for reports >6000 characters
- Multiple fallback mechanisms for reliability

### Example User Experience

```
User: /investigate What are customers saying about our new dashboard feature?

Product Oracle: 🔍 Starting investigation... [creates thread]

Product Oracle: 📋 Investigation Plan Review

Investigation Strategy:
1. HubSpot: Check support tickets and customer feedback
2. Slack: Analyze internal team discussions  
3. Pendo: Review usage analytics and engagement metrics
4. Jira: Look for related bug reports and feature requests

Data sources to investigate: HubSpot, Slack, Pendo, Jira

✅ Reply 'approve' to proceed or provide feedback for changes

User: approve

Product Oracle: 🔍 Investigation started. Analyzing your query...

Product Oracle: 📊 HUBSPOT: Analyzing customer feedback...

Product Oracle: 📊 HUBSPOT: Analysis complete - found 23 feedback items

Product Oracle: 💬 SLACK: Analyzing internal team discussions...

Product Oracle: 💬 SLACK: Analysis complete - discovered team performance concerns

Product Oracle: 📈 PENDO: Analyzing usage analytics...

Product Oracle: 📈 PENDO: Analysis complete - 67% adoption but 23% abandonment

Product Oracle: 🎯 JIRA: Checking related issues...

Product Oracle: 🎯 JIRA: Analysis complete - 3 critical bugs identified

Product Oracle: 📊 Investigation Complete

PDF: investigation_report.pdf (attached above)

Objective: Analyze customer feedback on dashboard feature
Data Sources: HUBSPOT, SLACK, PENDO, JIRA

Key Finding: High initial adoption suggests strong user interest, 
but performance issues driving abandonment and support burden.

Recommendation: Prioritize performance optimization sprint before 
investing in additional dashboard features.

✅ Investigation complete! The full report has been uploaded 
as a file attachment above.
```

**Real Implementation**: This is how the Slack bot works today. Thread-based conversations keep all context organized, progress updates provide transparency, and professional PDF reports deliver comprehensive insights ready for stakeholder communication.

### Automation Ecosystem

Product Oracle v2 serves as the foundation for a broader ecosystem of PM automations

---

## Technical Implementation

### Core Architecture

**Framework**: Built on LangGraph with shared state subgraph architecture
- **Unified State Schema**: Single `OverallState` across all subgraphs for seamless data flow
- **Command Pattern Routing**: Modern LangGraph routing with declarative decision-making
- **Human-in-the-Loop**: Production-ready `interrupt()` pattern for approval workflows

### AI & Language Models

**Primary LLM**: Claude Sonnet 4 (2025-05-14) via Anthropic API
- **Temperature**: 0.1 for consistent, deterministic outputs
- **Structured Output**: Pydantic model enforcement for all LLM interactions
- **Memory Management**: LangMem `RunningSummary` for intelligent context compression

### External Integrations

**Model Context Protocol (MCP)**: Standardized external API integration
- **HubSpot MCP Server**: 21+ read-only tools for CRM data access
- **Slack MCP Server**: Communication analysis and sentiment tracking  
- **Jira MCP Server**: Project management and issue tracking
- **Pendo MCP Server**: Product analytics and user behavior insights

### Development Stack

**Language & Package Management**:
- **Python**: 3.13+ with modern async/await patterns
- **uv**: Fast, reliable package management and virtual environments
- **Pydantic**: Type-safe data validation and structured outputs

**Key Dependencies**:
```toml
# Core Framework
langgraph = ">=0.6.3"              # Primary workflow orchestration
langgraph-supervisor = ">=0.0.29"  # Supervisor pattern implementation  
langchain-anthropic = ">=0.3.18"   # Claude model integration
langmem = ">=0.0.29"               # Memory management and context compression

# Slack Bot Integration
slack-bolt = ">=1.21.4"            # Slack app framework with Socket Mode
aiohttp = ">=3.11.11"              # Async HTTP for Socket Mode

# PDF Generation
reportlab = ">=4.4.4"              # Professional PDF generation
markdown2 = ">=2.5.4"              # Markdown to HTML conversion
pillow = ">=11.3.0"                # Image processing (reportlab dependency)
```

### Architecture Patterns

**Shared State Multi-Level Orchestration**:
```python
Main Graph (OverallState)
├── Brainstorm Subgraph (OverallState)
├── Supervisor Subgraph (OverallState)  
├── Report Subgraph (OverallState)
└── Approval Subgraph (OverallState)
```

**Benefits**:
- **Simplicity**: Single unified state schema eliminates transformation overhead
- **Direct Communication**: Subgraphs directly read/write state fields
- **Performance**: No state transformation processing required
- **Maintainability**: Single source of truth for state structure

### Error Handling & Recovery

**Graceful Degradation**: System continues operation with reduced functionality when components fail
- **MCP Connection Failures**: Automatic retry with exponential backoff
- **Agent Execution Errors**: Structured error reporting with human intervention triggers
- **Context Management**: Automatic summarization prevents token limit issues

---

## Getting Started

### Prerequisites

- **Python 3.13+** with uv package manager
- **Anthropic API key** for Claude Sonnet 4 access
- **External API credentials** (HubSpot, Slack, Jira, Pendo)
- **LangSmith account** (optional, for observability)

### Installation

```bash
# Clone the repository
git clone git@github.com:AsherJN/product-oracle.git
cd product-oracle-2

# Create virtual environment and install dependencies
uv venv
source .venv/bin/activate  # Linux/Mac
# or .venv\Scripts\activate  # Windows
uv pip install -e .

# Configure environment variables
cp .env.example .env
# Edit .env with your API keys and credentials
```

### Configuration

Required environment variables:
```bash
# Core AI Services
ANTHROPIC_API_KEY=your_anthropic_key_here

# Slack Bot Integration (for Slack interface)
SLACK_BOT_TOKEN=xoxb-your-bot-token    # Bot User OAuth Token
SLACK_APP_TOKEN=xapp-your-app-token    # App-Level Token for Socket Mode

# External Service Authentication  
HUBSPOT_API_KEY=your_hubspot_private_app_token
JIRA_API_TOKEN=your_jira_api_token
PENDO_API_KEY=your_pendo_integration_key

# Optional: Observability
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=product-oracle-v2
LANGCHAIN_API_KEY=your_langsmith_key_here
```

#### Slack App Setup

To use the Slack bot interface, create a Slack app with these configurations:

1. **Create App**: Visit https://api.slack.com/apps and create a new app
2. **OAuth Scopes** (Bot Token Scopes):
   - `commands` - For /investigate slash command
   - `chat:write` - For posting messages
   - `files:write` - For PDF uploads
   - `channels:history` - For reading messages in threads
   - `groups:history` - For private channel access
3. **Socket Mode**: Enable Socket Mode and generate App-Level Token
4. **Slash Command**: Create `/investigate` command (no request URL needed with Socket Mode)
5. **Event Subscriptions**: Subscribe to `message.channels` and `message.groups` events
6. **Install to Workspace**: Install the app and copy the Bot Token and App Token

### Development Workflow

```bash
# Run the Slack bot (primary interface)
uv run python run_slack_bot.py

# Run the main investigation system (direct/testing)
uv run python src/main.py

# Test individual components
uv run python -m src.subgraphs.brainstorm
uv run python -m src.agents.hubspot_agent

# Test PDF generation
uv run python tests/test_pdf_generation.py

# Run agent evaluations
uv run python -m agentevals --config evaluation_config.yaml
```

### Example Usage

```python
from src.main import main_graph

# Initialize investigation
config = {
    "configurable": {"thread_id": "investigation_001"},
    "run_name": "ProductOracle_Investigation"
}

# Run investigation
result = main_graph.invoke(
    {"user_query": "What are customers saying about our dashboard redesign?"},
    config=config
)

print(result["final_report"])
```

---

## Development & Contribution

### Memory Bank System

This project uses a comprehensive **Memory Bank** documentation system:

- **`projectbrief.md`**: Foundation document with core requirements and success criteria
- **`productContext.md`**: User experience goals, personas, and value propositions
- **`systemPatterns.md`**: Technical architecture patterns and implementation decisions
- **`techContext.md`**: Technology stack, dependencies, and development setup
- **`activeContext.md`**: Current work focus, recent decisions, and next steps
- **`progress.md`**: Implementation status, milestones, and evolution tracking

### Contributing Guidelines

1. **Understand Context**: Read relevant Memory Bank files for complete project understanding
2. **Follow Patterns**: Use established architectural patterns documented in `systemPatterns.md`  
3. **Modular Development**: Create independent, testable components following the subgraph structure
4. **Update Documentation**: Update Memory Bank files with significant changes and learnings
5. **Test Integration**: Validate components work correctly within the larger system

### Development Philosophy

- **Human-Centered Design**: Always include human validation at critical decision points
- **Modular Architecture**: Each component develops independently while integrating seamlessly
- **Documentation-Driven**: Comprehensive context preservation for future development
- **Safety First**: Read-only operations with comprehensive error handling and recovery
- **Incremental Enhancement**: Add features systematically with thorough validation
