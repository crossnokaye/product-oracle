"""
Slack Bot for Product Oracle v2
Handles /investigate commands and manages investigations through Slack threads.
"""

import os
import asyncio
import logging
from typing import Dict, Any
from slack_bolt.adapter.socket_mode.aiohttp import AsyncSocketModeHandler
from slack_bolt.app.async_app import AsyncApp
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Import investigation components
from src.utils.thread_manager import ThreadManager

# Initialize the app with tokens
app = AsyncApp(
    token=os.environ.get("SLACK_BOT_TOKEN"),
    # Socket Mode requires app-level token
    # app_token is handled by SocketModeHandler
)

# Initialize managers
thread_manager = ThreadManager()
investigation_runner = None  # Will be initialized on first use

def get_investigation_runner():
    """Lazy initialization of investigation runner to avoid startup issues"""
    global investigation_runner
    if investigation_runner is None:
        from src.investigation_runner import InvestigationRunner
        investigation_runner = InvestigationRunner(thread_manager)
    return investigation_runner


def create_investigation_start_blocks(query: str) -> list:
    """Create the initial blocks for starting an investigation"""
    return [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "🔍 Product Oracle Investigation",
                "emoji": True
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Query:* {query}"
            }
        },
        {
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": "*Status:* Initializing investigation..."
                }
            ]
        },
        {
            "type": "divider"
        }
    ]


@app.command("/investigate")
async def handle_investigate(ack, command, say):
    """
    Handle the /investigate slash command.
    Creates a new thread and starts an investigation in the background.
    """
    # Acknowledge the command immediately
    await ack()
    
    query = command.get('text', '').strip()
    
    # Validate query
    if not query:
        await say(
            text="❌ Please provide a query after /investigate",
            ephemeral=True  # Only visible to the user
        )
        return
    
    logger.info(f"Starting investigation for query: {query}")
    
    try:
        # Create thread with initial message
        result = await say(
            text=f"🔍 Starting investigation: {query}",
            blocks=create_investigation_start_blocks(query)
        )
        
        # Extract thread timestamp for threading
        thread_ts = result['ts']
        channel = command['channel_id']
        
        # Start investigation in background (non-blocking)
        asyncio.create_task(
            run_investigation_with_error_handling(
                thread_ts=thread_ts,
                channel=channel,
                query=query,
                say=say
            )
        )
        
    except Exception as e:
        logger.error(f"Error starting investigation: {str(e)}")
        await say(
            text=f"❌ Failed to start investigation: {str(e)}",
            ephemeral=True
        )


async def run_investigation_with_error_handling(thread_ts: str, channel: str, query: str, say):
    """Wrapper to run investigation with error handling"""
    try:
        runner = get_investigation_runner()
        await runner.run_investigation(
            thread_ts=thread_ts,
            channel=channel,
            query=query,
            say=say
        )
    except Exception as e:
        logger.error(f"Investigation failed for thread {thread_ts}: {str(e)}")
        await say(
            thread_ts=thread_ts,
            text=f"❌ Investigation failed: {str(e)}"
        )


@app.action("approve_plan_button")
async def handle_approve_plan_button(ack, body, say):
    """
    Handle the 'Approve Plan' button click.
    """
    # Acknowledge the action immediately
    await ack()
    
    # Extract thread timestamp
    # Button clicks in threads have thread_ts in the message
    message = body.get('message', {})
    thread_ts = message.get('thread_ts') or message.get('ts')
    
    logger.info(f"✅ Approve Plan button clicked for thread {thread_ts}")
    
    # Check if thread is waiting for input
    if thread_manager.is_waiting_for_input(thread_ts):
        try:
            # Provide the approval text to the thread manager
            await thread_manager.provide_user_input(
                thread_ts=thread_ts,
                user_input="Approve Plan"
            )
            
            logger.info(f"Plan approved for thread {thread_ts}")
            
            # Acknowledge receipt
            await say(
                thread_ts=thread_ts,
                text="✅ Plan approved. Continuing investigation..."
            )
            
        except Exception as e:
            logger.error(f"Error processing plan approval: {str(e)}")
            await say(
                thread_ts=thread_ts,
                text="❌ Error processing your approval. Please try replying with 'approve' in the thread."
            )
    else:
        logger.warning(f"Thread {thread_ts} not waiting for input when approve button clicked")
        await say(
            thread_ts=thread_ts,
            text="⚠️ This investigation is not currently waiting for input. Please start a new investigation."
        )


