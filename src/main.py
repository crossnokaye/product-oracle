"""
main.py - Product Oracle v2 Main Orchestration
"""

import asyncio
import os
from typing import TypedDict, Annotated, List, Dict, Optional
from dotenv import load_dotenv

# LangGraph imports
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

# LangChain imports
from langchain_core.messages import AnyMessage, HumanMessage
from langchain.chat_models import init_chat_model

# Memory management
from langmem.short_term import RunningSummary

# State schemas
from src.state_schemas import OverallState

# State transformations
from src.state_transformations import (
    call_brainstorm_subgraph,
    call_supervisor_subgraph,
    call_report_subgraph,
    call_approval_subgraph,
    merge_context
)

# Load environment variables
load_dotenv()

# Configure LangSmith tracing (optional)
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_PROJECT"] = "product-oracle-v2"


# ========== Shared Resources ==========

# Initialize LLM
llm = init_chat_model(
    model="claude-sonnet-4-20250514",
    temperature=0.1,
    api_key=os.getenv("ANTHROPIC_API_KEY")
)

# Note: Checkpointer not needed when using LangGraph API - persistence is handled automatically


# ========== Subgraph Initialization ==========

def initialize_subgraphs():
    """
    Initialize all subgraphs with proper configuration.
    
    Note: The actual subgraph building functions will be imported from
    their respective modules once they are implemented.
    
    Returns:
        dict: Dictionary of initialized subgraphs
    """
    
    # Import subgraph builders (these will be implemented in their respective files)
    try:
        from src.subgraphs.brainstorm import build_brainstorm_subgraph
        from src.subgraphs.supervisor import build_supervisor_subgraph
        from src.subgraphs.report import build_report_subgraph
        from src.subgraphs.approval import build_approval_subgraph
        
        # Core subgraphs - checkpointer handled automatically by LangGraph API
        brainstorm_subgraph = build_brainstorm_subgraph(llm=llm)
        supervisor_subgraph = build_supervisor_subgraph(llm=llm)
        report_subgraph = build_report_subgraph(llm=llm)
        approval_subgraph = build_approval_subgraph(llm=llm)
        
        return {
            "brainstorm": brainstorm_subgraph,
            "supervisor": supervisor_subgraph,
            "report": report_subgraph,
            "approval": approval_subgraph
        }
    except ImportError as e:
        print(f"Warning: Subgraph imports not yet available: {e}")
        # Return placeholder for now
        return {
            "brainstorm": None,
            "supervisor": None,
            "report": None,
            "approval": None
        }


# If agents need async initialization (for MCP tools)
async def initialize_agents():
    """
    Initialize individual agents asynchronously.
    
    Note: The actual agent building functions will be imported from
    their respective modules once they are implemented.
    
    Returns:
        dict: Dictionary of initialized agents
    """
    
    try:
        from src.agents.hubspot_agent import build_hubspot_agent
        from src.agents.slack_agent import build_slack_agent
        from src.agents.jira_agent import build_jira_agent
        from src.agents.pendo_agent import build_pendo_agent
        
        hubspot_agent = await build_hubspot_agent(llm=llm)
        slack_agent = await build_slack_agent(llm=llm)
        jira_agent = await build_jira_agent(llm=llm)
        pendo_agent = await build_pendo_agent(llm=llm)
        
        return {
            "hubspot": hubspot_agent,
            "slack": slack_agent,
            "jira": jira_agent,
            "pendo": pendo_agent
        }
    except ImportError as e:
        print(f"Warning: Agent imports not yet available: {e}")
        # Return placeholder for now
        return {
            "hubspot": None,
            "slack": None,
            "jira": None,
            "pendo": None
        }


# ========== Main Graph Construction ==========

