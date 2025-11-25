"""
Slack Bot for Product Oracle v2
Handles @ProductOracle mentions and DM messages to start investigations.
All investigations are managed through Slack threads with human-in-the-loop approval points.
"""

import os
import asyncio
import logging
import re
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
from src.utils.multimodal_handler import (
    process_files_to_text,
    get_file_summary_text
)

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


@app.event("app_mention")
async def handle_mention(event, say, client):
    """
    Handle @ProductOracle mentions in channels.
    Supports starting investigations by @mentioning the bot in any channel.
    Now with multimodal support - users can attach files along with their query!
    """
    # Extract query by removing bot mention
    text = event.get('text', '')
    # Remove <@BOT_ID> pattern (e.g., "<@U12345> query" -> "query")
    query = re.sub(r'<@[A-Z0-9]+>\s*', '', text).strip()
    
    # Detect file attachments
    files = event.get('files', [])
    
    # Validate query
    if not query:
        await say(
            thread_ts=event['ts'],
            text="👋 Hi! I'm Product Oracle. Please include your investigation query after mentioning me.\n\n"
                 "**Example:**\n"
                 "`@ProductOracle What are customers saying about our new dashboard?`\n\n"
                 "**More examples:**\n"
                 "• `@ProductOracle How is feature X performing?`\n"
                 "• `@ProductOracle What are the team's concerns about the upcoming release?`\n\n"
                 "**Pro tip:** You can also attach files (images, PDFs, documents) to provide additional context!"
        )
        return
    
    channel = event['channel']
    
    # Log with file information
    if files:
        file_summary = get_file_summary_text(files)
        logger.info(f"Starting investigation via @mention in channel {channel} with {file_summary}")
        logger.info(f"Query: {query}")
    else:
        logger.info(f"Starting investigation via @mention in channel {channel} for query: {query}")
    
    try:
        # Create thread IMMEDIATELY for better UX
        initial_text = f"🔍 Starting investigation: {query}"
        if files:
            initial_text += f"\n📎 Attached: {get_file_summary_text(files)}"
        
        result = await say(
            text=initial_text,
            blocks=create_investigation_start_blocks(query)
        )
        
        thread_ts = result['ts']
        
        # Get app client for file downloads
        app_client = getattr(say, 'client', None) or getattr(say, '_client', None)
        if app_client is None:
            import inspect
            if hasattr(say, '__self__') and hasattr(say.__self__, 'client'):
                app_client = say.__self__.client
            elif hasattr(say, 'im_self') and hasattr(say.im_self, 'client'):
                app_client = say.im_self.client
        
        # Process files BEFORE investigation starts (convert to text)
        initial_message = None
        if files:
            logger.info(f"Processing {len(files)} file(s) into text format...")
            
            try:
                # Process files to text with progress updates
                processed_text = await process_files_to_text(
                    app_client=app_client,
                    files=files,
                    query=query,
                    thread_ts=thread_ts,
                    say=say
                )
                
                if processed_text:
                    # Create text-only message with file content
                    from langchain_core.messages import HumanMessage
                    full_content = f"{query}\n\n## Attached Files Analysis:\n\n{processed_text}"
                    initial_message = HumanMessage(content=full_content)
                    logger.info(f"✓ Created text message with {len(processed_text)} chars of file content")
                    
                    await say(
                        thread_ts=thread_ts,
                        text="✅ All files processed. Starting investigation..."
                    )
                else:
                    # No files could be processed
                    logger.warning("No files could be processed")
                    await say(
                        thread_ts=thread_ts,
                        text="⚠️ Could not process files. Continuing with text query only."
                    )
                    
            except ValueError as e:
                # File size limit exceeded - don't start investigation
                logger.error(f"File size limit exceeded: {str(e)}")
                await say(
                    thread_ts=thread_ts,
                    text=f"⚠️ **File Processing Error**\n\n{str(e)}"
                )
                return  # Don't start investigation
                
            except Exception as e:
                # Other file processing errors - continue with text-only
                logger.error(f"Error processing files: {str(e)}")
                await say(
                    thread_ts=thread_ts,
                    text=f"⚠️ Error processing files: {str(e)}\n\nContinuing with text query only."
                )
        
        # Start investigation in background (non-blocking)
        asyncio.create_task(
            run_investigation_with_error_handling(
                thread_ts=thread_ts,
                channel=channel,
                query=query,
                say=say,
                user_id=event.get('user'),  # Capture user who started investigation
                initial_message=initial_message  # Pass text message with file content if present
            )
        )
        
    except Exception as e:
        logger.error(f"Error starting investigation via @mention: {str(e)}")
        await say(
            thread_ts=event['ts'],
            text=f"❌ Failed to start investigation: {str(e)}"
        )


