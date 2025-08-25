"""
Product Oracle Slackbot - Main Application

This is the main Slack Bolt application that provides a chat interface
for Product Oracle v2 investigations.
"""

import os
import logging
import asyncio
from slack_bolt.async_app import AsyncApp
from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler

# Import configuration
from .config import SLACK_BOT_TOKEN, SLACK_APP_TOKEN, DEBUG

# Import all handlers
from .handlers.messages import handle_direct_messages, handle_app_mentions, handle_thread_messages, filter_bot_messages
from .handlers.commands import handle_investigate_command, handle_help_command
from .handlers.events import handle_app_home_opened, handle_assistant_thread_started, handle_assistant_thread_context_changed, handle_message_im

# Set up logging
logging.basicConfig(
    level=logging.DEBUG if DEBUG else logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize the async Slack app
app = AsyncApp(
    token=SLACK_BOT_TOKEN,
    # We don't need signing_secret for Socket Mode, but it's good to have for future HTTP mode
    # signing_secret=SLACK_SIGNING_SECRET
)

print("[App] Product Oracle Slackbot initializing...")


# ========== Message Event Handlers ==========

# Handle direct messages (DMs to the bot)
@app.message("")  # Match all messages
async def handle_dm_messages(message, say, ack, logger):
    """Route direct messages to the appropriate handler"""
    
    # Filter out bot messages and empty messages
    if not filter_bot_messages(message):
        await ack()
        return
    
    # Check if this is a DM (channel type 'im')
    channel_type = message.get('channel_type')
    if channel_type == 'im':
        await handle_direct_messages(message, say, ack, logger)
    else:
        # Not a DM, just acknowledge and ignore
        await ack()


# Handle @mentions in channels
@app.event("app_mention")
async def handle_mentions(event, say, ack, logger):
    """Handle @product-oracle mentions in channels"""
    await handle_app_mentions(event, say, ack, logger)


# Handle thread messages for human-in-the-loop
@app.message(lambda message: message.get('thread_ts') is not None)
async def handle_thread_replies(message, say, client, logger):
    """Handle thread replies for resuming paused investigations"""
    # Filter out bot messages
    if not filter_bot_messages(message):
        return
    
    # Pass to the thread handler
    await handle_thread_messages(message, say, client, logger)


# ========== Slash Command Handlers ==========

# Handle /investigate command
@app.command("/investigate")
async def investigate_command(ack, command, say, client, logger):
    """Handle the /investigate slash command"""
    await handle_investigate_command(ack, command, say, client, logger)


# Optional: Handle help command (if we add it to the manifest later)
# @app.command("/product-oracle-help")
# async def help_command(ack, command, say, logger):
#     """Handle the help slash command"""
#     await handle_help_command(ack, command, say, logger)


# ========== Event Handlers ==========

# Handle App Home opened
@app.event("app_home_opened")
async def home_opened(event, client, logger):
    """Handle when users open the App Home tab"""
    await handle_app_home_opened(event, client, logger)


# Handle AI Assistant events (for future phases)
@app.event("assistant_thread_started")
async def assistant_started(event, say, logger):
    """Handle assistant thread started event"""
    await handle_assistant_thread_started(event, say, logger)


@app.event("assistant_thread_context_changed")
async def assistant_context_changed(event, logger):
    """Handle assistant thread context changed event"""
    await handle_assistant_thread_context_changed(event, logger)


# Handle IM messages (for AI assistant functionality)
@app.event("message", matchers=[lambda body: body.get("event", {}).get("channel_type") == "im"])
async def im_messages(event, say, ack, logger):
    """Handle direct messages via event subscription"""
    await handle_message_im(event, say, ack, logger)


# ========== Error Handler ==========

@app.error
async def error_handler(error, body, logger):
    """Global error handler"""
    logger.error(f"[App] Global error: {error}")
    logger.error(f"[App] Request body: {body}")
    
    # TODO: In production, consider notifying administrators
    # or logging to external monitoring system


# ========== Startup and Main Function ==========

async def start_app():
    """Start the Slack app with Socket Mode"""
    try:
        # Validate configuration
        if not SLACK_BOT_TOKEN:
            raise ValueError("SLACK_BOT_TOKEN is required")
        if not SLACK_APP_TOKEN:
            raise ValueError("SLACK_APP_TOKEN is required for Socket Mode")
        
        print("[App] Starting Product Oracle Slackbot...")
        print(f"[App] Debug mode: {DEBUG}")
        
        # Initialize Socket Mode handler
        handler = AsyncSocketModeHandler(app, SLACK_APP_TOKEN)
        
        # Start the handler
        print("[App] ⚡ Product Oracle Bot is running!")
        print("[App] Ready to handle investigations...")
        
        await handler.start_async()
        
    except KeyboardInterrupt:
        print("\n[App] Shutting down Product Oracle Slackbot...")
    except Exception as e:
        logger.error(f"[App] Failed to start app: {str(e)}")
        raise


def main():
    """Main entry point"""
    try:
        asyncio.run(start_app())
    except KeyboardInterrupt:
        print("\n[App] Goodbye!")
    except Exception as e:
        logger.error(f"[App] Application error: {str(e)}")
        raise


# ========== For direct execution ==========

if __name__ == "__main__":
    main()


# ========== For module import (e.g., for testing) ==========

# Export the app instance for testing or other integrations
__all__ = ['app', 'main']
