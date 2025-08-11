# LangGraph Technical Context

## Core Technology Stack

### Primary Framework
- **LangGraph**: Core graph-based agent framework
- **LangChain**: Foundation for LLM integrations and tools
- **Python**: Primary development language (3.8+ required)
- **TypeScript/JavaScript**: Available for JavaScript ecosystem

### Key Dependencies
- **Pydantic**: Data validation and type safety
- **SQLAlchemy**: Database ORM for persistence
- **FastAPI**: Web framework for LangGraph Platform
- **PostgreSQL**: Production database for checkpointing
- **Redis**: Caching and session management

## Core APIs and Components

### 1. Graph Construction API

#### StateGraph
```python
from langgraph.graph import StateGraph, START, END
from typing_extensions import TypedDict

class State(TypedDict):
    # State definition with reducers
    pass

builder = StateGraph(State)
```

#### Node Management
```python
# Add nodes
builder.add_node("node_name", node_function)
builder.add_node(node_function)  # Auto-named

# Node types
def basic_node(state: State) -> dict: pass
def config_node(state: State, config: RunnableConfig) -> dict: pass
def store_node(state: State, config: RunnableConfig, *, store: BaseStore) -> dict: pass
```

#### Edge Management
```python
# Normal edges
builder.add_edge(START, "first_node")
builder.add_edge("node_a", "node_b")
builder.add_edge("last_node", END)

# Conditional edges
builder.add_conditional_edges("node", routing_function)
builder.add_conditional_edges("node", routing_function, path_map)
```

### 2. State Management API

#### State Reducers
```python
from typing import Annotated
from operator import add
from langgraph.graph.message import add_messages

class State(TypedDict):
    # Default reducer (overwrite)
    current_step: str
    
    # Additive reducer
    items: Annotated[list[str], add]
    
    # Message reducer
    messages: Annotated[list[BaseMessage], add_messages]
    
    # Custom reducer
    custom_data: Annotated[dict, custom_reducer_function]
```

#### State Access Patterns
```python
# Read state
def node(state: State):
    current_messages = state["messages"]
    current_step = state["current_step"]
    
# Update state
def node(state: State):
    return {
        "messages": [new_message],
        "current_step": "completed"
    }
```

### 3. Persistence API

#### Checkpointers
```python
# In-memory (development)
from langgraph.checkpoint.memory import MemorySaver
checkpointer = MemorySaver()

# SQLite (local persistence)
from langgraph.checkpoint.sqlite import SqliteSaver
checkpointer = SqliteSaver("checkpoint.db")

# PostgreSQL (production)
from langgraph.checkpoint.postgres import PostgresSaver
checkpointer = PostgresSaver("postgresql://...")
```

#### Thread Management
```python
# Invoke with thread
config = {"configurable": {"thread_id": "conversation_1"}}
result = graph.invoke(input_data, config)

# Get state
state = graph.get_state(config)

# Get state history
history = list(graph.get_state_history(config))

# Update state
graph.update_state(config, {"key": "value"}, as_node="node_name")
```

#### Store API (Long-term Memory)
```python
from langgraph.store.memory import InMemoryStore

store = InMemoryStore()

# Basic operations
store.put(namespace, key, value)
item = store.get(namespace, key)
items = store.search(namespace, query="search_term")

# With semantic search
store = InMemoryStore(index={"embed": embedding_function, "dims": 1536})
items = store.search(namespace, query="semantic query", limit=5)
```

### 4. Control Flow API

#### Command Objects
```python
from langgraph.types import Command
from typing import Literal

def node(state: State) -> Command[Literal["next_node"]]:
    return Command(
        update={"key": "value"},
        goto="next_node"
    )

# Parent graph navigation
def subgraph_node(state: State) -> Command[Literal["parent_node"]]:
    return Command(
        update={"result": "done"},
        goto="parent_node",
        graph=Command.PARENT
    )
```

#### Send API (Map-Reduce)
```python
from langgraph.types import Send

def fan_out_node(state: State) -> list[Send]:
    return [
        Send("process_item", {"item": item})
        for item in state["items"]
    ]
```

### 5. Human-in-the-Loop API

