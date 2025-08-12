# Product Oracle v2 - System Patterns

## Architecture Overview

Product Oracle v2 uses a **shared state subgraph architecture** built on LangGraph, where a main orchestration graph coordinates four specialized subgraphs in a sequential workflow using a unified state schema. This pattern maximizes simplicity while ensuring seamless state sharing across the entire investigation process.

### Core Architectural Patterns

#### 1. Shared State Multi-Level Orchestration
```
Main Graph (OverallState)
├── Brainstorm Subgraph (OverallState)
├── Supervisor Subgraph (OverallState)  
├── Report Subgraph (OverallState)
└── Approval Subgraph (OverallState)
```

**Key Benefits**:
- **Simplicity**: Single unified state schema eliminates transformation overhead
- **Direct Communication**: Subgraphs can directly read/write any state field they need
- **Performance**: No state transformation processing required
- **Maintainability**: Single source of truth for state structure

#### 2. Direct Subgraph Integration Pattern
Subgraphs are added directly as nodes to the main graph without wrapper functions, following LangGraph's Shared State Schemas pattern.

**Implementation Pattern**:
```python
# Initialize graph with unified state schema
builder = StateGraph(OverallState)

# Add subgraphs DIRECTLY as nodes (no wrappers!)
builder.add_node("brainstorm", brainstorm_subgraph)
builder.add_node("supervisor", supervisor_subgraph)
builder.add_node("report", report_subgraph)
builder.add_node("approval", approval_subgraph)
```

**Critical Design Decision**: Each subgraph uses only the state keys it needs from OverallState, ignoring others. This provides natural separation of concerns without transformation complexity.

#### 3. Structured Output Pattern
All decision-making and data extraction uses Pydantic models with structured LLM output, eliminating brittle string parsing and ensuring type safety.

**Implementation Examples**:
```python
# Brainstorm context evaluation
evaluation = llm.with_structured_output(ContextEvaluation).invoke(messages)

# Supervisor decision making
decision = llm.with_structured_output(SupervisorDecision).invoke(messages)

# Report generation
report_section = llm.with_structured_output(RecommendationsOutput).invoke(messages)
```

**Benefits**:
- **Reliability**: Eliminates parsing errors and format inconsistencies
- **Type Safety**: Compile-time validation of data structures
- **Maintainability**: Clear contracts between system components
- **Debugging**: Structured data is easier to inspect and validate

#### 4. Command Pattern for Dynamic Routing
Modern LangGraph Command pattern replaces conditional edge functions with declarative routing decisions embedded in node outputs.

**Implementation Pattern**:
```python
def node_function(state: State) -> Command[Literal["next_node", "alternative_node"]]:
    # Node logic...
    
    if condition:
        return Command(
            update={"field": "value"},
            goto="next_node"
        )
    else:
        return Command(
            update={"field": "other_value"},
            goto="alternative_node"
        )
```

**Advantages Over Conditional Edges**:
- **Clarity**: Routing logic is co-located with business logic
- **Flexibility**: Dynamic routing based on runtime conditions
- **Simplicity**: No separate conditional edge functions needed

#### 5. Human-in-the-Loop (HIL) Pattern
Uses modern `interrupt()` pattern for production-ready human approval workflows, replacing static interrupt configuration.

**Implementation Pattern**:
```python
def approval_node(state: State) -> Command:
    # Request human input dynamically
    user_response = interrupt({
        "type": "approval_request",
        "data": state.get("pending_approval"),
        "options": ["approve", "revise", "clarify"]
    })
    
    # Route based on response
    if user_response.get("decision") == "approve":
        return Command(goto="END", update={"status": "approved"})
    else:
        return Command(goto="revision_node", update={"feedback": user_response})
```

**Production Benefits**:
- **Dynamic**: Interrupts happen at runtime based on business logic
- **Resumable**: Natural resumption with conversation state preservation
- **Flexible**: Different interrupt types for different approval scenarios

## Memory Management Architecture

### Context Preservation Strategy
Uses LangMem `RunningSummary` for intelligent context compression across subgraphs, preventing token limit issues while preserving critical information.

**Implementation Pattern**:
```python
# Pre-model hook for memory management
pre_model_summary = SummarizationNode(
    token_counter=count_tokens_approximately,
    model=llm,
    max_tokens=8000,  # Subgraph-specific limits
    max_summary_tokens=4000,
    output_messages_key="messages",
    context_key="context"
)
```

**Context Merging Strategy**:
```python
def merge_context(parent_context: dict, child_context: dict) -> dict:
    """
    Intelligent merging preserves most recent RunningSummary state
    while maintaining metadata for audit trail.
    """
    merged = parent_context.copy()
    
    for key, value in child_context.items():
        if isinstance(value, RunningSummary):
            # Preserve most recent state based on timestamps
            if hasattr(value, 'last_updated'):
                merged[key] = value if newer_than_existing else merged[key]
            else:
                merged[key] = value  # Default to child context
        else:
            merged[key] = value
    
    return merged
```

### State Persistence Pattern
Thread-based conversation management enables investigation resumption and audit trails.

