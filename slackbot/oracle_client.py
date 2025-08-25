"""
Product Oracle API Client for Slackbot Integration

This client provides a clean interface between the Slackbot and the existing
Product Oracle v2 system, handling human-in-the-loop interrupts through Slack.
"""

import sys
import os
import asyncio
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
from langchain_core.messages import HumanMessage
import uuid

# Add the parent directory to the path so we can import from src/
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

try:
    from src.main import run_investigation, stream_investigation, resume_investigation
    print("[OracleClient] Successfully imported Product Oracle functions")
except ImportError as e:
    print(f"[OracleClient] ERROR: Failed to import Product Oracle functions: {e}")
    print("[OracleClient] Make sure you're running from the project root directory")
    raise

from slackbot.investigation_manager import investigation_manager


class OracleClient:
    """
    Client for interfacing with Product Oracle v2 investigation system.
    
    This handles human-in-the-loop interrupts by pausing investigations
    and resuming them when users respond via Slack.
    """
    
    def __init__(self):
        """Initialize the Oracle client"""
        print("[OracleClient] Initialized with interrupt handling")
    
    async def investigate(
        self, 
        query: str, 
        user_id: str, 
        channel_id: str,
        thread_ts: Optional[str] = None
    ) -> Tuple[str, Optional[str], Optional[Dict]]:
        """
        Run an investigation with human-in-the-loop support via Slack.
        
        Args:
            query: The investigation question from the user
            user_id: Slack user ID
            channel_id: Slack channel ID
            thread_ts: Optional thread timestamp for threading
            
        Returns:
            Tuple of (message, thread_ts, interrupt_data)
            - message: Status message or results
            - thread_ts: Thread timestamp if investigation is paused
            - interrupt_data: Interrupt information if paused for input
        """
        try:
            print(f"[OracleClient] Starting investigation for user {user_id}: {query}")
            
            # Create a checkpoint ID for this investigation
            checkpoint_id = str(uuid.uuid4())
            
            # Call the Product Oracle investigation function
            # We'll use 'interactive' mode to preserve interrupts
            result = await run_investigation(
                query=query,
                execution_context="interactive",  # Keep interrupts active
                checkpoint_id=checkpoint_id
            )
            
            # Check if we hit an interrupt
            if isinstance(result, dict) and result.get("interrupt"):
                print(f"[OracleClient] Investigation paused for user input")
                
                # Store the investigation state
                investigation_manager.store_investigation(
                    thread_ts=thread_ts or checkpoint_id,
                    channel_id=channel_id,
                    user_id=user_id,
                    checkpoint_id=checkpoint_id,
                    state=result.get("state", {}),
                    waiting_for=result.get("waiting_for", "user_input"),
                    context=result.get("context", {})
                )
                
                # Format the interrupt message for Slack
                interrupt_msg = self._format_interrupt_message(result)
                
                return (
                    interrupt_msg,
                    thread_ts or checkpoint_id,
                    result
                )
            
            # Investigation completed without interrupts
            if result:
                print(f"[OracleClient] Investigation completed successfully")
                return (result, None, None)
            else:
                print(f"[OracleClient] Investigation completed but no results returned")
                return (
                    "Investigation completed, but no specific insights were found.",
                    None,
                    None
                )
                
        except Exception as e:
            error_msg = f"Investigation failed: {str(e)}"
            print(f"[OracleClient] ERROR: {error_msg}")
            return (f"❌ Sorry, the investigation encountered an error: {str(e)}", None, None)
    
    async def resume_with_response(
        self,
        thread_ts: str,
        user_response: str
    ) -> Tuple[str, Optional[str], Optional[Dict]]:
        """
        Resume an investigation with user's response.
        
        Args:
            thread_ts: Thread timestamp identifying the investigation
            user_response: User's response to the interrupt
            
        Returns:
            Tuple of (message, thread_ts, interrupt_data)
        """
        try:
            # Get the stored investigation
            investigation = investigation_manager.get_investigation(thread_ts)
            if not investigation:
                return (
                    "❌ No active investigation found for this thread. Please start a new investigation.",
                    None,
                    None
                )
            
            print(f"[OracleClient] Resuming investigation {thread_ts} with user response")
            
            # Update the investigation with user response
            investigation_manager.update_with_user_response(thread_ts, user_response)
            
            # Resume the investigation with the updated state
            checkpoint_id = investigation["checkpoint_id"]
            updated_state = investigation["state"]
            
            # Add user response to messages
            if "messages" not in updated_state:
                updated_state["messages"] = []
            updated_state["messages"].append(HumanMessage(content=user_response))
            
            # Resume investigation
            result = await resume_investigation(
                checkpoint_id=checkpoint_id,
                state=updated_state
            )
            
            # Check if we hit another interrupt
            if isinstance(result, dict) and result.get("interrupt"):
                print(f"[OracleClient] Investigation paused again for user input")
                
                # Update the stored investigation
                investigation_manager.store_investigation(
                    thread_ts=thread_ts,
                    channel_id=investigation["channel_id"],
                    user_id=investigation["user_id"],
                    checkpoint_id=checkpoint_id,
                    state=result.get("state", {}),
                    waiting_for=result.get("waiting_for", "user_input"),
                    context=result.get("context", {})
                )
                
                interrupt_msg = self._format_interrupt_message(result)
                return (interrupt_msg, thread_ts, result)
            
            # Investigation completed
            investigation_manager.remove_investigation(thread_ts)
            
            if result:
                print(f"[OracleClient] Investigation completed after resumption")
                return (result, None, None)
            else:
                return (
                    "Investigation completed, but no specific insights were found.",
                    None,
                    None
                )
                
        except Exception as e:
            error_msg = f"Resume failed: {str(e)}"
            print(f"[OracleClient] ERROR: {error_msg}")
            return (f"❌ Error resuming investigation: {str(e)}", None, None)
    
    def _format_interrupt_message(self, interrupt_data: Dict) -> str:
        """Format interrupt data into a user-friendly Slack message"""
        waiting_for = interrupt_data.get("waiting_for", "user_input")
        context = interrupt_data.get("context", {})
        
        if waiting_for == "context_clarification":
            questions = context.get("questions", [])
            if questions:
                msg = "📋 **I need some additional context to proceed:**\n\n"
                for i, q in enumerate(questions, 1):
                    msg += f"{i}. {q}\n"
                msg += "\nPlease provide your response in this thread."
            else:
                msg = "📋 Please provide additional context to help me understand your investigation request better."
        
        elif waiting_for == "plan_approval":
            plan = context.get("plan", "")
            msg = f"📝 **Investigation Plan Ready for Review:**\n\n{plan}\n\n"
            msg += "Please respond with:\n"
            msg += "• 'approve' or 'looks good' to proceed\n"
            msg += "• Or provide specific changes you'd like to make"
        
        elif waiting_for == "report_approval":
            msg = "✅ **Investigation Complete!**\n\n"
            msg += "The investigation has been completed. Would you like to:\n"
            msg += "• Approve the findings\n"
            msg += "• Request modifications\n"
            msg += "• Ask follow-up questions\n\n"
            msg += "Please respond in this thread."
        
        else:
            msg = f"💬 **Input Needed:**\n\n{context.get('message', 'Please provide your input to continue the investigation.')}"
        
        return msg
    
    def get_active_investigations(self) -> Dict[str, Dict[str, Any]]:
        """Get all active investigations waiting for input"""
        return investigation_manager.get_all_active()
    
    def cancel_investigation(self, thread_ts: str) -> bool:
        """Cancel an active investigation"""
        investigation = investigation_manager.get_investigation(thread_ts)
        if investigation:
            investigation_manager.remove_investigation(thread_ts)
            print(f"[OracleClient] Cancelled investigation {thread_ts}")
            return True
        return False


# Create a singleton instance for use throughout the application
oracle_client = OracleClient()
