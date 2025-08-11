# Product Oracle v2 - Technical Context

## Technology Stack

### Core Framework Stack
- **LangGraph**: Primary orchestration framework for multi-agent workflows
- **LangChain**: Core LLM integration and tool orchestration
- **LangMem**: Memory management and context summarization
- **LangGraph Supervisor**: Prebuilt supervisor pattern for agent coordination
- **Pydantic**: Data validation and structured output models

### LLM and AI Services
- **Primary Model**: Claude Sonnet 4 (2025-05-14) via Anthropic API
- **Temperature**: 0.1 for consistent, deterministic outputs
- **Structured Output**: Pydantic model enforcement for all LLM interactions
- **Token Management**: Automatic summarization via LangMem for long conversations

### External Integrations
- **Model Context Protocol (MCP)**: Standardized external API integration
- **HubSpot API**: CRM data access through dedicated MCP server
- **Slack API**: Communication analysis through dedicated MCP server
- **Jira API**: Project management data through dedicated MCP server
- **Pendo API**: Product analytics through dedicated MCP server

### Development Tools
- **Python**: 3.13+ (specified in pyproject.toml)
- **uv**: Package management and virtual environment
- **python-dotenv**: Environment variable management
- **LangSmith**: Optional tracing and observability

## Dependency Analysis

### Core Dependencies (pyproject.toml)
```toml
[project]
dependencies = [
    "agentevals>=0.0.9",           # Agent evaluation and testing
    "langchain>=0.3.27",           # Core LangChain functionality
    "langchain-anthropic>=0.3.18", # Anthropic model integration
    "langchain-core>=0.3.72",      # LangChain core abstractions
    "langchain-mcp-adapters>=0.1.9", # MCP integration adapters
    "langgraph>=0.6.3",            # Primary workflow framework
    "langgraph-prebuilt>=0.6.3",   # Prebuilt patterns and components
    "langgraph-supervisor>=0.0.29", # Supervisor pattern implementation
    "langmem>=0.0.29",             # Memory management
    "pydantic>=2.11.7",            # Data validation and parsing
    "python-dotenv>=1.1.1",       # Environment variable loading
]
```

### Dependency Rationale

#### LangGraph Ecosystem
- **langgraph**: Core workflow orchestration with state management
- **langgraph-prebuilt**: Access to create_supervisor and other patterns
- **langgraph-supervisor**: Specialized multi-agent coordination
- **langgraph API integration**: Automatic checkpointing and deployment support

#### LangChain Integration
- **langchain-core**: Message types, tool patterns, model abstractions
- **langchain-anthropic**: Claude model integration with structured output
- **langchain-mcp-adapters**: Bridge between LangChain tools and MCP servers

#### Memory and State Management
- **langmem**: RunningSummary for intelligent context compression
- **pydantic**: Type-safe state schemas and structured outputs
- **python-dotenv**: Secure credential management

#### Development and Testing
- **agentevals**: Agent performance evaluation and testing frameworks

## MCP Architecture

### Server Structure
```
src/mcp_servers/
├── hubspot_mcp.py    # CRM and customer data access
├── slack_mcp.py      # Internal communication analysis
├── jira_mcp.py       # Project management and tickets
└── pendo_mcp.py      # Product analytics and user behavior
```

### MCP Integration Pattern
Each MCP server provides standardized tool access for specific data sources:

```python
# Standard MCP server initialization pattern
async def initialize_mcp_server(server_config):
    """Initialize MCP server with authentication and tool registration"""
    
    # Server configuration
    server = MCPServer(
        name=server_config["name"],
        version="1.0.0"
    )
    
    # Tool registration
    server.add_tool("search_data", search_data_handler)
    server.add_tool("get_details", get_details_handler)
    
    # Authentication setup
    await server.authenticate(server_config["credentials"])
    
    return server
```

### Agent-MCP Connection Pattern
```python
# Agent initialization with MCP tools
async def build_agent_with_mcp(llm, mcp_server_name):
    """Create agent with MCP-provided tools"""
    
    # Initialize MCP connection
    mcp_client = await initialize_mcp_client(mcp_server_name)
    mcp_tools = await mcp_client.get_available_tools()
    
    # Create ReAct agent with MCP tools
    agent = create_react_agent(
        model=llm,
        tools=mcp_tools,
        state_schema=AgentState,
        max_tool_calls=10
    )
    
    return agent
```

## Development Environment Setup

### Environment Variables
```bash
# Core API Keys
ANTHROPIC_API_KEY=<anthropic-api-key>

# External Service Authentication
HUBSPOT_API_KEY=<hubspot-private-app-token>
SLACK_BOT_TOKEN=<slack-bot-token>
SLACK_APP_TOKEN=<slack-app-level-token>
JIRA_API_TOKEN=<jira-api-token>
JIRA_BASE_URL=<your-jira-instance-url>
PENDO_API_KEY=<pendo-integration-key>

# Optional: LangSmith Tracing
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=product-oracle-v2
LANGCHAIN_API_KEY=<langsmith-api-key>

# Development Configuration
ENVIRONMENT=development
DEBUG=true
LOG_LEVEL=INFO
```