def build_main_graph(subgraphs: dict):
    """
    Build the main orchestration graph with all subgraphs and approval loop.
    
    Args:
        subgraphs: Dictionary of initialized subgraphs
        
    Returns:
        Compiled StateGraph ready for execution
    """
    
    # Initialize graph with OverallState schema
    builder = StateGraph(OverallState)
    
    # Create wrapper functions with subgraph closures
    def brainstorm_wrapper(state: OverallState) -> dict:
        if subgraphs["brainstorm"] is None:
            # Placeholder behavior if subgraph not yet implemented
            return {
                "messages": state["messages"],
                "investigation_plan": ["Placeholder investigation plan"],
                "selected_agents": ["hubspot", "slack"]
            }
        return call_brainstorm_subgraph(state, subgraphs["brainstorm"])
    
    def supervisor_wrapper(state: OverallState) -> dict:
        if subgraphs["supervisor"] is None:
            # Placeholder behavior if subgraph not yet implemented
            return {
                "messages": state["messages"],
                "agent_summaries": ["Placeholder agent summary"],
                "agent_call_history": ["Placeholder call history"],
                "investigation_complete": True
            }
        return call_supervisor_subgraph(state, subgraphs["supervisor"])
    
    def report_wrapper(state: OverallState) -> dict:
        if subgraphs["report"] is None:
            # Placeholder behavior if subgraph not yet implemented
            return {
                "messages": state["messages"],
                "final_report": ["Placeholder final report"]
            }
        return call_report_subgraph(state, subgraphs["report"])
    
    def approval_wrapper(state: OverallState) -> dict:
        if subgraphs["approval"] is None:
            # Placeholder behavior if subgraph not yet implemented
            return {
                "messages": state["messages"],
                "approval_status": "approved"  # Auto-approve for testing
            }
        return call_approval_subgraph(state, subgraphs["approval"])
    
    # Add nodes (wrapper functions, not direct subgraphs)
    builder.add_node("brainstorm", brainstorm_wrapper)
    builder.add_node("supervisor", supervisor_wrapper)
    builder.add_node("report", report_wrapper)
    builder.add_node("approval", approval_wrapper)
    
    # Define main workflow edges
    builder.add_edge(START, "brainstorm")
    builder.add_edge("brainstorm", "supervisor")
    builder.add_edge("supervisor", "report")
    builder.add_edge("report", "approval")
    
    # Conditional edge for approval loop
    def check_approval(state: OverallState):
        """Route based on approval status"""
        if state.get("approval_status") == "approved":
            return END
        else:
            return "brainstorm"  # Loop back for revision
    
    builder.add_conditional_edges("approval", check_approval)
    
    # Compile and return - checkpointer handled automatically by LangGraph API
    return builder.compile()


# ========== Main Execution ==========

async def main():
    """Main execution function"""
    
    # Initialize subgraphs
    subgraphs = initialize_subgraphs()
    
    # Build the graph
    graph = build_main_graph(subgraphs)
    
    # Example investigation query
    user_query = "What are our top customer pain points based on recent feedback?"
    
    # Initialize state
    initial_state = {
        "user_query": [user_query],
        "messages": [HumanMessage(content=user_query)],
        "investigation_plan": [],
        "final_report": [],
        "selected_agents": [],
        "agent_summaries": [],
        "agent_call_history": [],
        "investigation_complete": False,
        "approval_status": None,
        "user_feedback": None,
        "context": {}
    }
    
    # Configuration with thread ID for persistence and LangSmith tracing
    config = {
        "configurable": {
            "thread_id": "investigation_001"
        },
        "run_name": "ProductOracle_Main_Investigation",
        "tags": ["product-oracle", "investigation", "main-execution"],
        "metadata": {
            "project": "product-oracle-v2",
            "query": user_query,
            "execution_type": "main"
        },
        "recursion_limit": 50  # Prevent infinite loops
    }
    
    # Run the investigation
    print(f"Starting investigation: {user_query}")
    print("-" * 50)
    
    try:
        # Execute the graph
        result = await graph.ainvoke(initial_state, config=config)
        
        # Extract and display results
        if result.get("final_report"):
            print("\n=== Investigation Complete ===")
            print(result["final_report"][0])
        else:
            print("\n=== Investigation Failed ===")
            print("No report was generated.")
            
        # Show investigation summary
        print("\n=== Investigation Summary ===")
        print(f"Approval Status: {result.get('approval_status', 'Unknown')}")
        print(f"Agents Used: {', '.join(result.get('selected_agents', []))}")
        print(f"Investigation Complete: {result.get('investigation_complete', False)}")
        
    except Exception as e:
        print(f"\n=== Error During Investigation ===")
        print(f"Error: {str(e)}")
        raise


