"""
main.py - Product Oracle v2 Main Orchestration
Using Shared State Schemas pattern where subgraphs are added directly as nodes.
"""

import asyncio
import os
from typing import TypedDict, Annotated, List, Dict, Optional
from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

# LangGraph imports
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

# LangChain imports
from langchain_core.messages import AnyMessage, HumanMessage, AIMessage

# LLM Factory - environment-aware LLM initialization
from src.llm_factory import create_llm

# Memory management
from langmem.short_term import RunningSummary

# State schemas - Now using unified OverallState
from src.state_schemas import OverallState

# Import subgraph builders
from src.subgraphs.brainstorm import build_brainstorm_subgraph
from src.subgraphs.supervisor import build_supervisor_subgraph
from src.subgraphs.report import build_report_subgraph
from src.subgraphs.approval import build_approval_subgraph

# Load environment variables
load_dotenv()

# Configure LangSmith tracing (optional)
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_PROJECT"] = "product-oracle-v2"


# ========== Resource Loading Utilities ==========

def load_resource_files():
    """
    Load the content from resource files for product context.
    
    Returns:
        tuple: (product_context_content, product_manager_context_content)
    """
    resources_dir = Path(__file__).parent.parent / "resources"
    
    # Load product context summary (txt file)
    product_context_file = resources_dir / "product_context_summary.txt"
    product_context_content = None
    if product_context_file.exists():
        try:
            with open(product_context_file, 'r', encoding='utf-8') as f:
                product_context_content = f.read()
            print(f"Loaded product context: {len(product_context_content)} characters")
        except Exception as e:
            print(f"Error loading product_context_summary.txt: {e}")
            product_context_content = None
    else:
        print(f"Warning: {product_context_file} not found")
    
    # Load product manager context summary (csv file as raw text)
    pm_context_file = resources_dir / "product_manager_context_summary.csv"
    pm_context_content = None
    if pm_context_file.exists():
        try:
            with open(pm_context_file, 'r', encoding='utf-8') as f:
                pm_context_content = f.read()
            print(f"Loaded PM context: {len(pm_context_content)} characters")
        except Exception as e:
            print(f"Error loading product_manager_context_summary.csv: {e}")
            pm_context_content = None
    else:
        print(f"Warning: {pm_context_file} not found")
    
    return product_context_content, pm_context_content


# Load resource files once at module level
PRODUCT_CONTEXT_SUMMARY, PRODUCT_MANAGER_CONTEXT_SUMMARY = load_resource_files()


# ========== Shared Resources ==========

# Initialize LLM using environment-aware factory
# This will automatically use:
# - Anthropic API directly when running locally (with ANTHROPIC_API_KEY)
# - AWS Bedrock when deployed in AWS (with DEPLOYMENT_ENV=aws or AWS_REGION set)
llm = create_llm(temperature=0.1)  # Model name is auto-detected based on environment

# Note: Checkpointer not needed when using LangGraph API - persistence is handled automatically


# ========== Subgraph Initialization ==========


def initialize_subgraphs():
    """
    Initialize all subgraphs with proper configuration.
    
    All subgraphs now use the unified OverallState schema.

    Returns:
        dict: Dictionary of initialized subgraphs
    """

    # Core subgraphs - checkpointer handled automatically by LangGraph API
    brainstorm_subgraph = build_brainstorm_subgraph(llm=llm)
    supervisor_subgraph = build_supervisor_subgraph(llm=llm)
    report_subgraph = build_report_subgraph(llm=llm)
    approval_subgraph = build_approval_subgraph(llm=llm)

    return {
        "brainstorm": brainstorm_subgraph,
        "supervisor": supervisor_subgraph,
        "report": report_subgraph,
        "approval": approval_subgraph,
    }


# If agents need async initialization (for MCP tools)
async def initialize_agents():
    """
    Initialize individual agents asynchronously.

    Note: The actual agent building functions will be imported from
    their respective modules once they are implemented with MCP integration.

    Returns:
        dict: Dictionary of initialized agents
    """

    # TODO: These imports will work once the agent implementations are complete
    # For now, agents are initialized within the supervisor subgraph
    # When MCP servers are implemented, uncomment and update these imports:

    # from src.agents.hubspot_agent import build_hubspot_agent
    # from src.agents.slack_agent import build_slack_agent
    # from src.agents.jira_agent import build_jira_agent
    # from src.agents.pendo_agent import build_pendo_agent

    # hubspot_agent = await build_hubspot_agent(llm=llm)
    # slack_agent = await build_slack_agent(llm=llm)
    # jira_agent = await build_jira_agent(llm=llm)
    # pendo_agent = await build_pendo_agent(llm=llm)

    # return {
    #     "hubspot": hubspot_agent,
    #     "slack": slack_agent,
    #     "jira": jira_agent,
    #     "pendo": pendo_agent
    # }

    # Temporary return until MCP implementation is complete
    return {"hubspot": None, "slack": None, "jira": None, "pendo": None}


