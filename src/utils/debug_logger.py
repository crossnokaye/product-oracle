"""
Debug Logger for Slack Bot Investigation System
Provides comprehensive logging for tracking the interrupt/resume flow
"""

from datetime import datetime
from typing import Optional, Any
import json


class DebugLogger:
    """Centralized debug logging for tracking investigation flow"""
    
    # ANSI color codes for terminal output
    COLORS = {
        'SLACK_BOT': '\033[94m',      # Blue
        'THREAD_MGR': '\033[93m',     # Yellow
        'INVESTIGATION': '\033[92m',   # Green
        'INTERRUPT': '\033[95m',       # Magenta
        'RESUME': '\033[96m',          # Cyan
        'ERROR': '\033[91m',           # Red
        'RESET': '\033[0m'             # Reset
    }
    
    @staticmethod
    def log(component: str, thread_ts: str, event: str, details: Optional[Any] = None, lg_thread_id: Optional[str] = None):
        """
        Log an event with consistent formatting and color coding
        
        Args:
            component: Component name (SLACK_BOT, THREAD_MGR, INVESTIGATION, INTERRUPT, RESUME, ERROR)
            thread_ts: Slack thread timestamp
            event: Description of the event
            details: Additional details (will be JSON formatted if dict/list)
            lg_thread_id: LangGraph thread ID (optional)
        """
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        
        # Get color for component
        color = DebugLogger.COLORS.get(component, '')
        reset = DebugLogger.COLORS['RESET']
        
        # Format thread info
        thread_info = f"[{thread_ts[:10]}...]" if thread_ts else "[NO_THREAD]"
        if lg_thread_id:
            thread_info += f"[{lg_thread_id[:8]}...]"
        
        # Format details
        details_str = ""
        if details is not None:
            if isinstance(details, (dict, list)):
                try:
                    details_str = f"\n    └─ {json.dumps(details, indent=6, default=str)}"
                except:
                    details_str = f"\n    └─ {str(details)}"
            else:
                details_str = f" | {details}"
        
        # Print with color
        print(f"{color}[{timestamp}] [{component}] {thread_info} {event}{details_str}{reset}")
    
    @staticmethod
    def log_separator(title: str = ""):
        """Print a separator line for visual clarity"""
        separator = "=" * 80
        if title:
            print(f"\n{separator}\n{title.center(80)}\n{separator}")
        else:
            print(f"\n{separator}")
    
    @staticmethod
    def log_interrupt_data(thread_ts: str, interrupt_data: Any):
        """Special formatting for interrupt data"""
        DebugLogger.log("INTERRUPT", thread_ts, "🔔 INTERRUPT DETECTED")
        
        if hasattr(interrupt_data, 'value'):
            value = interrupt_data.value
            if isinstance(value, dict):
                if "questions" in value:
                    DebugLogger.log("INTERRUPT", thread_ts, "Type: CONTEXT_CLARIFICATION", {
                        "questions": value.get("questions", []),
                        "message": value.get("message", "")[:100] + "..." if len(value.get("message", "")) > 100 else value.get("message", "")
                    })
                elif "plan" in value:
                    DebugLogger.log("INTERRUPT", thread_ts, "Type: PLAN_APPROVAL", {
                        "plan_preview": value.get("plan", "")[:200] + "..." if len(value.get("plan", "")) > 200 else value.get("plan", ""),
                        "agents": value.get("selected_agents", [])
                    })
                else:
                    DebugLogger.log("INTERRUPT", thread_ts, "Type: UNKNOWN", {"value": str(value)[:200]})
        else:
            DebugLogger.log("INTERRUPT", thread_ts, "Raw interrupt data", str(interrupt_data)[:200])
    
    @staticmethod
    def log_state_transition(thread_ts: str, from_state: str, to_state: str, trigger: str = ""):
        """Log state transitions"""
        DebugLogger.log("INVESTIGATION", thread_ts, f"STATE TRANSITION: {from_state} → {to_state}", {
            "trigger": trigger
        } if trigger else None)
    
    @staticmethod
    def log_queue_operation(thread_ts: str, operation: str, data: Optional[str] = None):
        """Log queue operations for debugging async flow"""
        if operation == "PUT":
            DebugLogger.log("THREAD_MGR", thread_ts, f"📥 QUEUE PUT", {
                "data_preview": data[:100] if data and len(data) > 100 else data
            })
        elif operation == "GET":
            DebugLogger.log("THREAD_MGR", thread_ts, f"📤 QUEUE GET", {
                "data_preview": data[:100] if data and len(data) > 100 else data
            })
        elif operation == "WAITING":
            DebugLogger.log("THREAD_MGR", thread_ts, "⏳ QUEUE WAITING for user input")
        else:
            DebugLogger.log("THREAD_MGR", thread_ts, f"Queue operation: {operation}", data)
    
    @staticmethod
    def log_error(component: str, thread_ts: str, error: Exception, context: str = ""):
        """Log errors with full context"""
        DebugLogger.log("ERROR", thread_ts, f"❌ ERROR in {component}", {
            "context": context,
            "error_type": type(error).__name__,
            "error_message": str(error)
        })
