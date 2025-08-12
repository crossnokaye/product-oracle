# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Product Oracle v2 is a sophisticated multi-agent investigation system built with LangGraph that helps product managers gather insights from multiple data sources through AI-powered orchestration.

## Development Commands

### Running the Application
```bash
# Start development server with hot reload
langgraph dev

# Run main investigation workflow
python src/main.py

# Debug mode with verbose output
langgraph debug
```

### Testing & Validation
```bash
# Run tests (when implemented)
langgraph test

# Deploy to LangGraph Cloud
langgraph deploy
```

### Dependencies
```bash
# Install dependencies (using UV package manager)
uv install
```

## Architecture

### Core Graph Structure
The system uses a hierarchical subgraph architecture with state transformations between levels:

```
Main Graph (OverallState) → coordinates all subgraphs
├── Brainstorm (BrainstormState) → validates context and plans investigation  
├── Supervisor (SupervisorState) → orchestrates agent execution
├── Report (ReportState) → generates structured insights
└── Approval (ApprovalState) → human-in-the-loop review
```

### Key Files
- `src/main.py`: Main orchestration graph that coordinates all subgraphs
- `src/state_schemas.py`: All Pydantic models for state management
- `src/state_transformations.py`: Type-safe state conversion between subgraphs
- `src/subgraphs/`: Individual workflow components (brainstorm, supervisor, report, approval)
- `src/agents/`: Specialized agents for different data sources (HubSpot, Slack, Jira, Pendo)

### State Management Pattern
All state transitions use structured Pydantic models with explicit typing:
- Use `Command[Literal["next_node"]]` for dynamic routing
- All LLM decisions must use structured output models
- State transformations use wrapper functions for type safety

### Agent Coordination
- Agents execute sequentially through the Supervisor
- Each agent decision uses the `SupervisorDecision` model
- Memory is preserved across agent executions via shared context

## Development Guidelines

### When Adding New Agents
1. Create agent file in `src/agents/` following existing pattern (see `hubspot_agent.py`)
2. Define structured output models for agent decisions
3. Add agent to supervisor's routing logic
4. Implement corresponding MCP server if needed

### When Modifying Subgraphs
1. Update state schema in `src/state_schemas.py`
2. Add transformation logic in `src/state_transformations.py`
3. Ensure Command routing is properly typed
4. Test state transitions thoroughly

### LangGraph Best Practices
- Always use `interrupt()` for human-in-the-loop, not `interrupt_before`
- Use structured outputs for all LLM decisions
- Implement proper error boundaries with try/except
- Add comprehensive logging for debugging

### Memory Management
- Use LangMem for context compression in long conversations
- Preserve investigation history across subgraph transitions
- Clear unnecessary state data after each phase

## Current Implementation Status

### Completed
- Main orchestration graph with state management
- Brainstorm subgraph with HIL approval
- Supervisor subgraph with agent coordination
- HubSpot agent with partial MCP integration
- All state schemas and transformations

### In Progress
- Report subgraph (scaffolded, needs implementation)
- Approval subgraph (scaffolded, needs implementation)
- MCP server implementations

### Pending
- Slack, Jira, and Pendo agents
- Comprehensive test suite
- Production error handling
- Performance optimization

## Environment Setup

### Local Development
Required environment variables for local development:
```bash
ANTHROPIC_API_KEY=          # Primary LLM (Claude Sonnet 4)
OPENAI_API_KEY=            # Alternative LLM
LANGCHAIN_API_KEY=         # LangSmith tracing
LANGCHAIN_TRACING_V2=true  # Enable tracing
LANGCHAIN_PROJECT=product-oracle-v2
TAVILY_API_KEY=            # Web search capability
HUBSPOT_PRIVATE_APP_ACCESS_TOKEN=  # CRM access
SLACK_MCP_XOXP_TOKEN=      # Slack access
```

### AWS Deployment with Bedrock
The application automatically switches to AWS Bedrock when deployed in AWS:

```bash
# Required for AWS Bedrock mode
DEPLOYMENT_ENV=aws          # Triggers Bedrock mode
AWS_REGION=us-east-1        # Your AWS region

# Optional Bedrock configuration
BEDROCK_MODEL_ID=anthropic.claude-3-5-sonnet-20241022-v2:0  # Override default model
ANTHROPIC_MODEL=             # Not needed in AWS mode

# Other service tokens still required
LANGCHAIN_API_KEY=         # LangSmith tracing
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=product-oracle-v2
TAVILY_API_KEY=
HUBSPOT_PRIVATE_APP_ACCESS_TOKEN=
SLACK_MCP_XOXP_TOKEN=
```

**Important:** When running in AWS with IRSA (IAM Roles for Service Accounts):
- No AWS credentials need to be explicitly set
- The pod's service account provides credentials automatically
- Ensure the IRSA role has `bedrock:InvokeModel` permissions for the required models

### LLM Configuration Details

The `src/llm_factory.py` module handles automatic environment detection:

1. **Local Mode** (default):
   - Uses Anthropic API directly with `ANTHROPIC_API_KEY`
   - Model: `claude-sonnet-4-20250514` (or set via `ANTHROPIC_MODEL`)

2. **AWS Bedrock Mode** (when `DEPLOYMENT_ENV=aws` or `AWS_REGION` is set):
   - Uses AWS Bedrock with IRSA role credentials
   - Model: `anthropic.claude-3-5-sonnet-20241022-v2:0` (or set via `BEDROCK_MODEL_ID`)
   - Automatically maps Anthropic model names to Bedrock equivalents

To verify which mode is active:
```python
from src.llm_factory import get_llm_info
print(get_llm_info())
```

## Testing Strategy

When implementing tests:
1. Unit test individual subgraphs with mock states
2. Integration test full workflows end-to-end
3. Test MCP server connections separately
4. Validate state transformations maintain data integrity

## Common Tasks

### Adding a new data source
1. Create agent in `src/agents/`
2. Add to supervisor routing
3. Create MCP server if external API
4. Update state schemas if needed

### Debugging workflow issues
1. Enable LangSmith tracing
2. Use `langgraph debug` for step-through
3. Check state transformations for data loss
4. Verify Command routing logic

### Deploying to production
1. Ensure all API keys are configured
2. Test all agent connections
3. Validate memory management under load
4. Deploy with `langgraph deploy`