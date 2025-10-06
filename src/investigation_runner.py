"""
Investigation Runner for Product Oracle v2
Manages LangGraph execution with async/sync bridge for Slack integration.
"""

import asyncio
import uuid
import logging
import tempfile
import os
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
    format_final_report_with_file_upload,
    format_agent_update
)
from src.utils.debug_logger import DebugLogger

logger = logging.getLogger(__name__)


# ========== Global Message Capture Functions ==========

def _clean_message_content(content) -> str:
    """
    Clean message content to extract only the summary text.
    Reuses the same logic as supervisor.py for consistency.
    
    Removes:
    - Markdown headers (##)
    - JSON code blocks
    - Tool call metadata
    
    Args:
        content: Raw message content (string, list, or other)
        
    Returns:
        Cleaned summary text
    """
    import re
    
    # Handle None or empty content
    if not content:
        return ""
    
    # Convert list to string
    if isinstance(content, list):
        text_parts = []
        for item in content:
            if isinstance(item, dict):
                text_parts.append(item.get('text', item.get('content', str(item))))
            else:
                text_parts.append(str(item))
        content = ' '.join(text_parts)
    
    # Convert to string if not already
    if not isinstance(content, str):
        content = str(content)
    
    # Remove tool call metadata patterns
    content = re.sub(r",\s*['\"]name['\"]\s*:\s*['\"][^'\"]+['\"]\s*,\s*['\"]type['\"]\s*:\s*['\"]tool_use['\"][\s\}]*", '', content)
    content = re.sub(r'\[TOOL_USE:\s*[^\]]+\]', '', content)
    content = re.sub(r'Tool Calls?:\s*[\s\S]*?(?=\n\n|\Z)', '', content)
    
    # Split by markdown headers and take first part
    parts = content.split('##')
    summary = parts[0].strip()
    
    # Remove markdown code blocks
    summary = re.sub(r'```[a-z]*\n.*?\n```', '', summary, flags=re.DOTALL)
    summary = re.sub(r'```.*?```', '', summary, flags=re.DOTALL)
    
    # Remove JSON blocks
    summary = re.sub(r'\{[^}]*\}', '', summary, flags=re.DOTALL)
    
    # Clean up extra whitespace
    summary = ' '.join(summary.split())
    
    return summary.strip()


def _get_message_agent(msg) -> Optional[str]:
    """Extract agent name from a message."""
    # Check name field first
    if hasattr(msg, 'name') and msg.name:
        return msg.name
    
    # Check additional_kwargs
    if hasattr(msg, 'additional_kwargs'):
        agent = msg.additional_kwargs.get('agent')
        if agent:
            return agent
    
    # Check response_metadata
    if hasattr(msg, 'response_metadata'):
        agent = msg.response_metadata.get('agent')
        if agent:
            return agent
    
    return None


def _should_include_message(msg, approval_index: int, msg_index: int) -> bool:
    """
    Determine if a message should be included in transparency history.
    
    Include messages that:
    1. Occur AFTER "Investigation plan approved" message
    2. Are NOT ToolMessage types
    3. Have agent name of "supervisor" OR no agent specified (None)
    """
    from langchain_core.messages import ToolMessage
    
    # Must be after approval message
    if msg_index <= approval_index:
        return False
    
    # Exclude ToolMessages
    if isinstance(msg, ToolMessage):
        return False
    
    # Get agent name
    agent = _get_message_agent(msg)
    
    # Include if agent is "supervisor" or None (catches Report messages!)
    if agent is None or agent == "supervisor":
        return True
    
    return False