@app.action("regenerate_plan_button")
async def handle_regenerate_plan_button(ack, body, say):
    """
    Handle the 'Regenerate Investigation Plan' button click.
    """
    # Acknowledge the action immediately
    await ack()
    
    # Extract thread timestamp
    message = body.get('message', {})
    thread_ts = message.get('thread_ts') or message.get('ts')
    
    logger.info(f"🔄 Regenerate Plan button clicked for thread {thread_ts}")
    
    # Check if thread is waiting for input
    if thread_manager.is_waiting_for_input(thread_ts):
        try:
            # Provide the regenerate text to the thread manager
            await thread_manager.provide_user_input(
                thread_ts=thread_ts,
                user_input="Regenerate Investigation Plan"
            )
            
            logger.info(f"Plan regeneration requested for thread {thread_ts}")
            
            # Acknowledge receipt
            await say(
                thread_ts=thread_ts,
                text="🔄 Regenerating investigation plan..."
            )
            
        except Exception as e:
            logger.error(f"Error processing plan regeneration: {str(e)}")
            await say(
                thread_ts=thread_ts,
                text="❌ Error processing your request. Please try replying with 'regenerate' in the thread."
            )
    else:
        logger.warning(f"Thread {thread_ts} not waiting for input when regenerate button clicked")
        await say(
            thread_ts=thread_ts,
            text="⚠️ This investigation is not currently waiting for input. Please start a new investigation."
        )


@app.action("skip_questions_button")
async def handle_skip_questions_button(ack, body, say):
    """
    Handle the 'Skip Questions' button click.
    """
    # Acknowledge the action immediately
    await ack()
    
    # Extract thread timestamp
    message = body.get('message', {})
    thread_ts = message.get('thread_ts') or message.get('ts')
    
    logger.info(f"⏭️ Skip Questions button clicked for thread {thread_ts}")
    
    # Check if thread is waiting for input
    if thread_manager.is_waiting_for_input(thread_ts):
        try:
            # Provide the skip text to the thread manager
            await thread_manager.provide_user_input(
                thread_ts=thread_ts,
                user_input="skip"
            )
            
            logger.info(f"Questions skipped for thread {thread_ts}")
            
            # Acknowledge receipt
            await say(
                thread_ts=thread_ts,
                text="⏭️ Skipping questions. Proceeding with investigation planning..."
            )
            
        except Exception as e:
            logger.error(f"Error processing skip questions: {str(e)}")
            await say(
                thread_ts=thread_ts,
                text="❌ Error processing your request. Please try replying with 'skip' in the thread."
            )
    else:
        logger.warning(f"Thread {thread_ts} not waiting for input when skip button clicked")
        await say(
            thread_ts=thread_ts,
            text="⚠️ This investigation is not currently waiting for input. Please start a new investigation."
        )


