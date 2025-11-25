"""
Investigation Runner for Product Oracle v2
Manages LangGraph execution with async/sync bridge for Slack integration.
"""

import asyncio
import logging
import os
import tempfile
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command

# Import Product Oracle components
from src.main import (
    ORGANIZATIONAL_CONTEXT_SUMMARY,
    PRODUCT_CONTEXT_SUMMARY,
    build_main_graph,
    initialize_subgraphs,
)
from src.slack_formatters import format_agent_update, format_interrupt_message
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
                text_parts.append(item.get("text", item.get("content", str(item))))
            else:
                text_parts.append(str(item))
        content = " ".join(text_parts)

    # Convert to string if not already
    if not isinstance(content, str):
        content = str(content)

    # Remove tool call metadata patterns
    content = re.sub(
        r",\s*['\"]name['\"]\s*:\s*['\"][^'\"]+['\"]\s*,\s*['\"]type['\"]\s*:\s*['\"]tool_use['\"][\s\}]*",
        "",
        content,
    )
    content = re.sub(r"\[TOOL_USE:\s*[^\]]+\]", "", content)
    content = re.sub(r"Tool Calls?:\s*[\s\S]*?(?=\n\n|\Z)", "", content)

    # Split by markdown headers and take first part
    parts = content.split("##")
    summary = parts[0].strip()

    # Remove markdown code blocks
    summary = re.sub(r"```[a-z]*\n.*?\n```", "", summary, flags=re.DOTALL)
    summary = re.sub(r"```.*?```", "", summary, flags=re.DOTALL)

    # Remove JSON blocks
    summary = re.sub(r"\{[^}]*\}", "", summary, flags=re.DOTALL)

    # Clean up extra whitespace
    summary = " ".join(summary.split())

    return summary.strip()


