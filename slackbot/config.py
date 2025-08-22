"""
Configuration and environment setup for Product Oracle Slackbot
"""

import os
import sys
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Slack configuration
SLACK_BOT_TOKEN = os.environ.get("SLACK_BOT_TOKEN")
SLACK_APP_TOKEN = os.environ.get("SLACK_APP_TOKEN")
SLACK_SIGNING_SECRET = os.environ.get("SLACK_SIGNING_SECRET")

# Check if we're in test mode (don't validate tokens for testing)
TESTING_MODE = os.environ.get("TESTING_MODE", "false").lower() == "true" or "test" in os.path.basename(sys.argv[0] if sys.argv else "")

# Validate required tokens (skip in test mode)
if not TESTING_MODE:
    if not SLACK_BOT_TOKEN:
        raise ValueError("SLACK_BOT_TOKEN environment variable is required")
    
    if not SLACK_APP_TOKEN:
        raise ValueError("SLACK_APP_TOKEN environment variable is required (for Socket Mode)")
else:
    print("[Config] Running in test mode - skipping token validation")

# Optional configuration
DEBUG = os.environ.get("DEBUG", "false").lower() == "true"

print(f"[Config] Slack Bot configured - Debug: {DEBUG}")