### Local Development Setup
```bash
# Project initialization
git clone <repository>
cd product-oracle-2

# Environment setup with uv
uv venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
uv pip install -e .

# Environment configuration
cp .env.example .env
# Edit .env with your API keys

# Run development server
uv run python src/main.py

# Or run specific components
uv run python -m src.subgraphs.brainstorm
uv run python -m src.agents.hubspot_agent
```

### Testing and Validation
```bash
# Run agent evaluations
uv run python -m agentevals --config evaluation_config.yaml

# Test individual MCP servers
uv run python -c "
import asyncio
from src.mcp_servers.hubspot_mcp import initialize_hubspot_mcp
asyncio.run(initialize_hubspot_mcp())
"

# Validate state schemas
uv run python -c "
from src.state_schemas import OverallState
print('State schemas validated successfully')
"
```

## Configuration Management

### LangSmith Integration
```python
# Optional observability and tracing
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_PROJECT"] = "product-oracle-v2"

# Run configuration with metadata
config = {
    "configurable": {"thread_id": "investigation_001"},
    "run_name": "ProductOracle_Investigation",
    "tags": ["product-oracle", "investigation"],
    "metadata": {
        "project": "product-oracle-v2",
        "query": user_query,
        "execution_type": "main_investigation"
    }
}
```

### Model Configuration
```python
# Flexible model initialization
llm = init_chat_model(
    model="claude-sonnet-4-20250514",  # Latest Anthropic model
    temperature=0.1,                   # Deterministic outputs
    api_key=os.getenv("ANTHROPIC_API_KEY"),
    max_tokens=4000,                   # Response length limit
    timeout=60                         # API timeout handling
)
```

### Error Handling Configuration
```python
# Structured error handling with retries
from langchain.callbacks import RetryCallbackHandler

retry_handler = RetryCallbackHandler(
    max_retries=3,
    backoff_factor=2,
    exceptions_to_retry=[APIConnectionError, RateLimitError]
)

llm = llm.with_config({"callbacks": [retry_handler]})
```

## Deployment Architecture

### LangGraph API Deployment
Product Oracle v2 is designed for deployment on LangGraph Cloud with automatic scaling and state management.

**Deployment Configuration**:
```python
# main.py - Module-level graph for LangGraph API
subgraphs = initialize_subgraphs()
main_graph = build_main_graph(subgraphs)

# No manual checkpointer needed - handled by LangGraph API
# Automatic thread-based state persistence
# Built-in scaling and load balancing
```

**LangGraph Configuration** (langgraph.json):
```json
{
  "name": "product-oracle-v2",
  "dependencies": [
    "./",
    "langchain",
    "langchain-anthropic",
    "langgraph",
    "langgraph-prebuilt",
    "langgraph-supervisor"
  ],
  "graphs": {
    "main": {
      "path": "src.main",
      "variable": "main_graph"
    }
  },
  "env": ".env"
}
```

### Production Considerations

#### Security
- **API Key Management**: Environment-based credential storage
- **Input Validation**: Pydantic models validate all user inputs
- **Output Sanitization**: Structured outputs prevent injection attacks
- **Access Control**: Thread-based isolation for multi-tenant deployment

#### Scalability
- **Stateless Agents**: Each agent execution is independent
- **Memory Management**: LangMem prevents context size issues
- **Resource Limits**: Configurable token limits and timeouts
- **Error Recovery**: Graceful degradation with fallback strategies

#### Monitoring
- **LangSmith Integration**: Comprehensive tracing and analytics
- **Structured Logging**: JSON-formatted logs for aggregation
- **Performance Metrics**: Token usage, execution time, success rates
- **Health Checks**: Agent connectivity and MCP server status

## Development Workflow

### Code Organization Principles
- **Separation of Concerns**: Each subgraph handles distinct workflow phase
- **Type Safety**: Pydantic models for all data structures
- **Testability**: Each component can be tested independently
- **Documentation**: Comprehensive docstrings and type hints

### Testing Strategy
- **Unit Tests**: Individual node functions and state transformations
- **Integration Tests**: Subgraph execution with mock external services
- **End-to-End Tests**: Complete workflow validation with test data
- **Agent Evaluations**: Performance testing with agentevals framework

### Version Control Strategy
- **Feature Branches**: Isolated development for each subgraph
- **State Schema Versioning**: Backward-compatible schema evolution
- **Environment Parity**: Consistent dependencies across dev/staging/prod
- **Configuration Management**: Environment-specific variable management

This technical foundation enables reliable, scalable development and deployment of the Product Oracle v2 system while maintaining flexibility for future enhancements and integrations.