def _get_message_agent(msg) -> Optional[str]:
    """Extract agent name from a message."""
    # Check name field first
    if hasattr(msg, "name") and msg.name:
        return msg.name

    # Check additional_kwargs
    if hasattr(msg, "additional_kwargs"):
        agent = msg.additional_kwargs.get("agent")
        if agent:
            return agent

    # Check response_metadata
    if hasattr(msg, "response_metadata"):
        agent = msg.response_metadata.get("agent")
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

    messages = result.get("messages", [])
    history = result.get("supervisor_decision_history", [])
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
    existing_content = {entry["content"] for entry in history}
    new_entries = []

    logger.info(
        f"[GLOBAL CAPTURE] Scanning {len(messages)} messages, approval at index {approval_index}"
    )

    for i, msg in enumerate(messages):
        should_include = _should_include_message(msg, approval_index, i)
        agent = _get_message_agent(msg)

        logger.debug(
            f"[GLOBAL CAPTURE] Message {i}: type={type(msg).__name__}, agent={agent}, should_include={should_include}"
        )

        if should_include:
            if hasattr(msg, "content") and msg.content:
                cleaned_content = _clean_message_content(msg.content)

                # Only add if meaningful and not duplicate
                if (
                    cleaned_content
                    and len(cleaned_content) > 10
                    and cleaned_content not in existing_content
                ):
                    decision_entry = {
                        "content": cleaned_content,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                    new_entries.append(decision_entry)
                    existing_content.add(cleaned_content)
                    logger.info(
                        f"[GLOBAL CAPTURE] ✓ Captured message {i}: {cleaned_content[:80]}..."
                    )

    # Add new entries to history
    if new_entries:
        history.extend(new_entries)
        result["supervisor_decision_history"] = history
        result["status_update_needed"] = True

        logger.info(
            f"[GLOBAL CAPTURE] Added {len(new_entries)} new transparency messages. Total: {len(history)}"
        )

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

    def _create_initial_state(
        self,
        query: str,
        user_id: Optional[str] = None,
        channel: Optional[str] = None,
        initial_message=None,
    ) -> Dict[str, Any]:
        """
        Create initial state matching Product Oracle's OverallState.

        Args:
            query: The user's investigation query
            user_id: Optional Slack user ID who initiated the investigation
            channel: Optional Slack channel ID where investigation was initiated
            initial_message: Optional multimodal HumanMessage with file attachments

        Returns:
            Dictionary with initial state for the graph
        """
        current_datetime = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        start_timestamp = datetime.now(timezone.utc).isoformat()

        # Use multimodal message if provided, otherwise create simple text message
        if initial_message:
            messages = [initial_message]
        else:
            messages = [HumanMessage(content=query)]

        return {
            "user_query": query,
            "messages": messages,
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
            "organizational_context_summary": ORGANIZATIONAL_CONTEXT_SUMMARY,
            "data_sources": ["hubspot", "slack", "jira"],
            "revision_feedback": None,
            "revision_count": 0,
            "intro": None,
            "agent_insights": None,
            "recommendations": None,
            "approval_history": None,
            "structured_response": None,
            "remaining_steps": None,
            "tool_call_appendix": [],
            # Initialize investigation metadata
            "investigation_metadata": {
                "query": query,
                "start_time": start_timestamp,
                "user_id": user_id,
                "channel_id": channel,
            },
        }

    async def run_investigation(
        self,
        thread_ts: str,
        channel: str,
        query: str,
        say,
        user_id=None,
        initial_message=None,
    ):
        """
        Run a complete investigation with interrupt handling.

        Args:
            thread_ts: Slack thread timestamp
            channel: Slack channel ID
            query: User's investigation query
            say: Slack say function for posting messages
            user_id: Optional Slack user ID who started investigation
            initial_message: Optional multimodal HumanMessage with file attachments
        """
        # Create unique LangGraph thread ID
        lg_thread_id = f"slack_{thread_ts}_{uuid.uuid4()}"

        # Capture investigation start time
        start_timestamp = datetime.now(timezone.utc).isoformat()

        # Initialize metadata dict
        metadata = {
            "query": query,
            "start_time": start_timestamp,
            "user_id": user_id,
            "channel_id": channel,
        }

        # Get app client for Slack API calls
        app_client = getattr(say, "client", None) or getattr(say, "_client", None)
        if app_client is None:
            if hasattr(say, "__self__") and hasattr(say.__self__, "client"):
                app_client = say.__self__.client
            elif hasattr(say, "im_self") and hasattr(say.im_self, "client"):
                app_client = say.im_self.client

        # Fetch user info from Slack if user_id provided
        if user_id and app_client:
            try:
                user_info = await app_client.users_info(user=user_id)
                if user_info.get("ok"):
                    user_data = user_info["user"]
                    profile = user_data.get("profile", {})
                    metadata.update(
                        {
                            "user_name": user_data.get("name", ""),
                            "user_real_name": profile.get("real_name", ""),
                            "user_email": profile.get("email", ""),
                        }
                    )
                    logger.info(
                        f"Captured user info: {metadata['user_real_name']} ({metadata['user_name']})"
                    )
            except Exception as e:
                logger.warning(f"Could not fetch user info: {str(e)}")

        # Fetch channel info from Slack
        if channel and app_client:
            try:
                # Detect if DM (channel IDs starting with 'D')
                if channel.startswith("D"):
                    metadata.update(
                        {"channel_name": "Direct Message", "channel_type": "dm"}
                    )
                    logger.info("Investigation source: Direct Message")
                else:
                    channel_info = await app_client.conversations_info(channel=channel)
                    if channel_info.get("ok"):
                        channel_data = channel_info["channel"]
                        metadata.update(
                            {
                                "channel_name": f"#{channel_data.get('name', 'unknown')}",
                                "channel_type": "channel",
                            }
                        )
                        logger.info(f"Investigation source: {metadata['channel_name']}")
            except Exception as e:
                logger.warning(f"Could not fetch channel info: {str(e)}")

        DebugLogger.log_separator(f"NEW INVESTIGATION: {thread_ts[:10]}...")
        DebugLogger.log(
            "INVESTIGATION",
            thread_ts,
            "🚀 STARTING NEW INVESTIGATION",
            {
                "query": query,
                "channel": channel,
                "user": metadata.get("user_real_name", "unknown"),
                "lg_thread_id": lg_thread_id,
            },
            lg_thread_id,
        )

        # Initialize state and config with metadata
        state = self._create_initial_state(query, user_id, channel, initial_message)

        # Enrich state metadata with Slack API data
        if state.get("investigation_metadata"):
            state["investigation_metadata"].update(metadata)
        config = {
            "configurable": {"thread_id": lg_thread_id},
            "recursion_limit": 300,
            "tags": ["slack-bot", "investigation"],
            "metadata": {
                "slack_thread": thread_ts,
                "slack_channel": channel,
                "query": query,
            },
        }

        try:
            # Track this investigation
            self.thread_manager.start_investigation(thread_ts)
            DebugLogger.log(
                "INVESTIGATION",
                thread_ts,
                "Investigation registered with thread manager",
                lg_thread_id=lg_thread_id,
            )

            logger.info(
                f"Starting investigation for thread {thread_ts} with query: {query}"
            )

            # Post initial status
            await say(
                thread_ts=thread_ts,
                text="🚀 Investigation started. Analyzing your query...",
            )

            # Run investigation loop with streaming for real-time updates
            investigation_complete = False
            iteration_count = 0

            # Get app_client once for status updates
            app_client = getattr(say, "client", None) or getattr(say, "_client", None)
            if app_client is None:
                if hasattr(say, "__self__") and hasattr(say.__self__, "client"):
                    app_client = say.__self__.client
                elif hasattr(say, "im_self") and hasattr(say.im_self, "client"):
                    app_client = say.im_self.client

            while not investigation_complete:
                try:
                    iteration_count += 1
                    DebugLogger.log(
                        "INVESTIGATION",
                        thread_ts,
                        f"📊 GRAPH EXECUTION - Iteration {iteration_count}",
                        {"state_type": type(state).__name__},
                        lg_thread_id,
                    )

                    # Execute graph with streaming for real-time updates
                    DebugLogger.log(
                        "INVESTIGATION",
                        thread_ts,
                        "Starting graph stream (async)...",
                        lg_thread_id=lg_thread_id,
                    )

                    # Use streaming with custom events for real-time updates
                    result = None
                    async for chunk in self.graph.astream(
                        state,
                        config,
                        stream_mode=[
                            "updates",
                            "custom",
                        ],  # Listen to both state updates AND custom events
                        subgraphs=True,  # Include subgraph (supervisor) updates
                    ):
                        # Debug: Log the chunk structure to understand the format
                        logger.info(
                            f"DEBUG: Received chunk type: {type(chunk)}, length: {len(chunk) if isinstance(chunk, tuple) else 'N/A'}"
                        )
                        logger.info(f"DEBUG: Chunk content: {chunk[:50]}")

                        # When using both subgraphs=True and multiple stream modes,
                        # the format can vary. Let's handle it safely.
                        try:
                            # Try the documented format: (namespace, (stream_mode, data))
                            if len(chunk) == 2:
                                namespace, stream_data = chunk
                                if (
                                    isinstance(stream_data, tuple)
                                    and len(stream_data) == 2
                                ):
                                    stream_mode, data = stream_data
                                else:
                                    # stream_data is not a tuple, treat it as data directly
                                    stream_mode = "unknown"
                                    data = stream_data
                                    logger.warning(
                                        f"Unexpected stream_data format: {type(stream_data)}"
                                    )
                            elif len(chunk) == 3:
                                # Alternative format: (namespace, stream_mode, data)
                                namespace, stream_mode, data = chunk
                            else:
                                logger.error(
                                    f"Unexpected chunk format with {len(chunk)} elements"
                                )
                                continue
                        except Exception as unpack_error:
                            logger.error(
                                f"Error unpacking chunk: {unpack_error}, chunk: {chunk}"
                            )
                            continue

                        if stream_mode == "custom":
                            # Custom event from hook - process immediately for real-time updates!
                            logger.info(
                                f"Received custom stream event: {data.get('type')}"
                            )

                            if data.get("type") == "supervisor_decision":
                                # Accumulate decision in result
                                if result is None:
                                    result = (
                                        dict(state) if isinstance(state, dict) else {}
                                    )

                                # Update with custom event data
                                result["supervisor_decision_history"] = data.get(
                                    "supervisor_decision_history", []
                                )
                                result["investigation_tasks"] = data.get(
                                    "investigation_tasks"
                                )
                                result["investigation_objective"] = data.get(
                                    "investigation_objective"
                                )
                                # DON'T overwrite status_tracker_ts if it already exists
                                # Only set it if it's in the data AND we don't have one yet
                                if "status_tracker_ts" in data and not result.get(
                                    "status_tracker_ts"
                                ):
                                    result["status_tracker_ts"] = data[
                                        "status_tracker_ts"
                                    ]

                                # Update status tracker immediately with real-time data!
                                try:
                                    await self._update_status_tracker(
                                        thread_ts=thread_ts,
                                        channel=channel,
                                        result=result,
                                        say=say,
                                        app_client=app_client,
                                    )
                                    logger.info(
                                        "Real-time status tracker update triggered by custom event"
                                    )
                                except Exception as e:
                                    logger.error(
                                        f"Error updating status tracker from custom event: {str(e)}"
                                    )
                                    # Continue investigation even if status update fails

                            elif data.get("type") == "report_progress":
                                # Report progress event from report subgraph nodes
                                if result is None:
                                    result = (
                                        dict(state) if isinstance(state, dict) else {}
                                    )

                                # Append to report progress history
                                report_history = result.get(
                                    "report_progress_history", []
                                )
                                if report_history is None:
                                    report_history = []

                                progress_entry = {
                                    "node_name": data.get("node_name", "unknown"),
                                    "status": data.get("status", "Processing..."),
                                    "timestamp": data.get("timestamp", ""),
                                }
                                report_history.append(progress_entry)
                                result["report_progress_history"] = report_history

                                # Update status tracker with report progress
                                try:
                                    await self._update_status_tracker(
                                        thread_ts=thread_ts,
                                        channel=channel,
                                        result=result,
                                        say=say,
                                        app_client=app_client,
                                    )
                                    logger.info(
                                        f"Status tracker updated with report progress: {data.get('status')}"
                                    )
                                except Exception as e:
                                    logger.error(
                                        f"Error updating status tracker with report progress: {str(e)}"
                                    )
                                    # Continue investigation even if status update fails

                            elif data.get("type") == "agent_progress":
                                # Agent progress event from agent start/completion
                                if result is None:
                                    result = (
                                        dict(state) if isinstance(state, dict) else {}
                                    )

                                # Append to agent progress history
                                agent_history = result.get("agent_progress_history", [])
                                if agent_history is None:
                                    agent_history = []

                                progress_entry = {
                                    "agent_name": data.get("agent_name", "unknown"),
                                    "status": data.get("status", "Processing..."),
                                    "timestamp": data.get("timestamp", ""),
                                }

                                # Add findings if present (completion event)
                                if "findings" in data:
                                    progress_entry["findings"] = data["findings"]

                                agent_history.append(progress_entry)
                                result["agent_progress_history"] = agent_history

                                # Update status tracker with agent progress
                                try:
                                    await self._update_status_tracker(
                                        thread_ts=thread_ts,
                                        channel=channel,
                                        result=result,
                                        say=say,
                                        app_client=app_client,
                                    )
                                    logger.info(
                                        f"Status tracker updated with agent progress: {data.get('agent_name')} - {data.get('status')}"
                                    )
                                except Exception as e:
                                    logger.error(
                                        f"Error updating status tracker with agent progress: {str(e)}"
                                    )
                                    # Continue investigation even if status update fails

                            elif data.get("type") == "error_retry":
                                # Error occurred, will retry
                                if result is None:
                                    result = (
                                        dict(state) if isinstance(state, dict) else {}
                                    )

                                # Extract error details
                                error_entry = {
                                    "node_name": data.get("node_name"),
                                    "error_type": data.get("error_type"),
                                    "error_message": data.get("error_message"),
                                    "retry_attempt": data.get("retry_attempt"),
                                    "max_retries": data.get("max_retries"),
                                    "timestamp": data.get("timestamp"),
                                    "status": "retrying",
                                }

                                # Append to error history in result
                                error_history = result.get("error_history", [])
                                if error_history is None:
                                    error_history = []
                                error_history.append(error_entry)
                                result["error_history"] = error_history

                                # Update status tracker with error retry info
                                try:
                                    await self._update_status_tracker(
                                        thread_ts=thread_ts,
                                        channel=channel,
                                        result=result,
                                        say=say,
                                        app_client=app_client,
                                    )
                                    logger.warning(
                                        f"Error retry event: {data.get('node_name')} - {data.get('error_type')} (attempt {data.get('retry_attempt')}/{data.get('max_retries')})"
                                    )
                                except Exception as e:
                                    logger.error(
                                        f"Error updating status tracker with retry info: {str(e)}"
                                    )
                                    # Continue investigation even if status update fails

                            elif data.get("type") == "error_recovery":
                                # Node recovered successfully after retries
                                if result is None:
                                    result = (
                                        dict(state) if isinstance(state, dict) else {}
                                    )

                                recovery_entry = {
                                    "node_name": data.get("node_name"),
                                    "retry_count": data.get("retry_count"),
                                    "timestamp": data.get("timestamp"),
                                    "status": "recovered",
                                }

                                # Update error history
                                error_history = result.get("error_history", [])
                                if error_history is None:
                                    error_history = []
                                error_history.append(recovery_entry)
                                result["error_history"] = error_history

                                # Update status tracker with recovery info
                                try:
                                    await self._update_status_tracker(
                                        thread_ts=thread_ts,
                                        channel=channel,
                                        result=result,
                                        say=say,
                                        app_client=app_client,
                                    )
                                    logger.info(
                                        f"Error recovery event: {data.get('node_name')} recovered after {data.get('retry_count')} retry attempt(s)"
                                    )
                                except Exception as e:
                                    logger.error(
                                        f"Error updating status tracker with recovery info: {str(e)}"
                                    )
                                    # Continue investigation even if status update fails

                            elif data.get("type") == "error_final_failure":
                                # All retries exhausted - execution stopping
                                if result is None:
                                    result = (
                                        dict(state) if isinstance(state, dict) else {}
                                    )

                                failure_entry = {
                                    "node_name": data.get("node_name"),
                                    "error_type": data.get("error_type"),
                                    "error_message": data.get("error_message"),
                                    "total_attempts": data.get("total_attempts"),
                                    "timestamp": data.get("timestamp"),
                                    "status": "failed",
                                }

                                # Update error history
                                error_history = result.get("error_history", [])
                                if error_history is None:
                                    error_history = []
                                error_history.append(failure_entry)
                                result["error_history"] = error_history

                                # Update status tracker one final time
                                try:
                                    await self._update_status_tracker(
                                        thread_ts=thread_ts,
                                        channel=channel,
                                        result=result,
                                        say=say,
                                        app_client=app_client,
                                    )
                                except Exception as e:
                                    logger.error(
                                        f"Error updating status tracker with final failure: {str(e)}"
                                    )

                                # Post critical error message to Slack
                                error_msg = data.get("error_message", "Unknown error")
                                truncated_msg = (
                                    error_msg[:200] + "..."
                                    if len(error_msg) > 200
                                    else error_msg
                                )

                                await say(
                                    thread_ts=thread_ts,
                                    text=f"❌ **Critical Error**: `{data.get('node_name')}` failed after {data.get('total_attempts')} attempt(s).\n"
                                    f"**Error Type**: {data.get('error_type')}\n"
                                    f"**Details**: {truncated_msg}\n\n"
                                    f"Investigation stopped. Please review the error details and try again.",
                                )
                                logger.error(
                                    f"Error final failure: {data.get('node_name')} - {data.get('error_type')} - {error_msg}"
                                )

                        elif stream_mode == "updates":
                            # Normal state updates - accumulate as before
                            # data is already the updates dict when stream_mode is "updates"
                            updates = data

                            # Log the chunk for debugging
                            logger.debug(
                                f"Stream chunk from namespace {namespace}: {list(updates.keys()) if isinstance(updates, dict) else type(updates)}"
                            )

                            # Accumulate state
                            if result is None:
                                result = dict(state) if isinstance(state, dict) else {}

                            # Merge updates into accumulated result
                            if isinstance(updates, dict):
                                for key, value in updates.items():
                                    result[key] = value

                    # Stream completed - result now contains final state
                    DebugLogger.log(
                        "INVESTIGATION",
                        thread_ts,
                        "Graph stream completed",
                        {
                            "has_interrupt": "__interrupt__" in result
                            if result
                            else False
                        },
                        lg_thread_id,
                    )

                    # GLOBAL MESSAGE CAPTURE - Capture ALL qualifying messages including from Report
                    if result:
                        result = _capture_transparency_messages(result)

                        # If we captured new messages and need status update, do it now
                        if result.get("status_update_needed"):
                            try:
                                await self._update_status_tracker(
                                    thread_ts=thread_ts,
                                    channel=channel,
                                    result=result,
                                    say=say,
                                    app_client=app_client,
                                )
                                logger.info(
                                    "Status tracker updated with global message capture"
                                )
                            except Exception as e:
                                logger.error(
                                    f"Error updating status tracker after global capture: {str(e)}"
                                )

                    # Check for interrupts
                    if result and "__interrupt__" in result and result["__interrupt__"]:
                        interrupt_data = result["__interrupt__"][0]
                        DebugLogger.log_interrupt_data(thread_ts, interrupt_data)
                        logger.info(f"Interrupt detected for thread {thread_ts}")

                        # Handle the interrupt
                        DebugLogger.log(
                            "INTERRUPT",
                            thread_ts,
                            "Posting interrupt message to Slack...",
                            lg_thread_id=lg_thread_id,
                        )
                        await self._handle_interrupt(
                            thread_ts, channel, interrupt_data, say
                        )

                        # Wait for user response
                        DebugLogger.log(
                            "INTERRUPT",
                            thread_ts,
                            "⏳ WAITING FOR USER INPUT...",
                            lg_thread_id=lg_thread_id,
                        )
                        user_response = await self.thread_manager.wait_for_input(
                            thread_ts
                        )
                        DebugLogger.log(
                            "RESUME",
                            thread_ts,
                            "✅ USER RESPONSE RECEIVED",
                            {
                                "response": user_response[:100]
                                if len(user_response) > 100
                                else user_response
                            },
                            lg_thread_id,
                        )
                        logger.info(
                            f"Received user response for thread {thread_ts}: {user_response}"
                        )

                        # Resume with user input
                        DebugLogger.log(
                            "RESUME",
                            thread_ts,
                            "Creating Command(resume=...) to continue graph",
                            lg_thread_id=lg_thread_id,
                        )
                        state = Command(resume=user_response)
                        DebugLogger.log_state_transition(
                            thread_ts, "INTERRUPTED", "RESUMING", "user_input"
                        )
                    else:
                        # Check if investigation is actually complete
                        if result and (
                            result.get("investigation_complete")
                            or result.get("final_report")
                        ):
                            investigation_complete = True
                            logger.info(
                                f"Investigation complete for thread {thread_ts}"
                            )
                        else:
                            # Check for specific completion indicators
                            if result and result.get("approval_status") == "approved":
                                investigation_complete = True
                                logger.info(
                                    f"Investigation approved and complete for thread {thread_ts}"
                                )
                            else:
                                # Continue with the current state
                                state = result if result else state

                        # If complete, post the final report
                        if investigation_complete and result:
                            # Calculate duration and finalize metadata
                            end_timestamp = datetime.now(timezone.utc).isoformat()
                            duration_seconds = (
                                datetime.fromisoformat(
                                    end_timestamp.replace("Z", "+00:00")
                                )
                                - datetime.fromisoformat(
                                    start_timestamp.replace("Z", "+00:00")
                                )
                            ).total_seconds()

                            minutes = int(duration_seconds // 60)
                            seconds = int(duration_seconds % 60)
                            duration_formatted = (
                                f"{minutes}m {seconds}s"
                                if minutes > 0
                                else f"{seconds}s"
                            )

                            # Update metadata with completion info
                            completion_metadata = {
                                "end_time": end_timestamp,
                                "duration_seconds": duration_seconds,
                                "duration_formatted": duration_formatted,
                                "report_date": datetime.fromisoformat(
                                    end_timestamp.replace("Z", "+00:00")
                                ).strftime("%B %d, %Y"),
                                "agents_used": result.get("selected_agents", []),
                            }

                            # Update both local metadata variable and state
                            metadata.update(completion_metadata)
                            if result.get("investigation_metadata"):
                                result["investigation_metadata"].update(
                                    completion_metadata
                                )

                            logger.info(
                                f"Investigation completed in {duration_formatted}"
                            )

                            # Extract metadata from state (prioritize state over local variable)
                            final_metadata = result.get(
                                "investigation_metadata", metadata
                            )

                            await self._post_final_report(
                                thread_ts, channel, result, say, final_metadata
                            )

                except Exception as e:
                    logger.error(f"Error during graph execution: {str(e)}")
                    raise

        except asyncio.TimeoutError:
            logger.error(f"Investigation timeout for thread {thread_ts}")
            await say(
                thread_ts=thread_ts,
                text="⏱️ Investigation timed out. Please try again with a simpler query.",
            )
        except Exception as e:
            logger.error(f"Investigation failed for thread {thread_ts}: {str(e)}")
            await say(
                thread_ts=thread_ts,
                text=f"❌ Investigation encountered an error: {str(e)}",
            )
        finally:
            # Clean up
            self.thread_manager.complete_investigation(thread_ts)
            logger.info(f"Cleaned up investigation for thread {thread_ts}")

    async def _handle_interrupt(
        self, thread_ts: str, channel: str, interrupt_data, say
    ):
        """
        Handle interrupt by posting to Slack and marking thread as waiting.
        Uses PDF upload for report reviews - raises exception if PDF upload fails.

        Args:
            thread_ts: Slack thread timestamp
            channel: Slack channel ID
            interrupt_data: Interrupt information from LangGraph
            say: Slack say function
        """
        # Format interrupt message based on type
        blocks = format_interrupt_message(interrupt_data)

        # Check if this requires file upload (for report reviews)
        if len(blocks) == 1 and blocks[0].get("type") == "special_file_upload":
            # Handle report review with PDF upload
            upload_data = blocks[0]["data"]

            logger.info(
                f"Report review interrupt detected - using PDF upload for thread {thread_ts}"
            )

            # Get the Slack app client
            app_client = getattr(say, "client", None) or getattr(say, "_client", None)

            if app_client is None:
                # Try to get it from say function's bound context
                if hasattr(say, "__self__") and hasattr(say.__self__, "client"):
                    app_client = say.__self__.client
                elif hasattr(say, "im_self") and hasattr(say.im_self, "client"):
                    app_client = say.im_self.client

            if not app_client:
                raise Exception(
                    "Slack app client not available - cannot upload PDF report for review"
                )

            # Import the PDF upload function
            from src.slack_formatters import upload_report_as_file

            # Create a mock result structure for the PDF generation
            mock_result = {
                "investigation_title": upload_data.get(
                    "title", "Investigation Report Review"
                ),
                "investigation_objective": "Report review for user approval",
                "selected_agents": ["system"],
                "intro": "Please review the investigation report below and provide your approval or feedback.",
            }

            # Use the same PDF upload function as final reports - let exceptions bubble up
            upload_success = await upload_report_as_file(
                app_client=app_client,
                channel=channel,
                thread_ts=thread_ts,
                report_content=upload_data["report_content"],
                result=mock_result,
            )

            if not upload_success:
                raise Exception("Failed to upload interrupt report PDF to Slack")

            logger.info("Successfully uploaded interrupt report PDF to Slack")

            # Post additional instruction message
            await say(thread_ts=thread_ts, text="✅ Please review the PDF report.")
        else:
            # Regular interrupt handling with blocks
            await say(
                thread_ts=thread_ts,
                blocks=blocks,
                text="Input needed for investigation",
            )

        # Mark thread as waiting for input
        self.thread_manager.mark_waiting_for_input(thread_ts)

        logger.info(f"Posted interrupt message to thread {thread_ts}")

    async def _update_status_tracker(
        self, thread_ts: str, channel: str, result: Dict[str, Any], say, app_client
    ):
        """
        Create or update the investigation status tracker message.

        Args:
            thread_ts: Slack thread timestamp
            channel: Slack channel ID
            result: Current state from graph
            say: Slack say function
            app_client: Slack app client for chat.update
        """
        status_tracker_ts = result.get("status_tracker_ts")

        if not status_tracker_ts:
            # First time - create the message
            logger.info(f"Creating new status tracker for thread {thread_ts}")
            status_tracker_ts = await self._create_status_tracker(
                thread_ts, channel, result, say
            )
            # Store the timestamp for future updates
            result["status_tracker_ts"] = status_tracker_ts
        else:
            # Update existing message
            logger.info(f"Updating existing status tracker for thread {thread_ts}")
            await self._update_existing_status_tracker(
                status_tracker_ts, channel, result, app_client
            )

    async def _create_status_tracker(
        self, thread_ts: str, channel: str, result: Dict[str, Any], say
    ) -> str:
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
            thread_ts=thread_ts, blocks=blocks, text="Investigation Status"
        )

        # Return the timestamp of the posted message
        logger.info(f"Created status tracker message with ts: {response['ts']}")
        return response["ts"]

    async def _update_existing_status_tracker(
        self, status_tracker_ts: str, channel: str, result: Dict[str, Any], app_client
    ):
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
                text="Investigation Status",
            )
            logger.info(
                f"Successfully updated status tracker message {status_tracker_ts}"
            )
        except Exception as e:
            logger.error(f"Error updating status tracker message: {str(e)}")
            # Don't raise - continue investigation even if status update fails

    async def _post_progress_update(
        self, thread_ts: str, agent_name: str, status: str, say
    ):
        """
        Post a progress update when an agent completes.

        Args:
            thread_ts: Slack thread timestamp
            agent_name: Name of the agent that completed
            status: Status message
            say: Slack say function
        """
        blocks = format_agent_update(agent_name, status)

        await say(thread_ts=thread_ts, blocks=blocks, text=f"Agent {agent_name} update")

    async def _post_final_report(
        self,
        thread_ts: str,
        channel: str,
        result: Dict[str, Any],
        say,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """
        Format and post the final investigation report as PDF file with metadata.
        Also archives the report to Google Drive in the background.
        Raises exception if PDF upload fails - no fallbacks.

        Args:
            thread_ts: Slack thread timestamp
            channel: Slack channel ID
            result: Final result from the graph
            say: Slack say function
            metadata: Optional investigation metadata for PDF footer and archiving

        Raises:
            Exception: If app client is not available or PDF upload fails
        """
        logger.info(f"Posting final report for thread {thread_ts}")

        # Get the Slack app client from the say function context
        app_client = getattr(say, "client", None) or getattr(say, "_client", None)

        if app_client is None:
            # Try to get it from say function's bound context
            if hasattr(say, "__self__") and hasattr(say.__self__, "client"):
                app_client = say.__self__.client
            elif hasattr(say, "im_self") and hasattr(say.im_self, "client"):
                app_client = say.im_self.client

        if not app_client:
            raise Exception("Slack app client not available - cannot upload PDF report")

        logger.info("Uploading final report as PDF file with metadata")

        # Upload report as PDF with metadata - this will create the PDF with metadata footer
        pdf_path = await self._upload_report_with_metadata(
            app_client=app_client,
            channel=channel,
            thread_ts=thread_ts,
            result=result,
            metadata=metadata,
        )

        logger.info("Report successfully uploaded as file attachment")

        # Start background Google Drive upload (non-blocking)
        archive_url = os.getenv("GDRIVE_ARCHIVE_URL")
        if pdf_path and metadata:
            asyncio.create_task(
                self._background_gdrive_upload(
                    pdf_path, metadata, archive_url, thread_ts, say
                )
            )
            logger.info("Background Google Drive upload task started")

        # Post completion notification with archive link
        completion_text = "✅ Investigation complete! The full report has been uploaded as a file attachment above."
        if archive_url:
            completion_text += f"\n\n📁 All reports are archived in the <{archive_url}|Product Oracle Archive>."

        await say(thread_ts=thread_ts, text=completion_text)

    async def _upload_report_with_metadata(
        self,
        app_client,
        channel: str,
        thread_ts: str,
        result: Dict[str, Any],
        metadata: Optional[Dict[str, Any]],
    ) -> Optional[str]:
        """
        Upload report as PDF with metadata and return the temporary PDF path.

        Args:
            app_client: Slack app client
            channel: Slack channel ID
            thread_ts: Slack thread timestamp
            result: Investigation result
            metadata: Investigation metadata for PDF footer

        Returns:
            Path to the temporary PDF file for Google Drive upload, or None if failed
        """

        # Extract the full report content
        final_report = result.get("final_report", "")
        if isinstance(final_report, list) and final_report:
            report_content = final_report[0]
        else:
            report_content = str(final_report)

        # Create temporary PDF file that we'll keep for GDrive upload
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as temp_pdf:
            temp_pdf_path = temp_pdf.name

        try:
            # Generate PDF with metadata using existing function
            # We need to duplicate the PDF generation logic here to keep the file
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.units import inch
            from reportlab.platypus import SimpleDocTemplate

            from src.slack_formatters import (
                _create_metadata_section,
                _get_emoji_font_name,
                _parse_markdown_to_elements,
            )

            # Create PDF document
            doc = SimpleDocTemplate(
                temp_pdf_path,
                pagesize=A4,
                leftMargin=1 * inch,
                rightMargin=1 * inch,
                topMargin=1 * inch,
                bottomMargin=1 * inch,
            )

            elements = []

            # Parse markdown content
            markdown_elements = _parse_markdown_to_elements(report_content)
            elements.extend(markdown_elements)

            # Add metadata footer if metadata provided
            if metadata:
                emoji_font_available = _get_emoji_font_name() == "NotoEmoji"
                metadata_elements = _create_metadata_section(
                    metadata, emoji_font_available
                )
                elements.extend(metadata_elements)

            # Build PDF
            doc.build(elements)

            # Generate filename
            investigation_title = result.get(
                "investigation_title", "Investigation Report"
            )
            safe_title = "".join(
                c for c in investigation_title if c.isalnum() or c in (" ", "-", "_")
            ).strip()
            filename = f"{safe_title}.pdf" if safe_title else "investigation_report.pdf"

            # Upload PDF file using Slack client
            upload_response = await app_client.files_upload_v2(
                channel=channel,
                file=temp_pdf_path,
                filename=filename,
                title=investigation_title,
                initial_comment="📁 *Download the attached PDF for the complete report with detailed insights, recommendations, and data appendix.*",
                thread_ts=thread_ts,
            )

            if upload_response.get("ok"):
                logger.info(f"Successfully uploaded report PDF to Slack: {filename}")
                return temp_pdf_path  # Return path for GDrive upload
            else:
                error = upload_response.get("error", "Unknown error")
                logger.error(f"Failed to upload report PDF: {error}")
                # Clean up temp file
                os.unlink(temp_pdf_path)
                raise Exception(f"Failed to upload report PDF: {error}")

        except Exception as e:
            logger.error(f"Error uploading report PDF: {str(e)}")
            # Clean up temp file
            try:
                if os.path.exists(temp_pdf_path):
                    os.unlink(temp_pdf_path)
            except:
                pass
            raise

    async def _background_gdrive_upload(
        self,
        pdf_path: str,
        metadata: Dict[str, Any],
        archive_url: Optional[str],
        thread_ts: str,
        say,
    ):
        """
        Upload report to Google Drive in background (non-blocking).

        Args:
            pdf_path: Path to the temporary PDF file
            metadata: Investigation metadata
            archive_url: URL to the archive folder (for user notification)
            thread_ts: Slack thread timestamp (for status updates)
            say: Slack say function (for status updates)
        """
        from src.utils.gdrive_uploader import upload_report_to_gdrive

        try:
            root_folder_id = os.getenv("GDRIVE_ROOT_FOLDER_ID")

            if not root_folder_id:
                logger.warning(
                    "GDRIVE_ROOT_FOLDER_ID not configured - skipping Google Drive upload"
                )
                return

            logger.info("Starting background Google Drive upload...")

            # Upload to Google Drive
            web_view_link = await upload_report_to_gdrive(
                pdf_path=pdf_path, metadata=metadata, root_folder_id=root_folder_id
            )

            if web_view_link:
                logger.info(
                    f"✅ Report successfully archived to Google Drive: {web_view_link}"
                )

                # Optionally notify user of successful archive
                # await say(
                #     thread_ts=thread_ts,
                #     text=f"📁 Report archived to Google Drive: {web_view_link}"
                # )
            else:
                logger.error("❌ Failed to archive report to Google Drive")

        except Exception as e:
            logger.error(f"Background Google Drive upload failed: {str(e)}")
            # Don't notify user of archive failure - investigation is still successful
        finally:
            # Clean up temporary PDF file
            try:
                if os.path.exists(pdf_path):
                    os.unlink(pdf_path)
                    logger.info(f"Cleaned up temporary PDF file: {pdf_path}")
            except Exception as e:
                logger.error(f"Failed to clean up temporary PDF file: {str(e)}")