#### Interrupts
```python
from langgraph.interrupt import interrupt

def approval_node(state: State):
    if needs_approval(state):
        interrupt("Please approve this action")
    return {"approved": True}
```

#### Static Interrupts
```python
# Compile with breakpoints
graph = builder.compile(
    interrupt_before=["critical_node"],
    interrupt_after=["review_node"]
)
```

#### Resume Execution
```python
# Resume after interrupt
result = graph.invoke(None, config)

# Resume with updates
graph.update_state(config, {"approved": True})
result = graph.invoke(None, config)
```

### 6. Streaming API

#### Stream Modes
```python
# Stream state updates
for event in graph.stream(input_data, config, stream_mode="updates"):
    print(event)

# Stream full state
for event in graph.stream(input_data, config, stream_mode="values"):
    print(event)

# Stream messages (LLM tokens)
for event in graph.stream(input_data, config, stream_mode="messages"):
    print(event)

# Stream custom data
for event in graph.stream(input_data, config, stream_mode="custom"):
    print(event)

# Stream debug info
for event in graph.stream(input_data, config, stream_mode="debug"):
    print(event)
```

### 7. Prebuilt Components

#### ReAct Agent
```python
from langgraph.prebuilt import create_react_agent

agent = create_react_agent(
    llm=llm,
    tools=tools,
    checkpointer=checkpointer
)
```

#### Tool Node
```python
from langgraph.prebuilt import ToolNode

tool_node = ToolNode(tools)
builder.add_node("tools", tool_node)
```

## Development Workflow

### 1. Local Development Setup
```bash
# Install LangGraph
pip install langgraph langsmith

# For specific integrations
pip install langgraph-checkpoint-sqlite
pip install langgraph-checkpoint-postgres

# Development tools
pip install jupyter ipython
```

### 2. Development Process
```python
# 1. Define state schema
class State(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]

# 2. Create nodes
def my_node(state: State) -> dict:
    return {"messages": [llm.invoke(state["messages"])]}

# 3. Build graph
builder = StateGraph(State)
builder.add_node("my_node", my_node)
builder.add_edge(START, "my_node")
builder.add_edge("my_node", END)

# 4. Compile with persistence
graph = builder.compile(checkpointer=checkpointer)

# 5. Test locally
result = graph.invoke({"messages": [HumanMessage("Hello")]})
```

### 3. Testing Patterns
```python
# Unit test nodes
def test_my_node():
    state = {"messages": [HumanMessage("test")]}
    result = my_node(state)
    assert len(result["messages"]) == 1

# Integration test graph
def test_graph():
    result = graph.invoke({"messages": [HumanMessage("test")]})
    assert result["messages"][-1].content
```

## Deployment Options

### 1. Local Deployment
```python
# Simple local execution
graph = builder.compile()
result = graph.invoke(input_data)

# With persistence
from langgraph.checkpoint.sqlite import SqliteSaver
checkpointer = SqliteSaver("local.db")
graph = builder.compile(checkpointer=checkpointer)
```

### 2. LangGraph Platform (Cloud)
```yaml
# langgraph.json
{
  "dependencies": ["."],
  "graphs": {
    "my_graph": "./my_graph.py:graph"
  },
  "env": ".env"
}
```

```bash
# Deploy to platform
langgraph deploy
```

### 3. Self-Hosted Control Plane
```bash
# Docker deployment
docker run -p 8000:8000 langgraph-control-plane

# Kubernetes deployment
kubectl apply -f langgraph-k8s.yaml
```

### 4. Standalone Container
```dockerfile
FROM python:3.11
COPY . /app
WORKDIR /app
RUN pip install -r requirements.txt
CMD ["python", "app.py"]
```

## Integration Patterns

### 1. LangChain Integration
```python
from langchain.chat_models import init_chat_model
from langchain.tools import tool
from langchain.schema import BaseMessage

# Use LangChain models
llm = init_chat_model("openai:gpt-4")

# Use LangChain tools
@tool
def search_tool(query: str) -> str:
    """Search for information"""
    return search_api(query)

# Use LangChain message types
from langchain.schema import HumanMessage, AIMessage
```