@app.event("message")
async def handle_thread_message(event, say):
    """
    Handle messages in threads for interrupt responses.
    Only processes messages that are replies to investigation threads.
    """
    # Enhanced debugging - log ALL message events
    logger.info(f"📨 SLACK MESSAGE EVENT RECEIVED")
    logger.info(f"   Event keys: {list(event.keys())}")
    logger.info(f"   Event: {event}")
    
    # Check if this is a thread reply
    if 'thread_ts' not in event:
        logger.info(f"   ❌ No thread_ts - not a thread reply")
        return
    
    thread_ts = event['thread_ts']
    logger.info(f"   ✅ Thread reply detected - thread_ts: {thread_ts}")
    
    # Ignore bot messages to prevent loops
    if event.get('bot_id'):
        logger.info(f"   ❌ Bot message detected - bot_id: {event.get('bot_id')}")
        return
    
    # Also check for bot_profile which is another way bots can be identified
    if event.get('bot_profile'):
        logger.info(f"   ❌ Bot profile detected - ignoring")
        return
    
    user_input = event.get('text', '')
    user_id = event.get('user', 'unknown')
    logger.info(f"   📝 User input: '{user_input}' (from user: {user_id})")
    
    # Debug thread manager state
    logger.info(f"   🧵 Thread Manager State:")
    logger.info(f"      - Active investigations: {thread_manager.get_active_investigation_count()}")
    logger.info(f"      - Active threads: {thread_manager.get_active_threads()}")
    logger.info(f"      - Is investigation active: {thread_manager.is_investigation_active(thread_ts)}")
    logger.info(f"      - Is waiting for input: {thread_manager.is_waiting_for_input(thread_ts)}")
    
    # Check if this thread has an active investigation waiting for input
    if thread_manager.is_waiting_for_input(thread_ts):
        logger.info(f"   ✅ Thread is waiting for input - processing user response")
        
        # Provide the input to the waiting investigation
        try:
            await thread_manager.provide_user_input(
                thread_ts=thread_ts,
                user_input=user_input
            )
            logger.info(f"   ✅ User input successfully provided to thread manager")
            
            # Acknowledge receipt
            await say(
                thread_ts=thread_ts,
                text="✅ Received your input. Continuing investigation..."
            )
            logger.info(f"   ✅ Acknowledgment sent to user")
            
        except Exception as e:
            logger.error(f"   ❌ Error processing user input: {str(e)}")
            await say(
                thread_ts=thread_ts,
                text="❌ Error processing your input. Please try again."
            )
    else:
        logger.info(f"   ℹ️ Thread not waiting for input - ignoring message")
        # Optionally, we could check if there's an active investigation and provide guidance
        if thread_manager.is_investigation_active(thread_ts):
            logger.info(f"   ℹ️ Investigation is active but not waiting for input")
        else:
            logger.info(f"   ℹ️ No active investigation for this thread")


@app.event("app_home_opened")
async def update_home_tab(client, event):
    """Update the app home tab when a user opens it"""
    try:
        # Provide a helpful home screen
        await client.views_publish(
            user_id=event["user"],
            view={
                "type": "home",
                "blocks": [
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": "Welcome to Product Oracle 🔮",
                            "emoji": True
                        }
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "*How to use Product Oracle:*\n\n"
                                   "1. Type `/investigate` followed by your query\n"
                                   "2. I'll create a thread with the investigation\n"
                                   "3. If I need clarification, I'll ask in the thread\n"
                                   "4. Reply in the thread to provide input\n"
                                   "5. I'll provide a comprehensive report when complete"
                        }
                    },
                    {
                        "type": "divider"
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "*Example queries:*\n"
                                   "• `/investigate What are our top customer pain points?`\n"
                                   "• `/investigate How is feature X performing?`\n"
                                   "• `/investigate What are the team's concerns about the new release?`"
                        }
                    },
                    {
                        "type": "divider"
                    },
                    {
                        "type": "context",
                        "elements": [
                            {
                                "type": "mrkdwn",
                                "text": "Product Oracle uses AI to analyze data from HubSpot, Slack, Jira, and Google Drive"
                            }
                        ]
                    }
                ]
            }
        )
    except Exception as e:
        logger.error(f"Error publishing home tab: {e}")


# Main function to run the bot
async def main():
    """Main function to start the Socket Mode handler"""
    handler = AsyncSocketModeHandler(
        app,
        os.environ["SLACK_APP_TOKEN"]
    )
    
    logger.info("⚡ Product Oracle Slack bot is starting...")
    await handler.start_async()


if __name__ == "__main__":
    asyncio.run(main())
