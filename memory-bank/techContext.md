# Technical Context - Product Oracle v2

## Technology Stack

### Core Framework: LangGraph
Product Oracle v2 is built on **LangGraph**, a sophisticated framework for building stateful, multi-actor applications with LLMs.

#### Key LangGraph Components:
- **langgraph**: `>=0.6.3` - Primary workflow orchestration framework
- **langgraph-supervisor**: `>=0.0.29` - Supervisor pattern implementation for multi-agent coordination
- **StateGraph**: Core graph construction and state management
- **Command**: Control flow and state update coordination
- **Human-in-the-Loop**: `interrupt()` function for approval workflows

#### LangGraph Advantages:
- **State Management**: Persistent state across complex workflows
- **Multi-Agent Orchestration**: Built-in patterns for agent coordination
- **Human Control**: Native support for approval and intervention points
- **Scalability**: Production-ready infrastructure with LangGraph Server
- **Observability**: Integrated tracing and debugging capabilities

### Language Model Integration

#### Primary LLM: Claude Sonnet 4
- **Provider**: Anthropic API
- **Model**: `claude-3-5-sonnet-20241022`
- **Temperature**: `0.1` for consistent, deterministic outputs
- **Integration**: `langchain-anthropic >= 0.3.18`

#### Environment-Aware LLM Factory:
```python
def create_llm(temperature=0.1):
    """Environment-aware LLM initialization"""
    if os.getenv('AWS_REGION') or os.getenv('DEPLOYMENT_ENV') == 'aws':
        # AWS Bedrock for production deployment
        return ChatBedrock(
            model="anthropic.claude-3-5-sonnet-20241022-v2:0",
            temperature=temperature
        )
    else:
        # Anthropic API for development
        return ChatAnthropic(
            model="claude-3-5-sonnet-20241022",
            temperature=temperature
        )
```

### Python Development Stack

#### Language & Package Management:
- **Python**: `3.13+` with modern async/await patterns
- **Package Manager**: `uv` - Fast, reliable dependency management
- **Virtual Environment**: `uv venv` for isolated development environments

#### Key Advantages of uv:
- **Speed**: 10-100x faster than pip for installs
- **Reliability**: Consistent dependency resolution
- **Compatibility**: Drop-in replacement for pip/pip-tools
- **Lock Files**: `uv.lock` for reproducible builds

### Core Dependencies

#### LangChain Ecosystem:
```toml
[dependencies]
langchain-core = ">=0.3.29"           # Core abstractions and interfaces
langchain-anthropic = ">=0.3.18"      # Claude model integration
langchain-community = ">=0.3.26"      # Community tools and integrations
```

#### LangGraph Stack:
```toml
langgraph = ">=0.6.3"                 # Primary workflow orchestration
langgraph-supervisor = ">=0.0.29"     # Supervisor pattern implementation
langgraph-checkpoint = ">=2.0.11"     # State persistence and checkpointing
```

#### Memory Management:
```toml
langmem = ">=0.0.29"                   # Memory management and context compression
```

#### Data Validation & Processing:
```toml
pydantic = ">=2.7.4"                   # Type-safe data validation
typing-extensions = ">=4.12.2"         # Enhanced type annotations
```

#### Slack Bot Integration:
```toml
slack-bolt = ">=1.21.4"                # Slack app framework with Socket Mode
aiohttp = ">=3.11.11"                  # Async HTTP client for Socket Mode
```

#### PDF Generation:
```toml
reportlab = ">=4.4.4"                  # Professional PDF generation
markdown2 = ">=2.5.4"                  # Markdown to HTML conversion
pillow = ">=11.3.0"                    # Image processing (reportlab dependency)
```

#### Development & Observability:
```toml
python-dotenv = ">=1.0.1"             # Environment variable management
langsmith = ">=0.1.0"                 # Tracing and observability (optional)
```

### Slack Bot Architecture

#### Components:
Product Oracle v2 includes a complete Slack-native frontend interface with 6 major components:

```
src/
├── slack_bot.py              # Socket Mode app with slash command handlers
├── investigation_runner.py   # Async wrapper for LangGraph execution
├── slack_formatters.py       # Block Kit formatting and PDF generation
└── utils/
    ├── thread_manager.py     # Concurrent investigation tracking
    └── debug_logger.py       # Comprehensive debug logging
```

#### Slack Bot Core (`src/slack_bot.py`):
- **Socket Mode**: WebSocket-based real-time connection
- **Slash Commands**: `/investigate` command handler
- **Event Handlers**: Thread message monitoring for interrupt responses
- **App Home**: User guidance and documentation
- **Background Execution**: Non-blocking asyncio task creation

