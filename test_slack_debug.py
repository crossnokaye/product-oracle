#!/usr/bin/env python3
"""
Debug script to run the Slack bot with enhanced logging to identify 
where the interrupt/resume flow is breaking.
"""

import asyncio
import logging
import sys
import os
from datetime import datetime
from dotenv import load_dotenv

# Configure maximum logging detail
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('slack_debug.log')
    ]
)

# Set specific loggers to DEBUG
loggers = [
    'src.slack_bot',
    'src.utils.thread_manager',
    'src.investigation_runner',
    'slack_bolt',
    'slack_sdk'
]

for logger_name in loggers:
    logging.getLogger(logger_name).setLevel(logging.DEBUG)

logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

async def debug_slack_bot():
    """Run the Slack bot with enhanced debugging"""
    
    print("=" * 80)
    print("🔍 SLACK BOT DEBUG MODE")
    print("=" * 80)
    
    # Check for required environment variables
    slack_bot_token = os.environ.get("SLACK_BOT_TOKEN")
    slack_app_token = os.environ.get("SLACK_APP_TOKEN")
    
    if not slack_bot_token or not slack_app_token:
        print("❌ Missing required Slack tokens:")
        print(f"   SLACK_BOT_TOKEN: {'✅' if slack_bot_token else '❌'}")
        print(f"   SLACK_APP_TOKEN: {'✅' if slack_app_token else '❌'}")
        print("\n   Please check your .env file")
        return
    
    print("✅ Slack tokens found")
    print(f"   Bot token: {slack_bot_token[:12]}...")
    print(f"   App token: {slack_app_token[:12]}...")
    
    try:
        # Import and start the Slack bot
        from src.slack_bot import main as slack_main
        
        print(f"\n🚀 Starting Slack bot at {datetime.now()}")
        print("   The bot will run with enhanced debugging enabled")
        print("   All message events will be logged in detail")
        print("\n📝 Instructions:")
        print("   1. Go to Slack and run: /investigate test interrupt flow")
        print("   2. When asked for approval, respond with: approve")
        print("   3. Watch the logs below for detailed event flow")
        print("   4. Press Ctrl+C to stop when done")
        print("\n" + "=" * 80)
        
        await slack_main()
        
    except KeyboardInterrupt:
        print(f"\n\n✅ Slack bot stopped at {datetime.now()}")
        print("Check 'slack_debug.log' for complete logs")
        
    except Exception as e:
        print(f"\n❌ Error running Slack bot: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(debug_slack_bot())