# ========== Utility Functions ==========

async def run_investigation(query: str):
    """
    Run a single investigation.
    
    Args:
        query: The investigation query
        
    Returns:
        str: The final report or None if failed
    """
    
    # Initialize subgraphs
    subgraphs = initialize_subgraphs()
    
    # Build graph
    graph = build_main_graph(subgraphs)
    
    initial_state = {
        "user_query": [query],
        "messages": [HumanMessage(content=query)],
        "investigation_plan": [],
        "final_report": [],
        "selected_agents": [],
        "agent_summaries": [],
        "agent_call_history": [],
        "investigation_complete": False,
        "approval_status": None,
        "user_feedback": None,
        "context": {}
    }
    
    config = {
        "configurable": {"thread_id": f"inv_{hash(query)}"},
        "run_name": f"ProductOracle_SingleInvestigation",
        "tags": ["product-oracle", "investigation", "single-run"],
        "metadata": {
            "project": "product-oracle-v2",
            "query": query,
            "execution_type": "single_investigation"
        }
    }
    
    result = await graph.ainvoke(initial_state, config=config)
    return result["final_report"][0] if result.get("final_report") else None


async def stream_investigation(query: str):
    """
    Run investigation with streaming updates.
    
    Args:
        query: The investigation query
        
    Returns:
        str: The final report or None if failed
    """
    
    # Initialize subgraphs
    subgraphs = initialize_subgraphs()
    
    # Build graph
    graph = build_main_graph(subgraphs)
    
    initial_state = {
        "user_query": [query],
        "messages": [HumanMessage(content=query)],
        "investigation_plan": [],
        "final_report": [],
        "selected_agents": [],
        "agent_summaries": [],
        "agent_call_history": [],
        "investigation_complete": False,
        "approval_status": None,
        "user_feedback": None,
        "context": {}
    }
    
    config = {
        "configurable": {"thread_id": "stream_001"},
        "run_name": f"ProductOracle_StreamInvestigation",
        "tags": ["product-oracle", "investigation", "streaming"],
        "metadata": {
            "project": "product-oracle-v2",
            "query": query,
            "execution_type": "streaming_investigation"
        }
    }
    
    # Stream events as they happen
    async for event in graph.astream(initial_state, config=config):
        for node, data in event.items():
            print(f"[{node}]: Processing...")
            if node == "approval" and data.get("approval_status"):
                print(f"  Status: {data['approval_status']}")
    
    # Get final state
    final_state = await graph.aget_state(config)
    return final_state.values.get("final_report")


async def resume_investigation(thread_id: str, user_input: str):
    """
    Resume an interrupted investigation with user input.
    
    Args:
        thread_id: The thread ID to resume
        user_input: The user input to provide
        
    Returns:
        dict: The result state
    """
    
    # Initialize subgraphs
    subgraphs = initialize_subgraphs()
    
    # Build graph
    graph = build_main_graph(subgraphs)
    
    config = {"configurable": {"thread_id": thread_id}}
    
    # Resume with Command
    from langgraph.types import Command
    result = await graph.ainvoke(
        Command(resume={"user_input": user_input}),
        config=config
    )
    
    return result


# ========== Module-level Graph for LangGraph Server ==========

# Create module-level graph for LangGraph server
subgraphs = initialize_subgraphs()
main_graph = build_main_graph(subgraphs)


if __name__ == "__main__":
    # Run the main function
    asyncio.run(main())
