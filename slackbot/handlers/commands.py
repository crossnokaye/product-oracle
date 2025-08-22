"""
Slash command handlers for Product Oracle Slackbot

Handles the /investigate command
"""

import asyncio
from typing import Dict, Any
from slack_sdk.errors import SlackApiError

# Import our Oracle client and formatters
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from oracle_client import oracle_client
from formatters import format_investigation_result, format_error_message, format_help_message, format_typing_indicator


async def handle_investigate_command(ack, command: Dict[str, Any], say, logger):
    """
    Handle /investigate slash command.
    
    Usage: /investigate [your question]
    """
    await ack()
    
    try:
        user_id = command.get('user_id')
        query = command.get('text', '').strip()
        channel_id = command.get('channel_id')
        
        logger.info(f"[Commands] /investigate command from user {user_id} in channel {channel_id}")
        
        # Handle empty command
        if not query:
            help_response = {
                "text": "Usage: `/investigate [your question]`",
                "blocks": [
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "*🔍 /investigate command*\n\nUsage: `/investigate [your question]`"
                        }
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "*Examples:*\n• `/investigate What are our top customer pain points?`\n• `/investigate How are users responding to the new feature?`\n• `/investigate What support tickets relate to login issues?`"
                        }
                    }
                ],
                "response_type": "ephemeral"  # Only visible to the user
            }
            await say(**help_response)
            return
        
        # Show initial response (slash commands require immediate acknowledgment)
        initial_response = {
            "text": f"🔍 Investigating: {query}",
            "blocks": [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"🔍 *Starting Investigation*\n\n**Question:** {query}\n\n⏳ This may take a few moments..."
                    }
                }
            ],
            "response_type": "in_channel"  # Visible to everyone in the channel
        }
        await say(**initial_response)
        
        # Call Product Oracle for investigation
        logger.info(f"[Commands] Starting investigation for user {user_id}: {query}")
        result = await oracle_client.investigate(query, user_id)
        
        # Format and send the follow-up response
        formatted_response = format_investigation_result(result, user_id)
        # For slash commands, we want the response visible in channel
        formatted_response["response_type"] = "in_channel"
        
        # Send follow-up message with results
        await say(**formatted_response)
        
        logger.info(f"[Commands] Investigation completed for user {user_id}")
        
    except Exception as e:
        logger.error(f"[Commands] Error handling /investigate command: {str(e)}")
        error_msg = format_error_message(str(e), "slash command processing")
        error_msg["response_type"] = "ephemeral"  # Errors should be private
        await say(**error_msg)


async def handle_help_command(ack, command: Dict[str, Any], say, logger):
    """
    Handle /product-oracle-help slash command (if we add one).
    
    This is optional but could be useful for users.
    """
    await ack()
    
    try:
        logger.info(f"[Commands] Help command from user {command.get('user_id')}")
        
        help_msg = format_help_message()
        help_msg["response_type"] = "ephemeral"  # Help should be private
        
        await say(**help_msg)
        
    except Exception as e:
        logger.error(f"[Commands] Error handling help command: {str(e)}")
        error_msg = format_error_message(str(e), "help command processing")
        error_msg["response_type"] = "ephemeral"
        await say(**error_msg)


# Export handler functions for registration
__all__ = ['handle_investigate_command', 'handle_help_command']
