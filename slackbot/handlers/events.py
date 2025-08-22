"""
Event handlers for Product Oracle Slackbot

Handles app home, assistant events, and other Slack events
"""

import asyncio
from typing import Dict, Any
from slack_sdk.errors import SlackApiError

# Import our formatters
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from formatters import format_welcome_message, format_error_message


async def handle_app_home_opened(event: Dict[str, Any], client, logger):
    """
    Handle app_home_opened event.
    
    This is triggered when a user opens the App Home tab.
    """
    try:
        user_id = event.get('user')
        tab = event.get('tab')  # 'home', 'messages', etc.
        
        logger.info(f"[Events] App home opened by user {user_id}, tab: {tab}")
        
        # Only update home tab, not messages tab
        if tab == 'home':
            welcome_view = format_welcome_message()
            
            # Publish view to home tab
            await client.views_publish(
                user_id=user_id,
                view={
                    "type": "home",
                    "blocks": welcome_view["blocks"]
                }
            )
            
            logger.info(f"[Events] Published home view for user {user_id}")
        
    except SlackApiError as e:
        logger.error(f"[Events] Slack API error in app_home_opened: {e.response['error']}")
    except Exception as e:
        logger.error(f"[Events] Error handling app_home_opened: {str(e)}")


async def handle_assistant_thread_started(event: Dict[str, Any], say, logger):
    """
    Handle assistant_thread_started event.
    
    This is for AI assistant functionality (Phase 2+).
    """
    try:
        user_id = event.get('user')
        logger.info(f"[Events] Assistant thread started by user {user_id}")
        
        # For Phase 1, provide a simple response
        welcome_msg = {
            "text": "🔮 Product Oracle Assistant",
            "blocks": [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": "*🔮 Product Oracle Assistant*\n\nI'm here to help you investigate product insights! Ask me questions about customers, features, or issues."
                    }
                },
                {
                    "type": "section", 
                    "text": {
                        "type": "mrkdwn",
                        "text": "*Quick start:*\n• What are our top customer pain points?\n• How are users responding to the new feature?\n• What support tickets need attention?"
                    }
                }
            ]
        }
        
        await say(**welcome_msg)
        
    except Exception as e:
        logger.error(f"[Events] Error handling assistant_thread_started: {str(e)}")


async def handle_assistant_thread_context_changed(event: Dict[str, Any], logger):
    """
    Handle assistant_thread_context_changed event.
    
    This is for AI assistant functionality (Phase 2+).
    """
    try:
        user_id = event.get('user')
        logger.info(f"[Events] Assistant thread context changed for user {user_id}")
        
        # For Phase 1, just log the event
        # In Phase 2+, we can use this to track context changes
        
    except Exception as e:
        logger.error(f"[Events] Error handling assistant_thread_context_changed: {str(e)}")


async def handle_message_im(message: Dict[str, Any], say, ack, logger):
    """
    Handle message.im events (direct messages).
    
    Note: This overlaps with direct message handling in messages.py,
    but is included for completeness with assistant functionality.
    """
    await ack()
    
    try:
        user_id = message.get('user')
        text = message.get('text', '').strip()
        
        # Skip if this is a bot message or empty
        if message.get('bot_id') or not text:
            return
            
        logger.info(f"[Events] IM message from user {user_id}: {text}")
        
        # For Phase 1, we'll let the main message handler deal with this
        # This handler is mainly for assistant thread functionality in Phase 2+
        
    except Exception as e:
        logger.error(f"[Events] Error handling message.im: {str(e)}")


# Export handler functions for registration
__all__ = [
    'handle_app_home_opened',
    'handle_assistant_thread_started', 
    'handle_assistant_thread_context_changed',
    'handle_message_im'
]