# ========== State Initialization Node ==========

def initialize_resources(state: OverallState) -> dict:
    """
    Entry node that ensures resources are loaded into state.
    This solves the issue where the module-level graph doesn't have resources
    when invoked by LangGraph Server.
    
    Args:
        state: The current state
    
    Returns:
        dict: State updates with resources if they were missing
    """
    updates = {}
    
    # Defensive check for user_query - extract from messages if missing
    if not state.get('user_query'):
        if state.get('messages') and len(state['messages']) > 0:
            # Extract from first human message
            first_msg = state['messages'][0]
            if hasattr(first_msg, 'content'):
                updates['user_query'] = first_msg.content
                print("[Initialize] Extracted user_query from messages")
        else:
            # Fallback to empty string
            updates['user_query'] = ""
            print("[Initialize] Set empty user_query as fallback")
    
    # Initialize current date/time if missing
    if not state.get('date'):
        current_datetime = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        updates['date'] = current_datetime
        print(f"[Initialize] Set current date/time to: {current_datetime}")
    
    # Check and add product context if missing
    if not state.get('product_context_summary'):
        if PRODUCT_CONTEXT_SUMMARY:
            updates['product_context_summary'] = PRODUCT_CONTEXT_SUMMARY
            print("[Initialize] Added product context to state")
    
    # Check and add PM context if missing
    if not state.get('product_manager_context_summary'):
        if PRODUCT_MANAGER_CONTEXT_SUMMARY:
            updates['product_manager_context_summary'] = PRODUCT_MANAGER_CONTEXT_SUMMARY
            print("[Initialize] Added PM context to state")
    
    # Add context message to messages if both contexts are available and not already present
    if PRODUCT_CONTEXT_SUMMARY and PRODUCT_MANAGER_CONTEXT_SUMMARY:
        messages = state.get('messages', [])
        
        # Check if context message already exists
        context_message_exists = any(
            isinstance(msg, AIMessage) and "Product Oracle" in msg.content 
            for msg in messages
        )
        
        if not context_message_exists:
            context_message = AIMessage(content=f"I am the Product Oracle, an AI multi-agent orchestrator that serves the CrossnoKaye company and helps to search and find relevant information across different data sources.\n\n## PRODUCT ORACLE SYSTEM OVERVIEW\n\n**Core Architecture**: Uses LangGraph's Supervisor Pattern for sequential agent execution, enabling agents to build upon each other's findings for superior cross-data intelligence. This architectural choice prioritizes investigation quality over speed.\n\n**4-Phase Workflow**: Brainstorm → Supervisor → Report → Approval with human-in-the-loop control\n\n**Key Strengths**: Cross-data correlation, sequential intelligence building, human-controlled workflow, structured actionable insights\n\n**Technical Constraints**: Read-only access, 10 tool calls per agent, memory management via LangMem compressionPlease use it as you go throughout your investigation:\n\nBelow is critical context on CrossnoKaye's core product, ATLAS, as well as a product vertical breakdown of the product managers at CrossnoKaye. Use this information wisely to help inform you investigation: {PRODUCT_CONTEXT_SUMMARY}\n\n{PRODUCT_MANAGER_CONTEXT_SUMMARY}")
            
            # Add the context message to updates
            if 'messages' not in updates:
                updates['messages'] = [context_message]
            else:
                updates['messages'].append(context_message)
            
            print("[Initialize] Added context message to messages")
    
    # Check and add data sources if missing
    if not state.get('data_sources'):
        updates['data_sources'] = ["hubspot", "slack", "jira", "pendo"]
        print("[Initialize] Added default data sources to state")
    
    # Ensure other critical fields have defaults
    if not state.get('messages'):
        updates['messages'] = []
    
    if not state.get('context'):
        updates['context'] = {}
    
    if updates:
        print(f"[Initialize] State initialization complete. Updated fields: {list(updates.keys())}")
    else:
        print("[Initialize] State already properly initialized")
    
    return updates


# ========== Main Graph Construction (Shared State Pattern) ==========