async def run_investigation_with_error_handling(thread_ts: str, channel: str, query: str, say, user_id=None, initial_message=None):
    """
    Wrapper to run investigation with error handling.
    
    Args:
        thread_ts: Slack thread timestamp
        channel: Slack channel ID
        query: User's text query
        say: Slack say function
        user_id: ID of user who started investigation
        initial_message: Optional multimodal HumanMessage with file attachments
    """
    try:
        runner = get_investigation_runner()
        await runner.run_investigation(
            thread_ts=thread_ts,
            channel=channel,
            query=query,
            say=say,
            user_id=user_id,
            initial_message=initial_message
        )
    except Exception as e:
        logger.error(
            "Investigation failed for thread %s: %s (%s)",
            thread_ts,
            str(e) or repr(e),
            type(e).__name__,
            exc_info=True,
        )
        await say(
            thread_ts=thread_ts,
            text=f"❌ Investigation failed: {type(e).__name__}: {str(e) or repr(e)}"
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
    Handle messages for both interrupt responses and DM-based investigations.
    
    Priority order:
    1. Ignore bot messages (prevent loops)
    2. Handle interrupt responses for active investigations
    3. Auto-start investigations for DM messages
    4. Ignore other messages
    """
    # EARLY FILTERING - Ignore irrelevant messages immediately (before logging)
    
    # Ignore bot messages to prevent loops
    if event.get('bot_id') or event.get('bot_profile'):
        return  # Silent ignore - these create too much noise
    
    # Ignore message edit/update events (subtype: message_changed)
    if event.get('subtype') == 'message_changed':
        return  # Silent ignore - deployment bots constantly edit their messages
    
    # Ignore hidden messages
    if event.get('hidden'):
        return  # Silent ignore
    
    # Ignore other bot-related subtypes
    if event.get('subtype') in ['bot_message', 'bot_add', 'bot_remove']:
        return  # Silent ignore
    
    # NOW log only relevant user messages
    user_input = event.get('text', '')
    user_id = event.get('user', 'unknown')
    channel = event.get('channel', '')
    channel_type = event.get('channel_type', '')
    
    logger.info(f"📨 User message received:")
    logger.info(f"   - Text: '{user_input[:100]}{'...' if len(user_input) > 100 else ''}'")
    logger.info(f"   - User: {user_id}")
    logger.info(f"   - Channel: {channel}")
    logger.info(f"   - Channel type: {channel_type}")
    
    # Check if this is a thread reply
    thread_ts = event.get('thread_ts')
    message_ts = event.get('ts')
    
    if thread_ts:
        logger.info(f"✅ Thread reply detected - thread_ts: {thread_ts[:20]}")
        
        # Check if this thread has an active investigation waiting for input
        if thread_manager.is_waiting_for_input(thread_ts):
            logger.info(f"✅ Thread is waiting for input - processing user response")
            
            # Provide the input to the waiting investigation
            try:
                await thread_manager.provide_user_input(
                    thread_ts=thread_ts,
                    user_input=user_input
                )
                logger.info(f"✅ User input provided to investigation")
                
                # Acknowledge receipt
                await say(
                    thread_ts=thread_ts,
                    text="✅ Received your input. Continuing investigation..."
                )
                
            except Exception as e:
                logger.error(f"❌ Error processing user input: {str(e)}")
                await say(
                    thread_ts=thread_ts,
                    text="❌ Error processing your input. Please try again."
                )
        else:
            logger.debug(f"Thread not waiting for input - ignoring message")
    else:
        # Not a thread reply - check if this is a DM that should trigger an investigation
        logger.info(f"Not a thread reply - checking if DM investigation should start")
        
        # Detect if this is a DM channel
        is_dm = (
            channel_type == 'im' or  # Direct message channel type
            channel.startswith('D')   # DM channel IDs start with 'D'
        )
        
        if is_dm:
            logger.info(f"✅ DM detected - auto-starting investigation")
            
            # Validate that there's actual content
            if not user_input or not user_input.strip():
                logger.debug(f"Empty DM message - ignoring")
                await say(
                    text="👋 Hi! I'm Product Oracle. Ask me anything about your customers, features, or issues.\n\n"
                         "For example:\n"
                         "• What are customers saying about our new dashboard?\n"
                         "• How is feature X performing?\n"
                         "• What are the team's concerns about the upcoming release?"
                )
                return
            
            # Use the message timestamp as the thread_ts for DMs
            # In DMs, the first message creates the "thread"
            thread_ts = message_ts
            
            logger.info(f"🚀 Starting DM investigation with thread_ts: {thread_ts}")
            
            try:
                # Create thread with initial message
                result = await say(
                    text=f"🔍 Starting investigation: {user_input}",
                    blocks=create_investigation_start_blocks(user_input)
                )
                
                # Extract thread timestamp - in DMs, this might be the same as message_ts
                # or Slack might create a new thread
                investigation_thread_ts = result.get('ts', thread_ts)
                
                logger.info(f"Investigation thread created: {investigation_thread_ts}")
                
                # Start investigation in background (non-blocking)
                asyncio.create_task(
                    run_investigation_with_error_handling(
                        thread_ts=investigation_thread_ts,
                        channel=channel,
                        query=user_input,
                        say=say
                    )
                )
                
                logger.info(f"✅ DM investigation started successfully")
                
            except Exception as e:
                logger.error(f"❌ Error starting DM investigation: {str(e)}")
                await say(
                    text=f"❌ Failed to start investigation: {str(e)}"
                )
        else:
            logger.debug(f"Not a DM - ignoring non-threaded message in channel")


@app.event("app_home_opened")
async def update_home_tab(client, event):
    """Update the app home tab when a user opens it"""
    try:
        # Provide a helpful home screen documenting both interaction modes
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
                            "text": "Product Oracle helps product managers conduct comprehensive investigations across business systems. "
                                   "I analyze data from HubSpot, Slack, Jira, and Google Drive to provide structured insights with cross-platform analysis."
                        }
                    },
                    {
                        "type": "divider"
                    },
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": "💬 How to Start an Investigation",
                            "emoji": True
                        }
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "*In Any Channel:*\n"
                                   "Simply @mention me with your question:\n\n"
                                   "`@ProductOracle What are customers saying about our new dashboard?`\n\n"
                                   "I'll create a thread to keep the conversation organized and start investigating your question."
                        }
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "*Direct Message:*\n"
                                   "Send me a DM with your question:\n\n"
                                   "`What are customers saying about our new dashboard?`\n\n"
                                   "No need to @mention me in DMs—just type naturally!"
                        }
                    },
                    {
                        "type": "divider"
                    },
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": "🎯 Example Queries",
                            "emoji": True
                        }
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "Ask me about:\n\n"
                                   "*Customer Feedback*\n"
                                   "• What are our top customer pain points?\n"
                                   "• What are customers saying about the new feature?\n\n"
                                   "*Feature Performance*\n"
                                   "• How is feature X performing?\n"
                                   "• What's the adoption rate for our latest release?\n\n"
                                   "*Team Insights*\n"
                                   "• What are the team's concerns about the upcoming release?\n"
                                   "• What blockers is engineering facing?\n\n"
                                   "*Product Context*\n"
                                   "• What research exists on user problem Y?\n"
                                   "• What did we learn from customer interviews last quarter?"
                        }
                    },
                    {
                        "type": "divider"
                    },
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": "🔄 How Investigations Work",
                            "emoji": True
                        }
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "1. *I analyze your query* and create an investigation plan\n"
                                   "2. *You review and approve* the plan (or request changes)\n"
                                   "3. *I investigate* by analyzing data from relevant systems\n"
                                   "4. *Real-time updates* keep you informed of progress\n"
                                   "5. *Comprehensive report* delivered as a PDF with full citations"
                        }
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "💡 *Tip:* If I need clarification during an investigation, I'll ask questions. "
                                   "Just reply in the thread to continue!"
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
                                "text": "🔗 Data Sources: HubSpot • Slack • Jira • Google Drive"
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