### 2. Database Integration
```python
# PostgreSQL for checkpointing
from langgraph.checkpoint.postgres import PostgresSaver

checkpointer = PostgresSaver(
    postgres_url="postgresql://user:pass@localhost/db"
)

# Custom database operations in nodes
def db_node(state: State):
    result = db_session.query(MyModel).filter_by(id=state["id"]).first()
    return {"result": result}
```

### 3. API Integration
```python
# HTTP API calls in nodes
import httpx

def api_node(state: State):
    response = httpx.get("https://api.example.com/data")
    return {"api_data": response.json()}
```

### 4. External Service Integration
```python
# Redis for caching
import redis

redis_client = redis.Redis(host='localhost', port=6379)

def cached_node(state: State):
    cache_key = f"result:{state['id']}"
    cached = redis_client.get(cache_key)
    if cached:
        return {"result": cached}
    
    result = expensive_operation(state)
    redis_client.setex(cache_key, 3600, result)
    return {"result": result}
```

## Performance Considerations

### 1. State Management
- Keep state size manageable
- Use appropriate reducers
- Consider state compression for large data

### 2. Checkpointing
- PostgreSQL for production persistence
- Regular checkpoint cleanup
- Optimize checkpoint frequency

### 3. Memory Management
- Implement message filtering for long conversations
- Use semantic search for efficient memory retrieval
- Regular memory store maintenance

### 4. Streaming
- Use streaming for real-time user feedback
- Implement proper error handling in streams
- Consider backpressure in high-throughput scenarios

## Security Considerations

### 1. Input Validation
```python
from pydantic import BaseModel, validator

class ValidatedInput(BaseModel):
    user_input: str
    
    @validator('user_input')
    def validate_input(cls, v):
        if len(v) > 1000:
            raise ValueError('Input too long')
        return v
```

### 2. Authentication
```python
def auth_node(state: State, config: RunnableConfig):
    user_id = config["configurable"]["user_id"]
    if not is_authenticated(user_id):
        raise AuthenticationError("User not authenticated")
    return state
```

### 3. Data Privacy
- Encrypt sensitive data in checkpoints
- Use proper namespace isolation in stores
- Implement data retention policies

## Monitoring and Observability

### 1. LangSmith Integration
```python
import os
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_API_KEY"] = "your-api-key"

# Automatic tracing enabled
graph = builder.compile(checkpointer=checkpointer)
```

### 2. Custom Metrics
```python
import time
from prometheus_client import Counter, Histogram

REQUEST_COUNT = Counter('langgraph_requests_total', 'Total requests')
REQUEST_DURATION = Histogram('langgraph_request_duration_seconds', 'Request duration')

def monitored_node(state: State):
    REQUEST_COUNT.inc()
    start_time = time.time()
    
    try:
        result = process_request(state)
        return result
    finally:
        REQUEST_DURATION.observe(time.time() - start_time)
```

### 3. Logging
```python
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def logged_node(state: State):
    logger.info(f"Processing state: {state}")
    result = process_state(state)
    logger.info(f"Result: {result}")
    return result
```

## Error Handling and Recovery

### 1. Node-Level Error Handling
```python
def robust_node(state: State):
    try:
        return process_state(state)
    except ExternalAPIError as e:
        logger.error(f"API error: {e}")
        return {"error": str(e), "retry": True}
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        interrupt(f"Manual intervention required: {e}")
```

### 2. Graph-Level Error Handling
```python
def error_handler(state: State):
    if state.get("error"):
        # Handle error state
        return {"error": None, "status": "recovered"}
    return state

builder.add_node("error_handler", error_handler)
```

### 3. Retry Patterns
```python
def retry_node(state: State):
    max_retries = 3
    retry_count = state.get("retry_count", 0)
    
    if retry_count >= max_retries:
        return {"error": "Max retries exceeded"}
    
    try:
        return process_with_retries(state)
    except Exception as e:
        return {
            "error": str(e),
            "retry_count": retry_count + 1
        }
```

This technical context provides the foundation for implementing any LangGraph application, from simple chatbots to complex multi-agent systems with full production deployment capabilities.