def build_main_graph(subgraphs: dict):
    """
    Build the main orchestration graph with all subgraphs and approval loop.
    
    Using Shared State Schemas pattern: subgraphs are added directly as nodes,
    without wrapper functions for state transformation.

    Args:
        subgraphs: Dictionary of initialized subgraphs

    Returns:
        Compiled StateGraph ready for execution
    """

    # Initialize graph with OverallState schema
    builder = StateGraph(OverallState)

    # ===== Add initialization node as entry point =====
    builder.add_node("initialize", initialize_resources)
    
    # ===== Add subgraphs DIRECTLY as nodes (no wrappers!) =====
    builder.add_node("brainstorm", subgraphs["brainstorm"])
    builder.add_node("supervisor", subgraphs["supervisor"])
    builder.add_node("report", subgraphs["report"])
    builder.add_node("approval", subgraphs["approval"])

    # Define main workflow edges - START with initialization
    builder.add_edge(START, "initialize")
    builder.add_edge("initialize", "brainstorm")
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

    # Initialize state - Updated for unified OverallState schema
    initial_state = {
        "user_query": user_query,  # Now a string, not a list
        "messages": [HumanMessage(content=user_query)],
        "investigation_objective": None, 
        "investigation_tasks": None,
        "final_report": None,  # Optional field, can be None initially
        "selected_agents": [],
        "investigation_complete": False,
        "approval_status": None,
        "user_feedback": None,
        "context": {},
        # Initialize optional fields
        "context_questions": None,
        # Load actual content from resource files
        "date": None,
        "product_context_summary": PRODUCT_CONTEXT_SUMMARY,
        "product_manager_context_summary": PRODUCT_MANAGER_CONTEXT_SUMMARY,
        "data_sources": ["hubspot", "slack", "jira", "pendo"],
        "revision_feedback": None,
        "revision_count": 0,
        "intro": None,
        "agent_insights": None,
        "recommendations": None,
        "approval_history": None,
        "structured_response": None,
        "remaining_steps": None,
    }

    # Configuration with thread ID for persistence and LangSmith tracing
    config = {
        "configurable": {"thread_id": "investigation_001"},
        "run_name": "ProductOracle_Main_Investigation",
        "tags": ["product-oracle", "investigation", "main-execution"],
        "metadata": {
            "project": "product-oracle-v2",
            "query": user_query,
            "execution_type": "main",
        },
        "recursion_limit": 100,  # Prevent infinite loops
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
            # Handle final_report which might be a list
            if isinstance(result["final_report"], list) and result["final_report"]:
                print(result["final_report"][0])
            else:
                print(result["final_report"])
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


async def run_investigation(
    query: str, 
    execution_context: str = "interactive",
    checkpoint_id: Optional[str] = None,
    slack_context: Optional[Dict] = None,
    progress_callback: Optional[callable] = None
):
    """
    Run a single investigation with proper interrupt handling.

    Args:
        query: The investigation query
        execution_context: The execution context ('slack', 'interactive', 'api')
        checkpoint_id: Optional checkpoint ID for resumable investigations
        slack_context: Optional Slack context (channel_id, thread_ts, user_id)
        progress_callback: Optional callback for progress updates

    Returns:
        Union[str, dict]: The final report string OR interrupt data dict if paused
    """

    # Initialize subgraphs
    subgraphs = initialize_subgraphs()

    # Build graph
    graph = build_main_graph(subgraphs)

    # DON'T skip human approval in interactive mode - we want interrupts!
    # Only skip in API mode (not Slack, since we handle interrupts there)
    skip_human_approval = execution_context == 'api'

    initial_state = {
        "user_query": query,  # String, not list
        "messages": [HumanMessage(content=query)],
        "investigation_objective": None, 
        "investigation_tasks": None,
        "final_report": None,
        "selected_agents": [],
        "investigation_complete": False,
        "approval_status": None,
        "user_feedback": None,
        "context": {},
        # Initialize optional fields
        "context_questions": None,
        # Load actual content from resource files
        "product_context_summary": PRODUCT_CONTEXT_SUMMARY,
        "product_manager_context_summary": PRODUCT_MANAGER_CONTEXT_SUMMARY,
        "data_sources": ["hubspot", "slack", "jira", "pendo"],
        "revision_feedback": None,
        "revision_count": 0,
        "intro": None,
        "agent_insights": None,
        "recommendations": None,
        "approval_history": None,
        "structured_response": None,
        "remaining_steps": None,
        # Execution context fields
        "execution_context": execution_context,
        "slack_context": slack_context,
        "skip_human_approval": skip_human_approval,
        "progress_callback": progress_callback,
    }

    # Use checkpoint_id if provided, otherwise generate one
    thread_id = checkpoint_id or f"inv_{hash(query)}"
    
    config = {
        "configurable": {"thread_id": thread_id},
        "run_name": f"ProductOracle_SingleInvestigation",
        "tags": ["product-oracle", "investigation", "single-run", execution_context],
        "metadata": {
            "project": "product-oracle-v2",
            "query": query,
            "execution_type": "single_investigation",
            "execution_context": execution_context,
        },
        "recursion_limit": 100,
    }

    print(f"[Main] Starting investigation with execution_context: {execution_context}")
    
    try:
        result = await graph.ainvoke(initial_state, config=config)
        
        # Check if the graph was interrupted (pending input)
        # This happens when we hit an interrupt() call in brainstorm or approval
        state = await graph.aget_state(config)
        
        if state.next:  # If there are pending nodes, we're interrupted
            print(f"[Main] Investigation interrupted, waiting for input at: {state.next}")
            
            # Determine what we're waiting for based on the next node
            waiting_for = "user_input"
            context_data = {}
            
            if "human_feedback_1" in state.next:
                waiting_for = "context_clarification"
                context_data = {
                    "questions": result.get("context_questions", []),
                    "message": "Please provide additional context to proceed with the investigation."
                }
            elif "human_feedback_2" in state.next:
                waiting_for = "plan_approval"
                context_data = {
                    "plan": f"Objective: {result.get('investigation_objective', 'N/A')}\n\nTasks:\n" + 
                           "\n".join([f"- {t.get('description', '')}" for t in result.get('investigation_tasks', [])])
                }
            elif "approval" in state.next or "human_feedback_collection" in state.next:
                waiting_for = "report_approval"
                context_data = {
                    "message": "Investigation complete. Please review and approve the findings."
                }
            
            # Return interrupt data instead of result
            return {
                "interrupt": True,
                "checkpoint_id": thread_id,
                "state": result,
                "waiting_for": waiting_for,
                "context": context_data,
                "next_nodes": list(state.next) if state.next else []
            }
        
        # Investigation completed without interrupts
        if result.get("final_report"):
            if isinstance(result["final_report"], list) and result["final_report"]:
                return result["final_report"][0]
            else:
                return result["final_report"]
        return None
        
    except Exception as e:
        print(f"[Main] Error during investigation: {str(e)}")
        # Check if this is an interrupt exception
        if "interrupt" in str(e).lower():
            # The graph was interrupted, get the current state
            state = await graph.aget_state(config)
            current_values = state.values
            
            # Return interrupt data
            return {
                "interrupt": True,
                "checkpoint_id": thread_id,
                "state": current_values,
                "waiting_for": "user_input",
                "context": {
                    "message": "Investigation paused for your input."
                },
                "error": str(e)
            }
        raise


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
        "user_query": query,  # String, not list
        "messages": [HumanMessage(content=query)],
        "investigation_objective": None, 
        "investigation_tasks": None,
        "final_report": None,
        "selected_agents": [],
        "investigation_complete": False,
        "approval_status": None,
        "user_feedback": None,
        "context": {},
        # Initialize optional fields
        "context_questions": None,
        # Load actual content from resource files
        "product_context_summary": PRODUCT_CONTEXT_SUMMARY,
        "product_manager_context_summary": PRODUCT_MANAGER_CONTEXT_SUMMARY,
        "data_sources": ["hubspot", "slack", "jira", "pendo"],
        "revision_feedback": None,
        "revision_count": 0,
        "intro": None,
        "agent_insights": None,
        "recommendations": None,
        "approval_history": None,
        "structured_response": None,
        "remaining_steps": None,
    }

    config = {
        "configurable": {"thread_id": "stream_001"},
        "run_name": f"ProductOracle_StreamInvestigation",
        "tags": ["product-oracle", "investigation", "streaming"],
        "metadata": {
            "project": "product-oracle-v2",
            "query": query,
            "execution_type": "streaming_investigation",
        },
        "recursion_limit": 100,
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

    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 100}

    # Resume with Command
    from langgraph.types import Command

    result = await graph.ainvoke(
        Command(resume={"user_input": user_input}), config=config
    )

    return result


# ========== Module-level Graph for LangGraph Server ==========

# Create module-level graph for LangGraph server
subgraphs = initialize_subgraphs()
main_graph = build_main_graph(subgraphs)


if __name__ == "__main__":
    # Run the main function
    asyncio.run(main())
