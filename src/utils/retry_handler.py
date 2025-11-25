"""
Retry Handler Utility for Product Oracle v2

Provides node-level error recovery with automatic retry logic leveraging
LangGraph's checkpoint system for durable execution.

Key Features:
- Automatic error detection and logging
- Checkpoint-based state recovery
- Slack notification integration
- Configurable retry limits per node
- Complete error history tracking
"""

from typing import Dict, Any, Callable
from functools import wraps
from datetime import datetime, timezone
from langchain_core.runnables import RunnableConfig
from langgraph.config import get_stream_writer
import traceback


def with_retry(node_name: str, max_retries: int = 2):
    """
    Decorator to add automatic retry logic to LangGraph nodes.
    
    When a node fails, this decorator:
    1. Logs the error with full traceback
    2. Updates state with error tracking info
    3. Emits Slack notification about the error
    4. Checks retry count
    5. If retries remain: Returns updated state (LangGraph replays from checkpoint)
    6. If retries exhausted: Re-raises the error to stop execution
    
    Args:
        node_name: Name of the node (for tracking and notifications)
        max_retries: Maximum retry attempts (default: 2, means 3 total attempts)
    
    Usage:
        @with_retry(node_name="hubspot_agent", max_retries=2)
        async def hubspot_node(state: OverallState, config: RunnableConfig) -> dict:
            # Node logic here
            pass
    
    Returns:
        Decorated function with retry logic
    """
    
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(state: Dict[str, Any], config: RunnableConfig = None, **kwargs) -> Dict[str, Any]:
            # Initialize retry tracking if needed
            if state.get('retry_count') is None:
                state['retry_count'] = {}
            if state.get('error_history') is None:
                state['error_history'] = []
            
            # Get current retry count for this node
            current_retries = state['retry_count'].get(node_name, 0)
            
            try:
                # Execute the node function (handle both async and sync)
                import asyncio
                if asyncio.iscoroutinefunction(func):
                    result = await func(state, config, **kwargs) if config else await func(state, **kwargs)
                else:
                    result = func(state, config, **kwargs) if config else func(state, **kwargs)
                
                # If successful and we had previous retries, clear them and log recovery
                if current_retries > 0:
                    print(f"\n{'='*60}")
                    print(f"✅ {node_name.upper()} RECOVERED SUCCESSFULLY")
                    print(f"{'='*60}")
                    print(f"Node recovered after {current_retries} retry attempt(s)")
                    print(f"{'='*60}\n")
                    
                    # Emit recovery notification
                    _emit_recovery_notification(node_name, current_retries)
                    
                    # Clear retry count for this node
                    state['retry_count'][node_name] = 0
                    state['last_error'] = None
                
                return result
                
            except Exception as e:
                # Capture error details
                error_type = type(e).__name__
                error_message = str(e)
                error_traceback = traceback.format_exc()
                timestamp = datetime.now(timezone.utc).isoformat()
                
                # Log error details
                print(f"\n{'='*60}")
                print(f"❌ ERROR IN {node_name.upper()}")
                print(f"{'='*60}")
                print(f"Error Type: {error_type}")
                print(f"Error Message: {error_message}")
                print(f"Retry Attempt: {current_retries + 1}/{max_retries + 1}")
                print(f"Timestamp: {timestamp}")
                print(f"\nFull Traceback:")
                print(error_traceback)
                print(f"{'='*60}\n")
                
                # Update error tracking in state
                error_record = {
                    'node': node_name,
                    'error_type': error_type,
                    'message': error_message,
                    'timestamp': timestamp,
                    'retry_attempt': current_retries + 1,
                    'traceback': error_traceback
                }
                
                state['error_history'].append(error_record)
                state['last_error'] = {
                    'node': node_name,
                    'error_type': error_type,
                    'message': error_message,
                    'timestamp': timestamp
                }
                
                # Check if we have retries remaining
                if current_retries < max_retries:
                    # Increment retry count
                    state['retry_count'][node_name] = current_retries + 1
                    
                    print(f"🔄 Retrying {node_name} (attempt {current_retries + 2}/{max_retries + 1})...")
                    
                    # Emit error notification to Slack
                    _emit_error_notification(
                        node_name=node_name,
                        error_type=error_type,
                        error_message=error_message,
                        retry_attempt=current_retries + 1,
                        max_retries=max_retries
                    )
                    
                    # Return updated state - LangGraph will replay from checkpoint
                    # The state update triggers checkpoint save and node re-execution
                    return state
                    
                else:
                    # Retries exhausted
                    print(f"\n❌ {node_name.upper()} FAILED AFTER {max_retries} RETRY ATTEMPTS")
                    print(f"Error will propagate to stop execution\n")
                    
                    # Emit final failure notification
                    _emit_failure_notification(
                        node_name=node_name,
                        error_type=error_type,
                        error_message=error_message,
                        total_attempts=max_retries + 1
                    )
                    
                    # Re-raise the error to stop execution
                    raise
        
        return wrapper
    return decorator


def _emit_error_notification(
    node_name: str,
    error_type: str,
    error_message: str,
    retry_attempt: int,
    max_retries: int
):
    """
    Emit custom stream event for error retry notification.
    
    This gets picked up by investigation_runner to update the Slack progress tracker.
    """
    try:
        writer = get_stream_writer()
        if writer:
            writer({
                'type': 'error_retry',
                'node_name': node_name,
                'error_type': error_type,
                'error_message': error_message[:200],  # Truncate long messages
                'retry_attempt': retry_attempt + 1,  # Human-readable (1-indexed)
                'max_retries': max_retries + 1,
                'timestamp': datetime.now(timezone.utc).isoformat()
            })
            print(f"[RETRY HANDLER] Emitted error_retry event for {node_name}")
    except Exception as e:
        print(f"Warning: Could not emit error notification: {e}")


def _emit_recovery_notification(node_name: str, retry_count: int):
    """
    Emit custom stream event for successful recovery.
    """
    try:
        writer = get_stream_writer()
        if writer:
            writer({
                'type': 'error_recovery',
                'node_name': node_name,
                'retry_count': retry_count,
                'timestamp': datetime.now(timezone.utc).isoformat()
            })
            print(f"[RETRY HANDLER] Emitted error_recovery event for {node_name}")
    except Exception as e:
        print(f"Warning: Could not emit recovery notification: {e}")


def _emit_failure_notification(
    node_name: str,
    error_type: str,
    error_message: str,
    total_attempts: int
):
    """
    Emit custom stream event for final failure after exhausting retries.
    """
    try:
        writer = get_stream_writer()
        if writer:
            writer({
                'type': 'error_final_failure',
                'node_name': node_name,
                'error_type': error_type,
                'error_message': error_message[:200],  # Truncate long messages
                'total_attempts': total_attempts,
                'timestamp': datetime.now(timezone.utc).isoformat()
            })
            print(f"[RETRY HANDLER] Emitted error_final_failure event for {node_name}")
    except Exception as e:
        print(f"Warning: Could not emit failure notification: {e}")