#### Investigation Runner (`src/investigation_runner.py`):
- **LangGraph Bridge**: Async wrapper for synchronous graph execution
- **Interrupt Detection**: Monitors `__interrupt__` in graph results
- **Resume Logic**: Uses `Command(resume=...)` for continuation
- **PDF Integration**: Automatic file upload for large reports
- **Error Handling**: Comprehensive try/catch with Slack notifications
- **Progress Updates**: Real-time investigation status messages

#### Thread Manager (`src/utils/thread_manager.py`):
- **Concurrent Tracking**: Dict-based management of active investigations
- **AsyncIO Queues**: Per-thread input routing
- **State Management**: Tracks waiting_for_input status
- **Cleanup**: Automatic resource deallocation
- **Timeout Support**: Optional timeout handling for stale investigations

#### Slack Formatters (`src/slack_formatters.py`):
- **Block Kit Formatting**: Rich interactive messages for all scenarios
- **Interrupt Handlers**: Context questions, plan approval, report review
- **PDF Generation**: Full ReportLab integration with markdown support
- **Hybrid Fonts**: Helvetica + NotoEmoji for text and emoji rendering
- **Smart Routing**: Automatic decision between Slack blocks and PDF upload
- **File Upload**: Integration with Slack files API

#### Key Features:
- **Socket Mode Integration**: No webhooks or public URLs required
- **Thread-Based Communication**: All messages grouped in Slack threads
- **Concurrent Investigations**: Multiple simultaneous investigations supported
- **Rich Formatting**: Professional Block Kit messages with sections and dividers
- **PDF Reports**: Automatic generation for large reports (>6000 chars)
- **Emoji Support**: NotoEmoji font with text fallbacks
- **Error Recovery**: Multiple fallback mechanisms for reliability

### External Integration Architecture

#### Model Context Protocol (MCP)
Product Oracle v2 standardizes all external integrations through **Model Context Protocol**, providing consistent, secure access to business systems.

#### MCP Server Implementation:
```python
# Each business system has dedicated MCP server
src/mcp_servers/
├── hubspot_mcp.py      # CRM data integration
├── slack_mcp.py        # Communication analysis
├── jira_mcp.py         # Project management data
└── pendo_mcp.py        # Product analytics
```

#### Security & Safety:
- **Read-Only Access**: All MCP integrations are read-only for security
- **API Token Management**: Secure credential handling via environment variables
- **Rate Limiting**: Respectful API usage patterns
- **Error Handling**: Graceful degradation when external services are unavailable

### Data Sources & Integrations

#### Business System APIs:
- **HubSpot**: `21+ MCP tools` - CRM data, customer feedback, sales insights
- **Slack**: `5 MCP tools` - Internal communication analysis, team discussions
- **Jira**: `25+ MCP tools` - Project management, issue tracking, development workflow
- **Pendo**: `Analytics tools` - User behavior, feature usage, engagement metrics

#### Integration Patterns:
```python
# Standardized MCP integration pattern
async def hubspot_agent():
    mcp_client = MCPClient("hubspot")
    tools = await mcp_client.get_tools()
    return create_agent_with_tools(llm, tools)
```

### Development Environment

#### Local Development Setup:
```bash
# Environment setup
uv venv                                # Create virtual environment
source .venv/bin/activate             # Activate environment (Unix)
uv pip install -e .                   # Install in development mode

# Configuration
cp .env.example .env                   # Copy environment template
# Edit .env with API keys and credentials

# Development server
uv run python src/main.py             # Run main investigation system
```

#### Required Environment Variables:
```bash
# Core AI Services
ANTHROPIC_API_KEY=your_anthropic_key_here

# Slack Bot Integration (required for Slack interface)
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

# Deployment Context (auto-detected)
AWS_REGION=us-west-2                   # Enables Bedrock integration
DEPLOYMENT_ENV=aws                     # Forces AWS mode
```

#### Slack Bot Setup Requirements:
1. **Slack App Creation**: Create app at api.slack.com/apps
2. **OAuth Scopes**: Required bot token scopes:
   - `commands` - For /investigate slash command
   - `chat:write` - For posting messages
   - `files:write` - For PDF uploads
   - `channels:history` - For reading messages in threads
   - `groups:history` - For private channel access
3. **Socket Mode**: Enable Socket Mode and generate App-Level Token
4. **Slash Command**: Configure `/investigate` command (no request URL needed)
5. **Event Subscriptions**: Subscribe to `message.channels` and `message.groups` events

