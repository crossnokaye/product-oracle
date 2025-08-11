# LangGraph System Patterns

## Core Architecture Patterns

### 1. StateGraph Pattern
The fundamental pattern for all LangGraph applications:

```python
from langgraph.graph import StateGraph, START, END
from typing_extensions import TypedDict

class State(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    # Additional state keys...

# Build graph
builder = StateGraph(State)
builder.add_node("node_name", node_function)
builder.add_edge(START, "node_name")
builder.add_edge("node_name", END)
graph = builder.compile()
```

**Key Components:**
- **State Schema**: Defines data structure and reducers
- **Nodes**: Python functions that process state
- **Edges**: Define execution flow
- **Compilation**: Creates executable graph

### 2. State Management Patterns

#### Default Reducer (Overwrite)
```python
class State(TypedDict):
    current_step: str  # Overwrites previous value
```

#### Additive Reducer
```python
from operator import add
from typing import Annotated

class State(TypedDict):
    items: Annotated[list[str], add]  # Appends to list
```

#### Message Reducer
```python
from langgraph.graph.message import add_messages

class State(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
```

#### Custom Reducer
```python
def custom_reducer(current: dict, update: dict) -> dict:
    # Custom logic for combining state
    return {**current, **update}

class State(TypedDict):
    data: Annotated[dict, custom_reducer]
```

### 3. Node Patterns

#### Basic Node
```python
def my_node(state: State) -> dict:
    # Process state
    return {"key": "updated_value"}
```

#### Node with Config
```python
def my_node(state: State, config: RunnableConfig) -> dict:
    user_id = config["configurable"]["user_id"]
    # Use config in processing
    return {"result": f"Processed for {user_id}"}
```

#### Node with Store Access
```python
def my_node(state: State, config: RunnableConfig, *, store: BaseStore) -> dict:
    # Access long-term memory
    memories = store.search(("user", "memories"))
    return {"context": memories}
```

### 4. Edge Patterns

#### Normal Edges
```python
builder.add_edge("node_a", "node_b")  # Always goes A -> B
builder.add_edge(START, "first_node")
builder.add_edge("last_node", END)
```

#### Conditional Edges
```python
def routing_function(state: State) -> str:
    if state["condition"]:
        return "node_b"
    return "node_c"

builder.add_conditional_edges(
    "node_a",
    routing_function,
    {"node_b": "node_b", "node_c": "node_c"}
)
```

#### Command Pattern for Control Flow
```python
def my_node(state: State) -> Command[Literal["next_node"]]:
    return Command(
        update={"key": "value"},
        goto="next_node"
    )
```

## Agent Architecture Patterns

### 1. Router Agent
Simple decision-making agent that routes to different paths:

```python
def router_node(state: State) -> Command[Literal["path_a", "path_b", END]]:
    decision = llm.invoke(state["messages"])
    
    if "path_a" in decision.content:
        return Command(goto="path_a")
    elif "path_b" in decision.content:
        return Command(goto="path_b")
    else:
        return Command(goto=END)
```

### 2. ReAct Agent Pattern
Reasoning and Acting in a loop:

```python
from langgraph.prebuilt import create_react_agent

def create_react_agent_pattern():
    tools = [search_tool, calculator_tool]
    agent = create_react_agent(llm, tools)
    return agent

# Or custom implementation:
def react_node(state: State):
    # 1. Reason about what to do
    # 2. Choose and call tools
    # 3. Observe results
    # 4. Decide if done or continue
    pass
```

### 3. Custom Agent Pattern
Specialized agent with custom logic:

```python
def custom_agent(state: State):
    # Custom reasoning logic
    if needs_research(state):
        return Command(goto="research_node")
    elif needs_analysis(state):
        return Command(goto="analysis_node")
    else:
        return Command(goto=END)
```

## Multi-Agent System Patterns

### 1. Network Pattern
Agents can communicate with any other agent:

```python
def agent_a(state: State) -> Command[Literal["agent_b", "agent_c", END]]:
    decision = decide_next_agent(state)
    return Command(
        update={"last_agent": "agent_a"},
        goto=decision
    )
```

### 2. Supervisor Pattern
Central coordinator manages agent execution:

```python
def supervisor(state: State) -> Command[Literal["agent_1", "agent_2", END]]:
    next_agent = llm_decide_next_agent(state)
    return Command(goto=next_agent)

def agent_1(state: State) -> Command[Literal["supervisor"]]:
    result = do_agent_work(state)
    return Command(
        update={"agent_1_result": result},
        goto="supervisor"
    )
```

### 3. Hierarchical Pattern
Supervisor of supervisors:

```python
# Top-level supervisor
def top_supervisor(state: State) -> Command[Literal["team_a", "team_b"]]:
    return Command(goto=select_team(state))

# Team A as subgraph
team_a_graph = create_team_graph()
builder.add_node("team_a", team_a_graph)
```

### 4. Handoff Pattern
Agent-to-agent handoffs with context:

```python
@tool
def handoff_to_specialist():
    """Transfer to specialist agent"""
    return Command(
        update={"context": "transferred_from_generalist"},
        goto="specialist_agent",
        graph=Command.PARENT
    )
```

## Communication Patterns

### 1. Shared State Communication
Agents communicate through shared state channels:

```python
class SharedState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    shared_context: dict
    agent_results: dict
```

### 2. Message-Based Communication
Using message history for agent coordination:

```python
def agent_a(state: State):
    response = llm.invoke(state["messages"])
    return {
        "messages": [AIMessage(
            content=response.content,
            name="agent_a"  # Identify source agent
        )]
    }
```

### 3. Tool-Based Handoffs
Agents use tools to communicate:

```python
@tool
def communicate_with_agent_b(message: str):
    """Send message to agent B"""
    return Command(
        update={"agent_b_input": message},
        goto="agent_b"
    )
```

## Workflow Patterns

### 1. Sequential Workflow
Linear progression through steps:

```python
builder.add_edge(START, "step_1")
builder.add_edge("step_1", "step_2")
builder.add_edge("step_2", "step_3")
builder.add_edge("step_3", END)
```

### 2. Branching Workflow
Conditional paths based on state:

```python
def branch_condition(state: State) -> str:
    if state["needs_approval"]:
        return "approval_step"
    return "continue_step"

builder.add_conditional_edges("decision_point", branch_condition)
```

### 3. Parallel Workflow
Multiple paths executing simultaneously:

```python
def fan_out(state: State) -> list[Send]:
    return [
        Send("parallel_task_1", {"task": "task_1"}),
        Send("parallel_task_2", {"task": "task_2"}),
        Send("parallel_task_3", {"task": "task_3"})
    ]

builder.add_conditional_edges("start", fan_out)
```

### 4. Map-Reduce Pattern
Process multiple items then combine results:

```python
def map_items(state: State) -> list[Send]:
    return [Send("process_item", {"item": item}) for item in state["items"]]

def reduce_results(state: State) -> dict:
    # Combine results from parallel processing
    return {"final_result": combine_results(state["results"])}
```

## Human-in-the-Loop Patterns

### 1. Approval Pattern
Pause for human approval before critical actions:

```python
def approval_node(state: State):
    if needs_approval(state):
        # Pause execution for human review
        interrupt("Please review and approve this action")
    return {"approved": True}
```

### 2. Review and Edit Pattern
Allow humans to review and modify state:

```python
def review_node(state: State):
    if needs_review(state):
        interrupt("Please review and edit the draft")
    return state  # Human can update state during interrupt
```

### 3. Validation Pattern
Validate human input before proceeding:

```python
def validate_input(state: State):
    if not is_valid_input(state["user_input"]):
        interrupt("Invalid input. Please provide valid information.")
    return {"validated": True}
```

## Memory Patterns

### 1. Short-term Memory (Thread-scoped)
Maintained in graph state:

```python
class State(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    conversation_context: dict
    user_preferences: dict
```

### 2. Long-term Memory (Cross-session)
Using stores for persistent memory:

```python
def save_memory(state: State, store: BaseStore):
    namespace = (state["user_id"], "preferences")
    store.put(namespace, "profile", state["user_data"])

def load_memory(state: State, store: BaseStore) -> dict:
    namespace = (state["user_id"], "preferences")
    profile = store.get(namespace, "profile")
    return {"user_profile": profile}
```

### 3. Semantic Memory Pattern
Facts and knowledge storage:

```python
def update_semantic_memory(state: State, store: BaseStore):
    facts = extract_facts(state["messages"])
    namespace = (state["user_id"], "facts")
    
    for fact in facts:
        store.put(namespace, generate_id(), {"fact": fact})
```

### 4. Episodic Memory Pattern
Experience and interaction history:

```python
def save_interaction(state: State, store: BaseStore):
    interaction = {
        "timestamp": datetime.now(),
        "user_input": state["messages"][-2].content,
        "agent_response": state["messages"][-1].content,
        "outcome": state["result"]
    }
    namespace = (state["user_id"], "interactions")
    store.put(namespace, generate_id(), interaction)
```

## Persistence Patterns

### 1. Checkpointing Pattern
Automatic state persistence:

```python
from langgraph.checkpoint.memory import MemorySaver

checkpointer = MemorySaver()
graph = builder.compile(checkpointer=checkpointer)

# Use with thread_id for persistence
config = {"configurable": {"thread_id": "conversation_1"}}
result = graph.invoke(input_data, config)
```

### 2. State Recovery Pattern
Resume from specific checkpoints:

```python
# Get state history
history = graph.get_state_history(config)

# Resume from specific checkpoint
checkpoint_config = {
    "configurable": {
        "thread_id": "conversation_1",
        "checkpoint_id": "specific_checkpoint_id"
    }
}
result = graph.invoke(None, checkpoint_config)
```

### 3. State Update Pattern
Modify state externally:

```python
# Update state from outside the graph
graph.update_state(
    config,
    {"key": "new_value"},
    as_node="specific_node"
)
```

## Best Practices

### 1. State Design
- Keep state schema simple and focused
- Use appropriate reducers for each state key
- Separate concerns between different state keys

### 2. Node Design
- Make nodes pure functions when possible
- Handle errors gracefully
- Keep nodes focused on single responsibilities

### 3. Flow Control
- Use Command for complex routing with state updates
- Prefer conditional edges for simple routing
- Design clear, predictable flow patterns

### 4. Error Handling
- Implement robust error handling in nodes
- Use interrupts for human intervention on errors
- Design fallback paths for critical failures

### 5. Testing
- Test individual nodes in isolation
- Test complete workflows end-to-end
- Use deterministic inputs for reproducible tests

These patterns form the foundation for building robust, scalable LangGraph applications. They can be combined and extended to create sophisticated AI agent systems.
