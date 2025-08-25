"""
Investigation State Manager for Slack Integration
Handles paused investigations waiting for user input via Slack
"""

import json
import asyncio
from typing import Dict, Optional, Any
from datetime import datetime, timedelta
from langchain_core.messages import HumanMessage

class InvestigationManager:
    """Manages investigation states for Slack-based human-in-the-loop interactions"""
    
    def __init__(self):
        # Store active investigations by thread_ts
        self.active_investigations: Dict[str, Dict[str, Any]] = {}
        
    def store_investigation(
        self, 
        thread_ts: str,
        channel_id: str,
        user_id: str,
        checkpoint_id: str,
        state: Dict[str, Any],
        waiting_for: str,
        context: Optional[Dict[str, Any]] = None
    ) -> None:
        """Store investigation state when paused for user input"""
        self.active_investigations[thread_ts] = {
            "channel_id": channel_id,
            "user_id": user_id,
            "checkpoint_id": checkpoint_id,
            "state": state,
            "waiting_for": waiting_for,
            "context": context or {},
            "created_at": datetime.now().isoformat(),
            "status": "waiting_for_input"
        }
        print(f"[InvestigationManager] Stored investigation for thread {thread_ts}, waiting for: {waiting_for}")
    
    def get_investigation(self, thread_ts: str) -> Optional[Dict[str, Any]]:
        """Retrieve investigation state by thread timestamp"""
        return self.active_investigations.get(thread_ts)
    
    def remove_investigation(self, thread_ts: str) -> None:
        """Remove completed or cancelled investigation"""
        if thread_ts in self.active_investigations:
            del self.active_investigations[thread_ts]
            print(f"[InvestigationManager] Removed investigation for thread {thread_ts}")
    
    def is_waiting_for_input(self, thread_ts: str) -> bool:
        """Check if investigation is waiting for user input"""
        investigation = self.get_investigation(thread_ts)
        return investigation is not None and investigation.get("status") == "waiting_for_input"
    
    def update_with_user_response(self, thread_ts: str, user_response: str) -> Optional[Dict[str, Any]]:
        """Update investigation state with user response"""
        investigation = self.get_investigation(thread_ts)
        if not investigation:
            return None
            
        # Add user response as HumanMessage to the state
        if "messages" not in investigation["state"]:
            investigation["state"]["messages"] = []
        
        investigation["state"]["messages"].append(
            HumanMessage(content=user_response)
        )
        
        # Update status
        investigation["status"] = "ready_to_resume"
        investigation["user_response"] = user_response
        investigation["responded_at"] = datetime.now().isoformat()
        
        print(f"[InvestigationManager] Updated investigation with user response for thread {thread_ts}")
        return investigation
    
    def cleanup_old_investigations(self, hours: int = 24) -> int:
        """Remove investigations older than specified hours"""
        cutoff = datetime.now() - timedelta(hours=hours)
        threads_to_remove = []
        
        for thread_ts, investigation in self.active_investigations.items():
            created_at = datetime.fromisoformat(investigation["created_at"])
            if created_at < cutoff:
                threads_to_remove.append(thread_ts)
        
        for thread_ts in threads_to_remove:
            self.remove_investigation(thread_ts)
        
        return len(threads_to_remove)
    
    def get_all_active(self) -> Dict[str, Dict[str, Any]]:
        """Get all active investigations"""
        return self.active_investigations.copy()

# Global instance for the application
investigation_manager = InvestigationManager()