### Architecture Patterns

#### Project Structure:
```
src/
├── __init__.py
├── main.py                    # Main orchestration graph
├── llm_factory.py            # Environment-aware LLM creation
├── state_schemas.py          # Unified state and structured models
├── slack_bot.py              # Slack bot with Socket Mode
├── investigation_runner.py   # Async LangGraph wrapper
├── slack_formatters.py       # Block Kit and PDF formatting
├── subgraphs/               # 4-phase workflow implementation
│   ├── brainstorm.py        # Investigation planning
│   ├── supervisor.py        # Agent orchestration  
│   ├── report.py            # Insight synthesis
│   └── approval.py          # Human validation
├── agents/                  # Specialized business system agents
│   ├── hubspot_agent.py
│   ├── slack_agent.py
│   ├── jira_agent.py
│   └── pendo_agent.py
├── mcp_servers/            # External integration servers
│   ├── hubspot_mcp.py
│   ├── slack_mcp.py
│   ├── jira_mcp.py
│   └── pendo_mcp.py
└── utils/                  # Utility modules
    ├── thread_manager.py   # Investigation state tracking
    └── debug_logger.py     # Debug logging utilities

run_slack_bot.py            # Slack bot entry point
resources/
└── fonts/                  # PDF emoji font support
    └── NotoEmoji-Regular.ttf
```

#### State Management Philosophy:
- **Shared State**: Single `OverallState` schema used across all components
- **Type Safety**: Pydantic models for all data structures
- **Immutability**: State updates through explicit return values
- **Persistence**: Automatic checkpointing via LangGraph infrastructure

### Performance & Scalability

#### Async Architecture:
```python
# Modern async/await patterns throughout
async def main():
    graph = build_main_graph(subgraphs)
    result = await graph.ainvoke(initial_state, config)
    return result

# Streaming for real-time updates
async for event in graph.astream(state, config):
    process_progress_update(event)
```

#### Memory Management:
- **Context Compression**: LangMem integration for intelligent summarization
- **Token Monitoring**: Automatic tracking of context window usage
- **Selective Preservation**: Critical information retention during compression
- **Cache Strategy**: File-based caching for large MCP responses

#### Scalability Considerations:
- **Stateless Nodes**: All nodes designed for horizontal scaling
- **External Dependencies**: Minimal shared state requirements
- **Resource Isolation**: Each agent operates independently
- **Error Recovery**: Graceful degradation patterns

### Development Workflow

#### Running the Slack Bot:
```bash
# Ensure environment variables are set in .env
# SLACK_BOT_TOKEN and SLACK_APP_TOKEN required

# Run the Slack bot
uv run python run_slack_bot.py

# Or with direct python
python run_slack_bot.py
```

#### Testing Strategy:
```bash
# Individual component testing
uv run python -m src.subgraphs.brainstorm
uv run python -m src.agents.hubspot_agent

# Integration testing
uv run python src/main.py

# Slack bot testing (requires Slack workspace)
uv run python run_slack_bot.py

# PDF generation testing
uv run python tests/test_pdf_generation.py

# Agent evaluation (future)
uv run python -m agentevals --config evaluation_config.yaml
```

#### Development Philosophy:
- **Incremental Development**: Build and test components independently
- **Integration Validation**: Ensure components work within larger system
- **Documentation-Driven**: Comprehensive context preservation
- **Error-First Design**: Robust error handling and recovery patterns

### Deployment Architecture

#### LangGraph Server Integration:
- **Development**: Local LangGraph dev server for testing
- **Production**: LangGraph Cloud for scalable deployment
- **Configuration**: `langgraph.json` for server configuration
- **Persistence**: Automatic state management and checkpointing

#### Production Considerations:
- **Environment Detection**: Automatic AWS/local configuration
- **Secret Management**: Secure credential handling
- **Monitoring**: LangSmith integration for observability
- **Scaling**: Horizontal scaling through LangGraph infrastructure

### Security & Compliance

#### API Security:
- **Read-Only Access**: All external integrations are read-only
- **Token Rotation**: Support for credential refresh
- **Rate Limiting**: Respectful API usage patterns
- **Error Sanitization**: Prevent credential leakage in logs

#### Data Handling:
- **Minimal Storage**: Process data without long-term persistence
- **Context Isolation**: Separate investigation contexts
- **Access Control**: Role-based access through deployment platform
- **Audit Logging**: Comprehensive action logging for compliance

---

*This technical context provides the foundation for understanding Product Oracle v2's implementation, enabling effective development, deployment, and maintenance of the system.*
