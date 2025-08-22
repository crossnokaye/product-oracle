"""
Message handlers for Product Oracle Slackbot

Handles direct messages and app mentions
"""

import asyncio
from typing import Dict, Any
from slack_bolt.async_app import AsyncApp
from slack_sdk.errors import SlackApiError

# Import our Oracle client and formatters
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from oracle_client import oracle_client
from formatters import format_investigation_result, format_error_message, format_help_message, format_typing_indicator


async def handle_direct_messages(message: Dict[str, Any], say, ack, logger):
    """
    Handle direct messages to the bot.
    
    This is the primary interface for users to interact with Product Oracle.
    """
    await ack()
    
    try:
        user_id = message.get('user')
        user_query = message.get('text', '').strip()
        
        logger.info(f"[Messages] Direct message from user {user_id}: {user_query}")
        
        # Handle empty messages
        if not user_query:
            await say("Hi! Please ask me a question about your product data. For example: 'What are our top customer pain points?'")
            return
        
        # Handle help requests
        if user_query.lower() in ['help', 'info', 'what can you do', 'how do i use this']:
            help_msg = format_help_message()
            await say(**help_msg)
            return
        
        # Show typing indicator
        typing_msg = format_typing_indicator()
        await say(typing_msg)
        
        # Call Product Oracle for investigation
        logger.info(f"[Messages] Starting investigation for user {user_id}")
        result = await oracle_client.investigate(user_query, user_id)
        
        # Format and send the response
        formatted_response = format_investigation_result(result, user_id)
        await say(**formatted_response)
        
        logger.info(f"[Messages] Investigation completed for user {user_id}")
        
    except Exception as e:
        logger.error(f"[Messages] Error handling direct message: {str(e)}")
        error_msg = format_error_message(str(e), "message processing")
        await say(**error_msg)


async def handle_app_mentions(message: Dict[str, Any], say, ack, logger):
    """
    Handle @product-oracle mentions in channels.
    
    This allows users to invoke the bot in channels by mentioning it.
    """
    await ack()
    
    try:
        user_id = message.get('user')
        text = message.get('text', '').strip()
        channel_id = message.get('channel')
        
        logger.info(f"[Messages] App mention from user {user_id} in channel {channel_id}")
        
        # Extract the query by removing the mention
        # The text will include "<@BOTID>" at the start
        query_parts = text.split('>', 1)
        if len(query_parts) > 1:
            user_query = query_parts[1].strip()
        else:
            user_query = ""
        
        # Handle empty mentions
        if not user_query:
            await say(f"Hi <@{user_id}>! Ask me a question about your product data. For example: '@product-oracle What are our top customer pain points?'")
            return
        
        # Handle help requests
        if user_query.lower() in ['help', 'info', 'what can you do']:
            help_msg = format_help_message()
            await say(**help_msg)
            return
        
        # Show typing indicator with mention
        await say(f"<@{user_id}> {format_typing_indicator()}")
        
        # Call Product Oracle for investigation
        logger.info(f"[Messages] Starting investigation for mention by user {user_id}")
        result = await oracle_client.investigate(user_query, user_id)
        
        # Format and send the response with mention
        formatted_response = format_investigation_result(result, user_id)
        # Add user mention to the response
        formatted_response['text'] = f"<@{user_id}> {formatted_response['text']}"
        if 'blocks' in formatted_response:
            # Add mention to the first block
            first_block = formatted_response['blocks'][0]
            if first_block['type'] == 'section':
                first_block['text']['text'] = f"<@{user_id}> {first_block['text']['text']}"
        
        await say(**formatted_response)
        
        logger.info(f"[Messages] Investigation completed for mention by user {user_id}")
        
    except Exception as e:
        logger.error(f"[Messages] Error handling app mention: {str(e)}")
        error_msg = format_error_message(str(e), "mention processing")
        await say(**error_msg)


def filter_bot_messages(message: Dict[str, Any]) -> bool:
    """
    Filter function to ignore bot messages.
    
    Returns True if the message should be processed, False if it should be ignored.
    """
    # Ignore messages from bots
    if message.get('bot_id') or message.get('subtype') == 'bot_message':
        return False
    
    # Only process messages with actual text
    if not message.get('text'):
        return False
        
    return True


# Export handler functions for registration
__all__ = ['handle_direct_messages', 'handle_app_mentions', 'filter_bot_messages']