def _capture_transparency_messages(result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Capture ALL qualifying messages from the investigation for transparency.
    
    This runs at the global level (not just in Supervisor) to catch messages
    from all subgraphs including Report.
    
    Args:
        result: Current accumulated state with messages
        
    Returns:
        Updated result with captured messages in supervisor_decision_history
    """
    from langchain_core.messages import AIMessage
    
    messages = result.get('messages', [])
    history = result.get('supervisor_decision_history', [])
    if history is None:
        history = []
    
    # Find the "Investigation plan approved" message index
    approval_index = -1
    for i, msg in enumerate(messages):
        if isinstance(msg, AIMessage) and "Investigation plan approved" in msg.content:
            approval_index = i
            break
    
    # If no approval message found, nothing to capture
    if approval_index < 0:
        return result
    
    # Track existing content to avoid duplicates
    existing_content = {entry['content'] for entry in history}
    new_entries = []
    
    logger.info(f"[GLOBAL CAPTURE] Scanning {len(messages)} messages, approval at index {approval_index}")
    
    for i, msg in enumerate(messages):
        should_include = _should_include_message(msg, approval_index, i)
        agent = _get_message_agent(msg)
        
        logger.debug(f"[GLOBAL CAPTURE] Message {i}: type={type(msg).__name__}, agent={agent}, should_include={should_include}")
        
        if should_include:
            if hasattr(msg, 'content') and msg.content:
                cleaned_content = _clean_message_content(msg.content)
                
                # Only add if meaningful and not duplicate
                if cleaned_content and len(cleaned_content) > 10 and cleaned_content not in existing_content:
                    decision_entry = {
                        'content': cleaned_content,
                        'timestamp': datetime.now(timezone.utc).isoformat()
                    }
                    new_entries.append(decision_entry)
                    existing_content.add(cleaned_content)
                    logger.info(f"[GLOBAL CAPTURE] ✓ Captured message {i}: {cleaned_content[:80]}...")
    
    # Add new entries to history
    if new_entries:
        history.extend(new_entries)
        result['supervisor_decision_history'] = history
        result['status_update_needed'] = True
        
        logger.info(f"[GLOBAL CAPTURE] Added {len(new_entries)} new transparency messages. Total: {len(history)}")
    
    return result


class InvestigationRunner:
    """
    Manages the execution of Product Oracle investigations through Slack.
    Uses native async execution with LangGraph for optimal interrupt/resume support.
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
        
        DebugLogger.log_separator(f"NEW INVESTIGATION: {thread_ts[:10]}...")
        DebugLogger.log("INVESTIGATION", thread_ts, "🚀 STARTING NEW INVESTIGATION", {
            "query": query,
            "channel": channel,
            "lg_thread_id": lg_thread_id
        }, lg_thread_id)
        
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
            DebugLogger.log("INVESTIGATION", thread_ts, "Investigation registered with thread manager", lg_thread_id=lg_thread_id)
            
            logger.info(f"Starting investigation for thread {thread_ts} with query: {query}")
            
            # Post initial status
            await say(
                thread_ts=thread_ts,
                text="🚀 Investigation started. Analyzing your query..."
            )
            
            # Run investigation loop with streaming for real-time updates
            investigation_complete = False
            iteration_count = 0
            
            # Get app_client once for status updates
            app_client = getattr(say, 'client', None) or getattr(say, '_client', None)
            if app_client is None:
                import inspect
                if hasattr(say, '__self__') and hasattr(say.__self__, 'client'):
                    app_client = say.__self__.client
                elif hasattr(say, 'im_self') and hasattr(say.im_self, 'client'):
                    app_client = say.im_self.client
            
            while not investigation_complete:
                try:
                    iteration_count += 1
                    DebugLogger.log("INVESTIGATION", thread_ts, f"📊 GRAPH EXECUTION - Iteration {iteration_count}", 
                                  {"state_type": type(state).__name__}, lg_thread_id)
                    
                    # Execute graph with streaming for real-time updates
                    DebugLogger.log("INVESTIGATION", thread_ts, "Starting graph stream (async)...", lg_thread_id=lg_thread_id)
                    
                    # Use streaming with custom events for real-time updates
                    result = None
                    async for chunk in self.graph.astream(
                        state, 
                        config,
                        stream_mode=["updates", "custom"],  # Listen to both state updates AND custom events
                        subgraphs=True                      # Include subgraph (supervisor) updates
                    ):
                        # Debug: Log the chunk structure to understand the format
                        logger.info(f"DEBUG: Received chunk type: {type(chunk)}, length: {len(chunk) if isinstance(chunk, tuple) else 'N/A'}")
                        logger.info(f"DEBUG: Chunk content: {chunk}")
                        
                        # When using both subgraphs=True and multiple stream modes,
                        # the format can vary. Let's handle it safely.
                        try:
                            # Try the documented format: (namespace, (stream_mode, data))
                            if len(chunk) == 2:
                                namespace, stream_data = chunk
                                if isinstance(stream_data, tuple) and len(stream_data) == 2:
                                    stream_mode, data = stream_data
                                else:
                                    # stream_data is not a tuple, treat it as data directly
                                    stream_mode = "unknown"
                                    data = stream_data
                                    logger.warning(f"Unexpected stream_data format: {type(stream_data)}")
                            elif len(chunk) == 3:
                                # Alternative format: (namespace, stream_mode, data)
                                namespace, stream_mode, data = chunk
                            else:
                                logger.error(f"Unexpected chunk format with {len(chunk)} elements")
                                continue
                        except Exception as unpack_error:
                            logger.error(f"Error unpacking chunk: {unpack_error}, chunk: {chunk}")
                            continue
                        
                        if stream_mode == "custom":
                            # Custom event from hook - process immediately for real-time updates!
                            logger.info(f"Received custom stream event: {data.get('type')}")
                            
                            if data.get('type') == 'supervisor_decision':
                                # Accumulate decision in result
                                if result is None:
                                    result = dict(state) if isinstance(state, dict) else {}
                                
                                # Update with custom event data
                                result['supervisor_decision_history'] = data.get('supervisor_decision_history', [])
                                result['investigation_tasks'] = data.get('investigation_tasks')
                                result['investigation_objective'] = data.get('investigation_objective')
                                # DON'T overwrite status_tracker_ts if it already exists
                                # Only set it if it's in the data AND we don't have one yet
                                if 'status_tracker_ts' in data and not result.get('status_tracker_ts'):
                                    result['status_tracker_ts'] = data['status_tracker_ts']
                                
                                # Update status tracker immediately with real-time data!
                                try:
                                    await self._update_status_tracker(
                                        thread_ts=thread_ts,
                                        channel=channel,
                                        result=result,
                                        say=say,
                                        app_client=app_client
                                    )
                                    logger.info(f"Real-time status tracker update triggered by custom event")
                                except Exception as e:
                                    logger.error(f"Error updating status tracker from custom event: {str(e)}")
                                    # Continue investigation even if status update fails
                            
                            elif data.get('type') == 'report_progress':
                                # Report progress event from report subgraph nodes
                                if result is None:
                                    result = dict(state) if isinstance(state, dict) else {}
                                
                                # Append to report progress history
                                report_history = result.get('report_progress_history', [])
                                if report_history is None:
                                    report_history = []
                                
                                progress_entry = {
                                    'node_name': data.get('node_name', 'unknown'),
                                    'status': data.get('status', 'Processing...'),
                                    'timestamp': data.get('timestamp', '')
                                }
                                report_history.append(progress_entry)
                                result['report_progress_history'] = report_history
                                
                                # Update status tracker with report progress
                                try:
                                    await self._update_status_tracker(
                                        thread_ts=thread_ts,
                                        channel=channel,
                                        result=result,
                                        say=say,
                                        app_client=app_client
                                    )
                                    logger.info(f"Status tracker updated with report progress: {data.get('status')}")
                                except Exception as e:
                                    logger.error(f"Error updating status tracker with report progress: {str(e)}")
                                    # Continue investigation even if status update fails
                            
                            elif data.get('type') == 'agent_progress':
                                # Agent progress event from agent start/completion
                                if result is None:
                                    result = dict(state) if isinstance(state, dict) else {}
                                
                                # Append to agent progress history
                                agent_history = result.get('agent_progress_history', [])
                                if agent_history is None:
                                    agent_history = []
                                
                                progress_entry = {
                                    'agent_name': data.get('agent_name', 'unknown'),
                                    'status': data.get('status', 'Processing...'),
                                    'timestamp': data.get('timestamp', '')
                                }
                                
                                # Add findings if present (completion event)
                                if 'findings' in data:
                                    progress_entry['findings'] = data['findings']
                                
                                agent_history.append(progress_entry)
                                result['agent_progress_history'] = agent_history
                                
                                # Update status tracker with agent progress
                                try:
                                    await self._update_status_tracker(
                                        thread_ts=thread_ts,
                                        channel=channel,
                                        result=result,
                                        say=say,
                                        app_client=app_client
                                    )
                                    logger.info(f"Status tracker updated with agent progress: {data.get('agent_name')} - {data.get('status')}")
                                except Exception as e:
                                    logger.error(f"Error updating status tracker with agent progress: {str(e)}")
                                    # Continue investigation even if status update fails
                        
                        elif stream_mode == "updates":
                            # Normal state updates - accumulate as before
                            # data is already the updates dict when stream_mode is "updates"
                            updates = data
                            
                            # Log the chunk for debugging
                            logger.debug(f"Stream chunk from namespace {namespace}: {list(updates.keys()) if isinstance(updates, dict) else type(updates)}")
                            
                            # Accumulate state
                            if result is None:
                                result = dict(state) if isinstance(state, dict) else {}
                            
                            # Merge updates into accumulated result
                            if isinstance(updates, dict):
                                for key, value in updates.items():
                                    result[key] = value
                    
                    # Stream completed - result now contains final state
                    DebugLogger.log("INVESTIGATION", thread_ts, "Graph stream completed", 
                                  {"has_interrupt": "__interrupt__" in result if result else False}, lg_thread_id)
                    
                    # GLOBAL MESSAGE CAPTURE - Capture ALL qualifying messages including from Report
                    if result:
                        result = _capture_transparency_messages(result)
                        
                        # If we captured new messages and need status update, do it now
                        if result.get('status_update_needed'):
                            try:
                                await self._update_status_tracker(
                                    thread_ts=thread_ts,
                                    channel=channel,
                                    result=result,
                                    say=say,
                                    app_client=app_client
                                )
                                logger.info(f"Status tracker updated with global message capture")
                            except Exception as e:
                                logger.error(f"Error updating status tracker after global capture: {str(e)}")
                    
                    # Check for interrupts
                    if result and "__interrupt__" in result and result["__interrupt__"]:
                        interrupt_data = result["__interrupt__"][0]
                        DebugLogger.log_interrupt_data(thread_ts, interrupt_data)
                        logger.info(f"Interrupt detected for thread {thread_ts}")
                        
                        # Handle the interrupt
                        DebugLogger.log("INTERRUPT", thread_ts, "Posting interrupt message to Slack...", lg_thread_id=lg_thread_id)
                        await self._handle_interrupt(
                            thread_ts, channel, interrupt_data, say
                        )
                        
                        # Wait for user response
                        DebugLogger.log("INTERRUPT", thread_ts, "⏳ WAITING FOR USER INPUT...", lg_thread_id=lg_thread_id)
                        user_response = await self.thread_manager.wait_for_input(thread_ts)
                        DebugLogger.log("RESUME", thread_ts, f"✅ USER RESPONSE RECEIVED", 
                                      {"response": user_response[:100] if len(user_response) > 100 else user_response}, lg_thread_id)
                        logger.info(f"Received user response for thread {thread_ts}: {user_response}")
                        
                        # Resume with user input
                        DebugLogger.log("RESUME", thread_ts, "Creating Command(resume=...) to continue graph", lg_thread_id=lg_thread_id)
                        state = Command(resume=user_response)
                        DebugLogger.log_state_transition(thread_ts, "INTERRUPTED", "RESUMING", "user_input")
                    else:
                        # Check if investigation is actually complete
                        if result and (result.get("investigation_complete") or result.get("final_report")):
                            investigation_complete = True
                            logger.info(f"Investigation complete for thread {thread_ts}")
                        else:
                            # Check for specific completion indicators
                            if result and result.get("approval_status") == "approved":
                                investigation_complete = True
                                logger.info(f"Investigation approved and complete for thread {thread_ts}")
                            else:
                                # Continue with the current state
                                state = result if result else state
                                
                        # If complete, post the final report
                        if investigation_complete and result:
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
    
    
    async def _handle_interrupt(self, thread_ts: str, channel: str, interrupt_data, say):
        """
        Handle interrupt by posting to Slack and marking thread as waiting.
        Handles both regular blocks and file uploads for large content.
        
        Args:
            thread_ts: Slack thread timestamp
            channel: Slack channel ID
            interrupt_data: Interrupt information from LangGraph
            say: Slack say function
        """
        # Format interrupt message based on type
        blocks = format_interrupt_message(interrupt_data)
        
        # Check if this requires file upload (for large report reviews)
        if len(blocks) == 1 and blocks[0].get("type") == "special_file_upload":
            # Handle large report review with file upload using the same PDF system as final reports
            upload_data = blocks[0]["data"]
            
            logger.info(f"Large report review interrupt detected - using PDF upload for thread {thread_ts}")
            
            try:
                # Get the Slack app client (same logic as in _post_final_report)
                app_client = getattr(say, 'client', None) or getattr(say, '_client', None)
                
                if app_client is None:
                    # Fallback: try to get it from say function's bound context
                    import inspect
                    if hasattr(say, '__self__') and hasattr(say.__self__, 'client'):
                        app_client = say.__self__.client
                    elif hasattr(say, 'im_self') and hasattr(say.im_self, 'client'):
                        app_client = say.im_self.client
                
                if app_client:
                    # Import the PDF upload function
                    from src.slack_formatters import upload_report_as_file
                    
                    # Create a mock result structure for the PDF generation
                    mock_result = {
                        "investigation_title": upload_data.get("title", "Investigation Report Review"),
                        "investigation_objective": "Report review for user approval",
                        "selected_agents": ["system"],  # Will be overridden if available
                        "intro": "Please review the investigation report below and provide your approval or feedback."
                    }
                    
                    # Use the same PDF upload function as final reports
                    upload_success = await upload_report_as_file(
                        app_client=app_client,
                        channel=channel,
                        thread_ts=thread_ts,
                        report_content=upload_data["report_content"],
                        result=mock_result
                    )
                    
                    if upload_success:
                        logger.info(f"Successfully uploaded interrupt report PDF to Slack")
                        
                        # Post additional instruction message
                        await say(
                            thread_ts=thread_ts,
                            text="✅ Please review the PDF report above and reply 'approve' to proceed or provide feedback for revisions."
                        )
                    else:
                        # PDF upload failed - fall back to truncated text
                        logger.warning(f"PDF upload failed for interrupt. Falling back to text.")
                        
                        # Post truncated report as text
                        report_preview = upload_data["report_content"][:2000] + "..." if len(upload_data["report_content"]) > 2000 else upload_data["report_content"]
                        
                        await say(
                            thread_ts=thread_ts,
                            text=f"📊 **Investigation Report Review**\n\n{upload_data['message']}\n\n**Report Preview:**\n```\n{report_preview}\n```\n\n⚠️ Full report was too large for PDF upload. Please reply 'approve' to proceed."
                        )
                else:
                    # No app client available - fall back to text
                    logger.warning("No Slack app client available for interrupt PDF upload - falling back to text")
                    
                    report_preview = upload_data["report_content"][:2000] + "..." if len(upload_data["report_content"]) > 2000 else upload_data["report_content"]
                    
                    await say(
                        thread_ts=thread_ts,
                        text=f"📊 **Investigation Report Review**\n\n{upload_data['message']}\n\n**Report Preview:**\n```\n{report_preview}\n```\n\nPlease reply 'approve' to proceed or provide feedback."
                    )
                    
            except Exception as e:
                logger.error(f"Error handling PDF upload interrupt: {str(e)}")
                
                # Emergency fallback to simple text
                await say(
                    thread_ts=thread_ts,
                    text=f"📊 **Investigation Report Review**\n\nReport completed but too large to display. Please reply 'approve' to proceed.\n\n❌ Error: {str(e)}"
                )
        else:
            # Regular interrupt handling with blocks
            await say(
                thread_ts=thread_ts,
                blocks=blocks,
                text="Input needed for investigation"
            )
        
        # Mark thread as waiting for input
        self.thread_manager.mark_waiting_for_input(thread_ts)
        
        logger.info(f"Posted interrupt message to thread {thread_ts}")
    
    async def _update_status_tracker(self, thread_ts: str, channel: str, result: Dict[str, Any], say, app_client):
        """
        Create or update the investigation status tracker message.
        
        Args:
            thread_ts: Slack thread timestamp
            channel: Slack channel ID
            result: Current state from graph
            say: Slack say function
            app_client: Slack app client for chat.update
        """
        status_tracker_ts = result.get('status_tracker_ts')
        
        if not status_tracker_ts:
            # First time - create the message
            logger.info(f"Creating new status tracker for thread {thread_ts}")
            status_tracker_ts = await self._create_status_tracker(
                thread_ts, channel, result, say
            )
            # Store the timestamp for future updates
            result['status_tracker_ts'] = status_tracker_ts
        else:
            # Update existing message
            logger.info(f"Updating existing status tracker for thread {thread_ts}")
            await self._update_existing_status_tracker(
                status_tracker_ts, channel, result, app_client
            )
    
    async def _create_status_tracker(self, thread_ts: str, channel: str, result: Dict[str, Any], say) -> str:
        """
        Create the initial status tracker message.
        
        Args:
            thread_ts: Slack thread timestamp
            channel: Slack channel ID
            result: Current state from graph
            say: Slack say function
            
        Returns:
            Timestamp of the created message
        """
        from src.slack_formatters import format_status_tracker
        
        blocks = format_status_tracker(result)
        
        response = await say(
            thread_ts=thread_ts,
            blocks=blocks,
            text="Investigation Status"
        )
        
        # Return the timestamp of the posted message
        logger.info(f"Created status tracker message with ts: {response['ts']}")
        return response['ts']
    
    async def _update_existing_status_tracker(self, status_tracker_ts: str, channel: str, result: Dict[str, Any], app_client):
        """
        Update the existing status tracker message.
        
        Args:
            status_tracker_ts: Timestamp of the status tracker message
            channel: Slack channel ID
            result: Current state from graph
            app_client: Slack app client for chat.update
        """
        from src.slack_formatters import format_status_tracker
        
        blocks = format_status_tracker(result)
        
        try:
            # Use chat.update to modify the existing message
            await app_client.chat_update(
                channel=channel,
                ts=status_tracker_ts,
                blocks=blocks,
                text="Investigation Status"
            )
            logger.info(f"Successfully updated status tracker message {status_tracker_ts}")
        except Exception as e:
            logger.error(f"Error updating status tracker message: {str(e)}")
            # Don't raise - continue investigation even if status update fails
    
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
        Format and post the final investigation report, using file upload for large reports.
        
        Args:
            thread_ts: Slack thread timestamp
            channel: Slack channel ID
            result: Final result from the graph
            say: Slack say function
        """
        logger.info(f"Posting final report for thread {thread_ts}")
        
        try:
            # Get the Slack app client from the say function context
            # The say function should have access to the client
            app_client = getattr(say, 'client', None) or getattr(say, '_client', None)
            
            if app_client is None:
                # Fallback: try to get it from say function's bound context
                import inspect
                if hasattr(say, '__self__') and hasattr(say.__self__, 'client'):
                    app_client = say.__self__.client
                elif hasattr(say, 'im_self') and hasattr(say.im_self, 'client'):
                    app_client = say.im_self.client
            
            # If we have an app client, try the file upload approach
            if app_client:
                logger.info("Using file upload approach for final report")
                
                format_result = await format_final_report_with_file_upload(
                    app_client=app_client,
                    channel=channel,
                    thread_ts=thread_ts,
                    result=result
                )
                
                if format_result.get("upload_success"):
                    # File upload successful - no need to post blocks
                    logger.info("Report successfully uploaded as file attachment")
                    
                    # Post completion notification
                    await say(
                        thread_ts=thread_ts,
                        text="✅ Investigation complete! The full report has been uploaded as a file attachment above."
                    )
                else:
                    # File upload failed or not needed - use blocks
                    logger.info("Using blocks for final report (file upload not needed or failed)")
                    
                    blocks = format_result.get("blocks", format_final_report(result))
                    
                    # Post to thread
                    await say(
                        thread_ts=thread_ts,
                        blocks=blocks,
                        text="Investigation Complete"
                    )
                    
                    # Post completion notification with any fallback message
                    completion_message = "✅ Investigation complete! The report above contains all findings and recommendations."
                    if format_result.get("fallback_message"):
                        completion_message += f"\n\n{format_result['fallback_message']}"
                    
                    await say(
                        thread_ts=thread_ts,
                        text=completion_message
                    )
            else:
                # No app client available - fallback to original blocks method
                logger.warning("No Slack app client available - falling back to blocks method")
                
                # Format the report using original method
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
                
        except Exception as e:
            logger.error(f"Error posting final report: {str(e)}")
            
            # Emergency fallback to basic text message
            await say(
                thread_ts=thread_ts,
                text=f"❌ Error posting final report: {str(e)}\n\nPlease check the logs for more details."
            )