**Configuration Pattern**:
```python
config = {
    "configurable": {
        "thread_id": f"investigation_{unique_id}"
    },
    "run_name": "ProductOracle_Investigation",
    "tags": ["product-oracle", "investigation"],
    "metadata": {
        "query": user_query,
        "execution_type": "main_investigation"
    },
    "recursion_limit": 50  # Prevent infinite approval loops
}
```

## Agent Architecture Patterns

### Multi-Agent Coordination
The supervisor subgraph uses `langgraph_supervisor` with sequential execution pattern to ensure proper data dependency management.

**Supervisor Configuration**:
```python
supervisor = create_supervisor(
    agents=[hubspot_subgraph, slack_subgraph, jira_subgraph, pendo_subgraph],
    model=llm,
    response_format=SupervisorDecision,  # Structured output
    parallel_tool_calls=False,  # Enforce sequential execution
    pre_model_hook=memory_management,
    post_model_hook=human_intervention_evaluation
)
```

**Agent Selection Logic**:
- **Dynamic**: Supervisor determines optimal agent execution order based on investigation plan
- **Context-Aware**: Each agent receives investigation context and findings from previous agents
- **Fault-Tolerant**: Agent failures trigger structured evaluation for human intervention

### MCP Integration Pattern
External system integration through Model Context Protocol servers, enabling secure and standardized API access.

**MCP Server Pattern**:
```python
# Dedicated MCP servers for each data source
├── mcp_servers/
│   ├── hubspot_mcp.py    # CRM data access
│   ├── slack_mcp.py      # Communication analysis  
│   ├── jira_mcp.py       # Project management data
│   └── pendo_mcp.py      # Analytics and user behavior
```

**Agent-MCP Integration**:
```python
async def build_agent_with_mcp(llm, mcp_server_name):
    """Pattern for creating agents with MCP tool access"""
    
    # Initialize MCP connection
    mcp_tools = await initialize_mcp_tools(mcp_server_name)
    
    # Create agent with MCP tools
    agent = create_react_agent(
        model=llm,
        tools=mcp_tools,
        state_schema=AgentState
    )
    
    return agent
```

## Error Handling and Recovery Patterns

### Graceful Degradation Strategy
System continues operation with reduced functionality when individual components fail, rather than complete failure.

**Implementation Examples**:
```python
# Agent failure handling
def agent_wrapper_with_fallback(agent_function):
    try:
        return agent_function(state)
    except MCPConnectionError:
        return {
            "error": "MCP connection failed",
            "fallback_data": "manual_investigation_required"
        }
    except Exception as e:
        return {
            "error": f"Agent execution failed: {str(e)}",
            "recommendation": "continue_with_available_data"
        }
```

**Structured Error Reporting**:
```python
class AgentTaskCompletion(BaseModel):
    task_completed: bool
    findings_summary: str
    error_encountered: bool = False
    error_details: Optional[str] = None
    confidence_score: float = 1.0
```

### Human Intervention Triggers
Post-model hooks evaluate system state and trigger human intervention when needed, using structured evaluation criteria.

**Intervention Evaluation Criteria**:
1. Agent failures or MCP connection issues
2. Investigation drift from original plan  
3. Conflicting or insufficient information
4. Low confidence scores across multiple agents
5. Critical decision points requiring judgment

## Data Flow Architecture

### Sequential Processing Pipeline
```
User Query → Brainstorm → Supervisor → Report → Approval
     ↑                                            ↓
     └────────── Revision Loop (if needed) ───────┘
```

**State Evolution Pattern**:
- **Brainstorm**: `user_query` → `investigation_plan` + `selected_agents`
- **Supervisor**: `investigation_plan` → `agent_summaries` + `agent_call_history`
- **Report**: `agent_summaries` → `final_report` with structured insights
- **Approval**: `final_report` → `approval_status` with revision capability

### Data Consistency Guarantees
- **State Schema Validation**: Pydantic models ensure data type consistency
- **Context Merging**: RunningSummary state prevents information loss
- **Audit Trail**: Complete message history preserves decision rationale
- **Rollback Capability**: Thread-based state enables investigation restart points

## Deployment and Scalability Patterns

### LangGraph API Integration
System designed for deployment on LangGraph Cloud with automatic state persistence and scaling.

**Production Configuration**:
```python
# Module-level graph for server deployment
subgraphs = initialize_subgraphs()
main_graph = build_main_graph(subgraphs)

# Automatic checkpointing via LangGraph API
# No manual checkpointer configuration needed
```

### Configuration Management
Environment-based configuration with secure credential management and deployment flexibility.

**Configuration Pattern**:
```python
# Environment variables for different deployment contexts
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_PROJECT"] = "product-oracle-v2"

# Model initialization with environment-based selection
llm = init_chat_model(
    model="claude-sonnet-4-20250514",
    temperature=0.1,
    api_key=os.getenv("ANTHROPIC_API_KEY")
)
```

These architectural patterns create a robust, maintainable, and scalable foundation for the Product Oracle v2 system, balancing sophisticated AI orchestration with reliable software engineering practices.
