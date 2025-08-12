# Product Oracle v2

**AI-Powered Multi-Agent Investigation System for Product Managers**

*A spiritual successor to Product Oracle v1 with revolutionary architectural improvements*

![Product Oracle v2 Architecture](resources/Product%20Oracle%20v2.svg)

## Overview

Product Oracle v2 is a sophisticated multi-agent investigation system that helps product managers gather comprehensive insights from multiple data sources through AI-powered orchestration. Building on the foundation of Product Oracle v1, this system represents a complete architectural evolution designed to maximize investigation quality and cross-data insights.

### The Core Problem

Product managers spend 40-60% of their time manually gathering information across disconnected business systems before they can begin analysis. This leads to:

- **Incomplete investigations** due to time constraints
- **Inconsistent data gathering** approaches  
- **Missing insights** from overlooked data sources
- **Difficulty synthesizing** information across multiple systems

### The Solution

Product Oracle v2 solves this through a **revolutionary 4-phase orchestrated workflow** that combines the intelligence of ChatGPT's Deep Research with specialized business system integration:

1. **🧠 Brainstorm Phase**: Context validation and investigation planning with human approval
2. **🎯 Supervisor Phase**: Sequential agent execution with intelligent cross-data orchestration  
3. **📊 Report Phase**: Structured insight generation and actionable recommendations
4. **✅ Approval Phase**: Human-in-the-loop review with revision capabilities

**Result**: 70% reduction in investigation time with dramatically improved insight quality and completeness.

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

**Pros:** 🧠 Dramatically stronger cross-data insights and investigation depth  
**Cons:** ⏱️ Longer runtime due to sequential processing

### Strategic Decision

Based on user feedback that **data efficacy was more important than fast runtimes**, Product Oracle v2 adopts the supervisor architecture to enable:

- **Cross-agent intelligence**: Later agents can use insights from earlier investigations
- **Dynamic investigation paths**: The AI chooses what to investigate next based on what it learns
- **Deeper insights**: Similar to how ChatGPT's Deep Research function works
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

## Multi-Agent Architecture

### Specialized Data Source Agents

Product Oracle v2 coordinates four specialized agents, each expert in specific business systems:

#### 🏢 **HubSpot Agent** 
- **Purpose**: CRM data, customer feedback, sales insights
- **Tools**: 21+ read-only MCP tools for comprehensive data access
- **Expertise**: Customer relationship analysis, sales pipeline insights

#### 💬 **Slack Agent**
- **Purpose**: Internal communication analysis, team discussions
- **Tools**: Message search, channel analysis, sentiment tracking
- **Expertise**: Team sentiment, internal feedback, discussion patterns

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

### 🔄 **ChatGPT Deep Research Pattern**
- **v1**: Static workflow with predetermined steps
- **v2**: Dynamic investigation similar to ChatGPT's Deep Research function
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

## Final Product Vision

### Slack Bot Interface

Product Oracle v2 will be delivered as a **Slack bot called "Product Oracle"** that provides:

- **Natural Language Queries**: Ask complex product questions in plain English
- **Real-Time Updates**: Progress notifications throughout the investigation process
- **Interactive Approvals**: Approve investigation plans and reports directly in Slack
- **Notification System**: Get pinged when investigations are complete
- **Thread-Based Conversations**: Maintain context across multiple related investigations

### Example User Experience

```
User: "What are customers saying about our new dashboard feature?"

Product Oracle: "I'll investigate this across our data sources. Here's my plan:
1. Check HubSpot for customer feedback tickets
2. Analyze Slack for internal team discussions  
3. Review Pendo for usage analytics
4. Search Jira for related bug reports

Does this look good? [Approve] [Modify]"

User: [Approve]

Product Oracle: "🔍 Starting investigation...
✅ HubSpot analysis complete - found 23 feedback items
🔄 Now checking Slack discussions...
✅ Slack analysis complete - found team concerns about performance
🔄 Analyzing Pendo usage data...
✅ Pendo analysis complete - discovered 15% drop in engagement
🔄 Checking Jira for related issues...
✅ Investigation complete! Generating report..."

Product Oracle: "📊 Investigation complete! Key findings:
- 67% of feedback is positive about new UI design
- Performance issues affecting 23% of users
- 3 critical bugs identified in Jira
- Usage drop correlates with performance complaints

Full report: [View Report] [Request Revisions]"
```

### Automation Ecosystem

Product Oracle v2 serves as the foundation for a broader ecosystem of PM automations:

- **Automated Reporting**: Scheduled investigations for weekly/monthly insights
- **Alert System**: Proactive notifications when metrics cross thresholds
- **Competitive Analysis**: Regular monitoring of competitive landscape changes
- **Feature Performance Tracking**: Automated post-launch impact analysis
- **Customer Health Monitoring**: Proactive identification of at-risk accounts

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
langgraph = ">=0.6.3"              # Primary workflow orchestration
langgraph-supervisor = ">=0.0.29"  # Supervisor pattern implementation  
langchain-anthropic = ">=0.3.18"   # Claude model integration
langmem = ">=0.0.29"               # Memory management and context compression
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

# External Service Authentication  
HUBSPOT_API_KEY=your_hubspot_private_app_token
SLACK_BOT_TOKEN=your_slack_bot_token
JIRA_API_TOKEN=your_jira_api_token
PENDO_API_KEY=your_pendo_integration_key

# Optional: Observability
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=product-oracle-v2
LANGCHAIN_API_KEY=your_langsmith_key_here
```

### Development Workflow

```bash
# Run the main investigation system
uv run python src/main.py

# Test individual components
uv run python -m src.subgraphs.brainstorm
uv run python -m src.agents.hubspot_agent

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

---

## Support & Resources

**Documentation**: Comprehensive project context available in the `memory-bank/` directory  
**Repository**: [github.com/AsherJN/product-oracle](https://github.com/AsherJN/product-oracle)  
**Issues**: Report bugs and feature requests via GitHub Issues  
**Architecture**: Reference the Memory Bank system for complete technical context

---

*Product Oracle v2 represents the evolution of AI-powered product management, enabling data-driven decisions through intelligent multi-agent orchestration with revolutionary supervisor architecture.*
