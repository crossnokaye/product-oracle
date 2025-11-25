#!/usr/bin/env python
"""
Main entry point for running the Product Oracle Slack Bot.
Run this file to start the Slack bot with Socket Mode.
"""

import asyncio
import os
import sys
import logging
from pathlib import Path
from aiohttp import web

# Add the project root to the Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# Suppress some noisy loggers
logging.getLogger("slack_sdk.socket_mode.client").setLevel(logging.WARNING)
logging.getLogger("slack_sdk.socket_mode.aiohttp").setLevel(logging.WARNING)
logging.getLogger("urllib3.connectionpool").setLevel(logging.WARNING)


def check_environment():
    """Check if required environment variables are set."""
    required_vars = [
        "SLACK_BOT_TOKEN",
        "SLACK_APP_TOKEN",
        "ANTHROPIC_API_KEY"
    ]
    
    missing = []
    for var in required_vars:
        if not os.environ.get(var):
            missing.append(var)
    
    if missing:
        logger.error(f"Missing required environment variables: {', '.join(missing)}")
        logger.info("Please ensure these are set in your .env file or environment")
        sys.exit(1)
    
    # Check token formats
    bot_token = os.environ.get("SLACK_BOT_TOKEN", "")
    app_token = os.environ.get("SLACK_APP_TOKEN", "")
    
    if not bot_token.startswith("xoxb-"):
        logger.error("SLACK_BOT_TOKEN should start with 'xoxb-'")
        sys.exit(1)
    
    if not app_token.startswith("xapp-"):
        logger.error("SLACK_APP_TOKEN should start with 'xapp-'")
        sys.exit(1)
    
    logger.info("✅ All required environment variables are set")


async def main():
    """Main function to run the Slack bot."""
    try:
        # Check environment first
        check_environment()

        async def start_health_server() -> web.AppRunner:
            """Expose a simple HTTP health endpoint for any path."""
            health_app = web.Application()

            async def health_response(_: web.Request) -> web.Response:
                return web.json_response({"ok": True})

            health_app.router.add_route("*", "/{proxy_path:.*}", health_response)

            runner = web.AppRunner(health_app)
            await runner.setup()
            site = web.TCPSite(runner, "0.0.0.0", 8080)
            await site.start()
            logger.info("✅ Health server listening on http://0.0.0.0:8080")
            return runner
        
        # Import the Slack bot module after environment check
        from src.slack_bot import app
        from slack_bolt.adapter.socket_mode.aiohttp import AsyncSocketModeHandler
        
        # Create Socket Mode handler
        handler = AsyncSocketModeHandler(
            app,
            os.environ["SLACK_APP_TOKEN"]
        )

        health_runner = await start_health_server()
        
        logger.info("=" * 60)
        logger.info("🚀 Product Oracle Slack Bot Starting...")
        logger.info("=" * 60)
        logger.info("Configuration:")
        logger.info("  - Mode: Socket Mode (WebSocket)")
        logger.info("  - Bot Token: xoxb-...%s", os.environ["SLACK_BOT_TOKEN"][-4:])
        logger.info("  - App Token: xapp-...%s", os.environ["SLACK_APP_TOKEN"][-4:])
        logger.info("=" * 60)
        logger.info("Commands available:")
        logger.info("  /investigate <query> - Start a new investigation")
        logger.info("=" * 60)
        logger.info("⚡ Bot is now running! Press Ctrl+C to stop.")
        logger.info("=" * 60)
        
        # Start the handler
        try:
            await handler.start_async()
        finally:
            await health_runner.cleanup()
        
    except KeyboardInterrupt:
        logger.info("\n👋 Shutting down gracefully...")
        sys.exit(0)
    except Exception as e:
        logger.error(f"❌ Failed to start bot: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    try:
        # Load .env file if it exists
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        logger.warning("python-dotenv not installed, using system environment variables only")
    
    # Run the main function
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
