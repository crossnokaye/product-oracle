"""
Product Oracle Slackbot

A Slack interface for Product Oracle v2 investigations.
Provides chat-based access to AI-powered product insights.
"""

import os
import sys

# Check if we're in test mode
TESTING_MODE = os.environ.get("TESTING_MODE", "false").lower() == "true" or "test" in os.path.basename(sys.argv[0] if sys.argv else "")

# Only import app in non-test mode to avoid Slack token validation
if not TESTING_MODE:
    from .app import app, main
    __all__ = ['app', 'main', 'oracle_client']
else:
    app = None
    main = None
    __all__ = ['oracle_client']

from .oracle_client import oracle_client

__version__ = "1.0.0"
__author__ = "Product Oracle Team"
