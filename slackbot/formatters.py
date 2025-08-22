"""
Response formatters for converting Product Oracle results to Slack-friendly formats
"""

from typing import Dict, Any, Optional
import re


def format_investigation_result(result: str, user_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Format Product Oracle investigation results for Slack display.
    
    Args:
        result: The investigation result string from Product Oracle
        user_id: Optional Slack user ID for personalization
        
    Returns:
        dict: Slack message payload
    """
    if not result or result.strip() == "":
        return {
            "text": "❌ Investigation completed but no results found.",
            "blocks": [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": "❌ *Investigation Complete*\n\nNo specific insights were found. Try rephrasing your question or being more specific."
                    }
                }
            ]
        }
    
    # Check if this is an error message
    if result.startswith("❌") or "error" in result.lower() or "failed" in result.lower():
        return {
            "text": result,
            "blocks": [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"🚨 *Investigation Error*\n\n{result}"
                    }
                }
            ]
        }
    
    # Format successful results
    # Basic formatting for Phase 1 - we'll enhance this in Phase 2
    formatted_result = _basic_format_text(result)
    
    return {
        "text": "📊 Investigation Results",
        "blocks": [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"📊 *Investigation Complete*\n\n{formatted_result}"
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
                        "text": "💡 *Tip:* Ask follow-up questions or use `/investigate` for new inquiries"
                    }
                ]
            }
        ]
    }


def format_progress_update(stage: str, message: str) -> Dict[str, Any]:
    """
    Format progress updates for streaming investigations.
    
    Args:
        stage: The current investigation stage
        message: Progress message
        
    Returns:
        dict: Slack message payload for progress update
    """
    stage_emojis = {
        "brainstorm": "🧠",
        "supervisor": "🔍", 
        "hubspot": "👥",
        "slack": "💬",
        "jira": "🎫",
        "pendo": "📊",
        "report": "📝",
        "approval": "✅"
    }
    
    emoji = stage_emojis.get(stage.lower(), "⚡")
    
    return {
        "text": f"{emoji} {message}",
        "blocks": [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"{emoji} *{stage.title()}*\n{message}"
                }
            }
        ]
    }


def format_error_message(error: str, context: Optional[str] = None) -> Dict[str, Any]:
    """
    Format error messages for Slack display.
    
    Args:
        error: Error message
        context: Optional context about what was being attempted
        
    Returns:
        dict: Slack message payload for error
    """
    if context:
        text = f"❌ *Error during {context}*\n\n{error}"
    else:
        text = f"❌ *Error*\n\n{error}"
    
    return {
        "text": f"Error: {error}",
        "blocks": [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": text
                }
            },
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": "💡 Try rephrasing your question or check if all systems are available"
                    }
                ]
            }
        ]
    }


def format_help_message() -> Dict[str, Any]:
    """
    Format help/instructions message for users.
    
    Returns:
        dict: Slack message payload with help information
    """
    return {
        "text": "Product Oracle Help",
        "blocks": [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "*🔍 Product Oracle - AI Investigation Assistant*\n\nI help product managers gather insights from HubSpot, Slack, Jira, and Pendo."
                }
            },
            {
                "type": "divider"
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "*How to use:*\n• Send me a direct message with your question\n• Use `/investigate [your question]`\n• Ask about customer issues, feature requests, or product insights"
                }
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "*Example questions:*\n• `What are our top customer pain points?`\n• `How are users responding to the new feature?`\n• `What support tickets relate to login issues?`"
                }
            }
        ]
    }


def _basic_format_text(text: str) -> str:
    """
    Apply basic text formatting for better readability in Slack.
    
    Args:
        text: Raw text to format
        
    Returns:
        str: Formatted text with basic Slack markdown
    """
    # Convert common patterns to Slack markdown
    # This is a simple implementation for Phase 1
    
    # Convert bullet points
    text = re.sub(r'^[-*]\s+', '• ', text, flags=re.MULTILINE)
    
    # Convert numbered lists
    text = re.sub(r'^\d+\.\s+', '• ', text, flags=re.MULTILINE)
    
    # Limit length for Phase 1 (we'll improve this in Phase 2)
    if len(text) > 2000:
        text = text[:1950] + "\n\n... *(truncated for display)*"
    
    return text


def format_typing_indicator() -> str:
    """
    Return a simple typing indicator message.
    
    Returns:
        str: Typing indicator message
    """
    return "🔍 Starting investigation..."


def format_welcome_message() -> Dict[str, Any]:
    """
    Format welcome message for App Home.
    
    Returns:
        dict: Slack message payload for welcome
    """
    return {
        "text": "Welcome to Product Oracle",
        "blocks": [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "*🔮 Welcome to Product Oracle*\n\nYour AI-powered product investigation assistant"
                }
            },
            {
                "type": "divider"
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "*🚀 Get Started*\nSend me a message or use `/investigate` to ask questions about:\n• Customer feedback and pain points\n• Feature adoption and usage\n• Support ticket trends\n• Cross-platform insights"
                }
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "*📊 Data Sources*\nI analyze data from HubSpot, Slack, Jira, and Pendo to provide comprehensive insights."
                }
            }
        ]
    }
