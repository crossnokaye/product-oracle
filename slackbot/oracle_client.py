"""
Product Oracle API Client for Slackbot Integration

This client provides a clean interface between the Slackbot and the existing
Product Oracle v2 system, using the functions defined in src/main.py
"""

import sys
import os
import asyncio
from pathlib import Path
from typing import Optional, Dict, Any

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


class OracleClient:
    """
    Client for interfacing with Product Oracle v2 investigation system.
    
    This provides a clean abstraction layer between Slack interactions
    and the core Product Oracle functionality.
    """
    
    def __init__(self):
        """Initialize the Oracle client"""
        self.active_investigations: Dict[str, str] = {}  # user_id -> thread_id mapping
        print("[OracleClient] Initialized")
    
    async def investigate(self, query: str, user_id: str) -> str:
        """
        Run a single investigation for a user query.
        
        Args:
            query: The investigation question from the user
            user_id: Slack user ID for thread tracking
            
        Returns:
            str: The investigation results or error message
        """
        try:
            print(f"[OracleClient] Starting investigation for user {user_id}: {query}")
            
            # Call the Product Oracle investigation function
            result = await run_investigation(query)
            
            if result:
                print(f"[OracleClient] Investigation completed successfully")
                return result
            else:
                print(f"[OracleClient] Investigation completed but no results returned")
                return "Investigation completed, but no specific insights were found. Please try rephrasing your question or being more specific."
                
        except Exception as e:
            error_msg = f"Investigation failed: {str(e)}"
            print(f"[OracleClient] ERROR: {error_msg}")
            return f"❌ Sorry, the investigation encountered an error: {str(e)}"
    
    async def investigate_with_streaming(self, query: str, user_id: str, progress_callback=None):
        """
        Run investigation with streaming progress updates.
        
        Args:
            query: The investigation question from the user
            user_id: Slack user ID for thread tracking
            progress_callback: Optional callback for progress updates
            
        Returns:
            str: The final investigation results
        """
        try:
            print(f"[OracleClient] Starting streaming investigation for user {user_id}: {query}")
            
            # For now, use the basic investigation function
            # In Phase 2, we'll implement proper streaming with progress callbacks
            result = await run_investigation(query)
            
            if result:
                print(f"[OracleClient] Streaming investigation completed")
                return result
            else:
                return "Investigation completed, but no specific insights were found."
                
        except Exception as e:
            error_msg = f"Streaming investigation failed: {str(e)}"
            print(f"[OracleClient] ERROR: {error_msg}")
            return f"❌ Investigation error: {str(e)}"
    
    async def resume_investigation_for_user(self, user_id: str, user_input: str) -> str:
        """
        Resume an interrupted investigation with user input.
        
        Args:
            user_id: Slack user ID
            user_input: User's input to resume the investigation
            
        Returns:
            str: The investigation results or error message
        """
        try:
            # Get the thread ID for this user
            thread_id = self.active_investigations.get(user_id)
            if not thread_id:
                return "❌ No active investigation found to resume. Please start a new investigation."
            
            print(f"[OracleClient] Resuming investigation for user {user_id}, thread {thread_id}")
            
            # Resume the investigation
            result = await resume_investigation(thread_id, user_input)
            
            if result and result.get("final_report"):
                # Clear the active investigation since it's complete
                self.active_investigations.pop(user_id, None)
                final_report = result["final_report"]
                if isinstance(final_report, list) and final_report:
                    return final_report[0]
                else:
                    return final_report
            else:
                return "Investigation resumed, but waiting for additional input."
                
        except Exception as e:
            error_msg = f"Resume investigation failed: {str(e)}"
            print(f"[OracleClient] ERROR: {error_msg}")
            return f"❌ Error resuming investigation: {str(e)}"
    
    def track_investigation(self, user_id: str, thread_id: str):
        """
        Track an active investigation for a user.
        
        Args:
            user_id: Slack user ID
            thread_id: Investigation thread ID
        """
        self.active_investigations[user_id] = thread_id
        print(f"[OracleClient] Tracking investigation {thread_id} for user {user_id}")
    
    def get_active_investigation(self, user_id: str) -> Optional[str]:
        """
        Get the active investigation thread ID for a user.
        
        Args:
            user_id: Slack user ID
            
        Returns:
            str or None: Thread ID if active investigation exists
        """
        return self.active_investigations.get(user_id)
    
    def clear_investigation(self, user_id: str):
        """
        Clear the active investigation for a user.
        
        Args:
            user_id: Slack user ID
        """
        thread_id = self.active_investigations.pop(user_id, None)
        if thread_id:
            print(f"[OracleClient] Cleared investigation {thread_id} for user {user_id}")


# Create a singleton instance for use throughout the application
oracle_client = OracleClient()
