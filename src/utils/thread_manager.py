"""
Thread Manager for Product Oracle Slack Bot
Manages active investigations and thread state for concurrent execution.
"""

import asyncio
import logging
from typing import Dict, Optional, Set
from datetime import datetime
from src.utils.debug_logger import DebugLogger

logger = logging.getLogger(__name__)


class ThreadManager:
    """
    Manages active investigations and thread state.
    Tracks which threads have active investigations and handles user input routing.
    """
    
    def __init__(self):
        """Initialize the thread manager with empty tracking structures"""
        # Track active investigations by thread_ts
        self.active_investigations: Dict[str, asyncio.Event] = {}
        
        # Queue for user inputs per thread
        self.user_inputs: Dict[str, asyncio.Queue] = {}
        
        # Set of threads waiting for user input
        self.waiting_for_input: Set[str] = set()
        
        # Track investigation start times for timeout handling
        self.investigation_start_times: Dict[str, datetime] = {}
        
        logger.info("ThreadManager initialized")
    
    def start_investigation(self, thread_ts: str) -> None:
        """
        Register a new investigation.
        
        Args:
            thread_ts: Slack thread timestamp
        """
        if thread_ts in self.active_investigations:
            logger.warning(f"Investigation already active for thread {thread_ts}")
            return
        
        # Create event and queue for this investigation
        self.active_investigations[thread_ts] = asyncio.Event()
        self.user_inputs[thread_ts] = asyncio.Queue()
        self.investigation_start_times[thread_ts] = datetime.now()
        
        logger.info(f"Started investigation for thread {thread_ts}")
    
    def mark_waiting_for_input(self, thread_ts: str) -> None:
        """
        Mark a thread as waiting for user input.
        
        Args:
            thread_ts: Slack thread timestamp
        """
        if thread_ts not in self.active_investigations:
            logger.error(f"No active investigation for thread {thread_ts}")
            DebugLogger.log("ERROR", thread_ts, "Cannot mark waiting - no active investigation")
            return
        
        self.waiting_for_input.add(thread_ts)
        DebugLogger.log("THREAD_MGR", thread_ts, "🚦 MARKED AS WAITING FOR INPUT", {
            "active_investigations": len(self.active_investigations),
            "threads_waiting": len(self.waiting_for_input)
        })
        logger.info(f"Thread {thread_ts} is now waiting for user input")
    
    def is_waiting_for_input(self, thread_ts: str) -> bool:
        """
        Check if a thread is waiting for user input.
        
        Args:
            thread_ts: Slack thread timestamp
            
        Returns:
            True if the thread is waiting for input, False otherwise
        """
        return thread_ts in self.waiting_for_input
    
    def is_investigation_active(self, thread_ts: str) -> bool:
        """
        Check if a thread has an active investigation.
        
        Args:
            thread_ts: Slack thread timestamp
            
        Returns:
            True if investigation is active, False otherwise
        """
        return thread_ts in self.active_investigations
    
    async def provide_user_input(self, thread_ts: str, user_input: str) -> None:
        """
        Provide user input to a waiting investigation.
        
        Args:
            thread_ts: Slack thread timestamp
            user_input: The user's input text
        """
        DebugLogger.log("THREAD_MGR", thread_ts, f"🎯 PROVIDE_USER_INPUT CALLED", {
            "input_preview": user_input[:100] if len(user_input) > 100 else user_input,
            "input_length": len(user_input),
            "user_inputs_exists": thread_ts in self.user_inputs,
            "was_waiting": thread_ts in self.waiting_for_input,
            "active_investigation_exists": thread_ts in self.active_investigations
        })
        
        if thread_ts not in self.user_inputs:
            logger.error(f"❌ No input queue for thread {thread_ts}")
            DebugLogger.log("ERROR", thread_ts, "Cannot provide input - no queue exists", {
                "available_queues": list(self.user_inputs.keys())
            })
            return
        
        DebugLogger.log_queue_operation(thread_ts, "PUT", user_input)
        
        # Add input to the queue
        await self.user_inputs[thread_ts].put(user_input)
        DebugLogger.log("THREAD_MGR", thread_ts, "✅ User input queued successfully", {
            "input_preview": user_input[:100] if len(user_input) > 100 else user_input,
            "was_waiting": thread_ts in self.waiting_for_input,
            "queue_size_after": self.user_inputs[thread_ts].qsize()
        })
        
        # Remove from waiting set
        was_waiting_before = thread_ts in self.waiting_for_input
        self.waiting_for_input.discard(thread_ts)
        DebugLogger.log("THREAD_MGR", thread_ts, f"🚦 Updated waiting status: {was_waiting_before} → {thread_ts in self.waiting_for_input}")
        
        # Signal that input is available
        if thread_ts in self.active_investigations:
            self.active_investigations[thread_ts].set()
            DebugLogger.log("THREAD_MGR", thread_ts, "🔔 Event signaled - input available")
        else:
            DebugLogger.log("ERROR", thread_ts, "❌ Cannot signal event - no active investigation", {
                "active_investigations": list(self.active_investigations.keys())
            })
        
        logger.info(f"Provided input for thread {thread_ts}: {user_input[:50]}...")
    
    async def wait_for_input(self, thread_ts: str, timeout: Optional[float] = None) -> str:
        """
        Wait for user input (blocks until available).
        
        Args:
            thread_ts: Slack thread timestamp
            timeout: Optional timeout in seconds
            
        Returns:
            The user's input text
            
        Raises:
            ValueError: If no investigation exists for the thread
            asyncio.TimeoutError: If timeout is reached
        """
        if thread_ts not in self.user_inputs:
            DebugLogger.log("ERROR", thread_ts, "Cannot wait for input - no queue exists")
            raise ValueError(f"No investigation for thread {thread_ts}")
        
        # Clear the event
        if thread_ts in self.active_investigations:
            self.active_investigations[thread_ts].clear()
        
        try:
            DebugLogger.log_queue_operation(thread_ts, "WAITING")
            
            # Wait for input with optional timeout
            if timeout:
                DebugLogger.log("THREAD_MGR", thread_ts, f"Waiting for input with timeout: {timeout}s")
                user_input = await asyncio.wait_for(
                    self.user_inputs[thread_ts].get(),
                    timeout=timeout
                )
            else:
                DebugLogger.log("THREAD_MGR", thread_ts, "Waiting for input (no timeout)")
                user_input = await self.user_inputs[thread_ts].get()
            
            DebugLogger.log_queue_operation(thread_ts, "GET", user_input)
            DebugLogger.log("THREAD_MGR", thread_ts, "✅ Successfully retrieved user input from queue", {
                "input_length": len(user_input),
                "input_preview": user_input[:100] if len(user_input) > 100 else user_input
            })
            
            logger.info(f"Retrieved input for thread {thread_ts}: {user_input[:50]}...")
            return user_input
            
        except asyncio.TimeoutError:
            logger.warning(f"Timeout waiting for input on thread {thread_ts}")
            DebugLogger.log("ERROR", thread_ts, f"⏱️ TIMEOUT waiting for input (timeout: {timeout}s)")
            raise
    
    def complete_investigation(self, thread_ts: str) -> None:
        """
        Clean up a completed investigation.
        
        Args:
            thread_ts: Slack thread timestamp
        """
        # Remove from all tracking structures
        self.active_investigations.pop(thread_ts, None)
        self.user_inputs.pop(thread_ts, None)
        self.waiting_for_input.discard(thread_ts)
        self.investigation_start_times.pop(thread_ts, None)
        
        logger.info(f"Completed and cleaned up investigation for thread {thread_ts}")
    
    def get_active_investigation_count(self) -> int:
        """
        Get the number of currently active investigations.
        
        Returns:
            Number of active investigations
        """
        return len(self.active_investigations)
    
    def get_active_threads(self) -> list:
        """
        Get list of all active investigation thread IDs.
        
        Returns:
            List of thread timestamps with active investigations
        """
        return list(self.active_investigations.keys())
    
    def get_investigation_duration(self, thread_ts: str) -> Optional[float]:
        """
        Get how long an investigation has been running.
        
        Args:
            thread_ts: Slack thread timestamp
            
        Returns:
            Duration in seconds, or None if investigation not found
        """
        if thread_ts not in self.investigation_start_times:
            return None
        
        start_time = self.investigation_start_times[thread_ts]
        duration = (datetime.now() - start_time).total_seconds()
        return duration
    
    def cleanup_stale_investigations(self, max_duration_seconds: float = 3600) -> list:
        """
        Clean up investigations that have been running too long.
        
        Args:
            max_duration_seconds: Maximum allowed duration in seconds (default 1 hour)
            
        Returns:
            List of thread_ts that were cleaned up
        """
        cleaned = []
        
        for thread_ts in list(self.active_investigations.keys()):
            duration = self.get_investigation_duration(thread_ts)
            if duration and duration > max_duration_seconds:
                logger.warning(f"Cleaning up stale investigation for thread {thread_ts} (duration: {duration}s)")
                self.complete_investigation(thread_ts)
                cleaned.append(thread_ts)
        
        if cleaned:
            logger.info(f"Cleaned up {len(cleaned)} stale investigations")
        
        return cleaned
