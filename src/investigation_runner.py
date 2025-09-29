"""
Investigation Runner for Product Oracle v2
Manages LangGraph execution with async/sync bridge for Slack integration.
"""

import asyncio
import uuid
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timezone
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.types import Command

# Import Product Oracle components
from src.main import build_main_graph, initialize_subgraphs, PRODUCT_CONTEXT_SUMMARY, PRODUCT_MANAGER_CONTEXT_SUMMARY
from src.slack_formatters import (
    format_interrupt_message,
    format_progress_update,
    format_final_report,
    format_agent_update
)

logger = logging.getLogger(__name__)


class InvestigationRunner:
    """
    Manages the execution of Product Oracle investigations through Slack.
    Handles the async/sync bridge between Slack and LangGraph.
    """
    
    def __init__(self, thread_manager):
        """
        Initialize the investigation runner.
        
        Args:
            thread_manager: ThreadManager instance for tracking active investigations
        """
        self.thread_manager = thread_manager
        self.subgraphs = None
        self.graph = None
        self._initialize_graph()
    
    def _initialize_graph(self):
        """Initialize the LangGraph components"""
        try:
            self.subgraphs = initialize_subgraphs()
            self.graph = build_main_graph(self.subgraphs)
            logger.info("Successfully initialized LangGraph components")
        except Exception as e:
            logger.error(f"Failed to initialize graph: {str(e)}")
            raise
    
    def _create_initial_state(self, query: str) -> Dict[str, Any]:
        """
        Create initial state matching Product Oracle's OverallState.
        
        Args:
            query: The user's investigation query
            
        Returns:
            Dictionary with initial state for the graph
        """
        current_datetime = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        
        return {
            "user_query": query,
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
            "date": current_datetime,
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
            "tool_call_appendix": []
        }
    
    async def run_investigation(self, thread_ts: str, channel: str, query: str, say):
        """
        Run a complete investigation with interrupt handling.
        
        Args:
            thread_ts: Slack thread timestamp
            channel: Slack channel ID
            query: User's investigation query
            say: Slack say function for posting messages
        """
        # Create unique LangGraph thread ID
        lg_thread_id = f"slack_{thread_ts}_{uuid.uuid4()}"
        
        # Initialize state and config
        state = self._create_initial_state(query)
        config = {
            "configurable": {"thread_id": lg_thread_id},
            "recursion_limit": 100,
            "tags": ["slack-bot", "investigation"],
            "metadata": {
                "slack_thread": thread_ts,
                "slack_channel": channel,
                "query": query
            }
        }
        
        try:
            # Track this investigation
            self.thread_manager.start_investigation(thread_ts)
            
            logger.info(f"Starting investigation for thread {thread_ts} with query: {query}")
            
            # Post initial status
            await say(
                thread_ts=thread_ts,
                text="🚀 Investigation started. Analyzing your query..."
            )
            
            # Run investigation loop with interrupt handling
            investigation_complete = False
            while not investigation_complete:
                try:
                    # Execute graph (run in thread pool to avoid blocking)
                    result = await asyncio.get_event_loop().run_in_executor(
                        None,
                        self._sync_invoke,
                        state,
                        config
                    )
                    
                    # Check for interrupts
                    if "__interrupt__" in result and result["__interrupt__"]:
                        interrupt_data = result["__interrupt__"][0]
                        logger.info(f"Interrupt detected for thread {thread_ts}")
                        
                        # Handle the interrupt
                        await self._handle_interrupt(
                            thread_ts, channel, interrupt_data, say
                        )
                        
                        # Wait for user response
                        user_response = await self.thread_manager.wait_for_input(thread_ts)
                        logger.info(f"Received user response for thread {thread_ts}: {user_response}")
                        
                        # Resume with user input
                        state = Command(resume=user_response)
                    else:
                        # Check if investigation is actually complete
                        if result.get("investigation_complete") or result.get("final_report"):
                            investigation_complete = True
                            logger.info(f"Investigation complete for thread {thread_ts}")
                        else:
                            # Check for specific completion indicators
                            if result.get("approval_status") == "approved":
                                investigation_complete = True
                                logger.info(f"Investigation approved and complete for thread {thread_ts}")
                            else:
                                # Continue with the current state
                                state = result
                                
                        # If complete, post the final report
                        if investigation_complete:
                            await self._post_final_report(thread_ts, channel, result, say)
                        
                except Exception as e:
                    logger.error(f"Error during graph execution: {str(e)}")
                    raise
            
        except asyncio.TimeoutError:
            logger.error(f"Investigation timeout for thread {thread_ts}")
            await say(
                thread_ts=thread_ts,
                text="⏱️ Investigation timed out. Please try again with a simpler query."
            )
        except Exception as e:
            logger.error(f"Investigation failed for thread {thread_ts}: {str(e)}")
            await say(
                thread_ts=thread_ts,
                text=f"❌ Investigation encountered an error: {str(e)}"
            )
        finally:
            # Clean up
            self.thread_manager.complete_investigation(thread_ts)
            logger.info(f"Cleaned up investigation for thread {thread_ts}")
    
    def _sync_invoke(self, state, config):
        """
        Synchronous wrapper for graph invocation.
        Required because LangGraph's invoke is synchronous.
        """
        return self.graph.invoke(state, config)
    
    async def _handle_interrupt(self, thread_ts: str, channel: str, interrupt_data, say):
        """
        Handle interrupt by posting to Slack and marking thread as waiting.
        
        Args:
            thread_ts: Slack thread timestamp
            channel: Slack channel ID
            interrupt_data: Interrupt information from LangGraph
            say: Slack say function
        """
        # Format interrupt message based on type
        blocks = format_interrupt_message(interrupt_data)
        
        # Post to thread
        await say(
            thread_ts=thread_ts,
            blocks=blocks,
            text="Input needed for investigation"
        )
        
        # Mark thread as waiting for input
        self.thread_manager.mark_waiting_for_input(thread_ts)
        
        logger.info(f"Posted interrupt message to thread {thread_ts}")
    
    async def _post_progress_update(self, thread_ts: str, agent_name: str, status: str, say):
        """
        Post a progress update when an agent completes.
        
        Args:
            thread_ts: Slack thread timestamp
            agent_name: Name of the agent that completed
            status: Status message
            say: Slack say function
        """
        blocks = format_agent_update(agent_name, status)
        
        await say(
            thread_ts=thread_ts,
            blocks=blocks,
            text=f"Agent {agent_name} update"
        )
    
    async def _post_final_report(self, thread_ts: str, channel: str, result: Dict[str, Any], say):
        """
        Format and post the final investigation report.
        
        Args:
            thread_ts: Slack thread timestamp
            channel: Slack channel ID
            result: Final result from the graph
            say: Slack say function
        """
        logger.info(f"Posting final report for thread {thread_ts}")
        
        # Format the report
        blocks = format_final_report(result)
        
        # Post to thread
        await say(
            thread_ts=thread_ts,
            blocks=blocks,
            text="Investigation Complete"
        )
        
        # Post completion notification
        await say(
            thread_ts=thread_ts,
            text="✅ Investigation complete! The report above contains all findings and recommendations."
        )
