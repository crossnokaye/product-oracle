"""
Slack Formatters for Product Oracle v2
Rich Block Kit formatting for all Slack message types.
"""

import logging
import tempfile
import os
from typing import Dict, Any, List, Optional
import markdown2
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import re

logger = logging.getLogger(__name__)

# Global flag to track if emoji font is available
_EMOJI_FONT_AVAILABLE = None
_EMOJI_FONT_NAME = 'NotoEmoji'

# Emoji replacement map for PDF rendering
EMOJI_REPLACEMENTS = {
    '✅': '[✓]',
    '❌': '[✗]',
    '⚠️': '[!]',
    '🎯': '[TARGET]',
    '📊': '[CHART]',
    '📈': '[TRENDING UP]',
    '📉': '[TRENDING DOWN]',
    '💡': '[IDEA]',
    '🔍': '[SEARCH]',
    '📋': '[CLIPBOARD]',
    '📁': '[FOLDER]',
    '📝': '[MEMO]',
    '✨': '[SPARKLES]',
    '🎉': '[CELEBRATION]',
    '🏢': '[BUILDING]',
    '👥': '[PEOPLE]',
    '🤖': '[ROBOT]',
    '💬': '[CHAT]',
    '⏳': '[HOURGLASS]',
    '🔧': '[WRENCH]',
    '❄️': '[SNOWFLAKE]',
    '💨': '[WIND]',
    '📅': '[CALENDAR]',
    '⬜': '[ ]',
    '☑️': '[✓]',
}

def replace_emojis_for_pdf(text: str) -> str:
    """Replace emojis with text equivalents for PDF rendering (fallback only)."""
    for emoji, replacement in EMOJI_REPLACEMENTS.items():
        text = text.replace(emoji, replacement)
    return text


def wrap_emojis_with_font_tags(text: str) -> str:
    """
    Wrap emoji characters with NotoEmoji font tags for proper rendering.
    Regular text stays in Helvetica, emojis use NotoEmoji.
    """
    import re
    
    # Define comprehensive emoji unicode ranges
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"  # Emoticons
        "\U0001F300-\U0001F5FF"  # Miscellaneous Symbols and Pictographs
        "\U0001F680-\U0001F6FF"  # Transport and Map Symbols
        "\U0001F1E0-\U0001F1FF"  # Flags
        "\U00002600-\U000027BF"  # Miscellaneous Symbols
        "\U0001F900-\U0001F9FF"  # Supplemental Symbols and Pictographs
        "\U0001FA00-\U0001FA6F"  # Chess Symbols
        "\U0001FA70-\U0001FAFF"  # Symbols and Pictographs Extended-A
        "\U00002700-\U000027BF"  # Dingbats
        "\U0001F018-\U0001F270"  # Various asian characters
        "\U0000FE00-\U0000FE0F"  # Variation Selectors
        "\U0001F200-\U0001F251"  # Enclosed characters
        "]+",
        flags=re.UNICODE
    )
    
    # Wrap each emoji with font tag
    def replace_emoji(match):
        emoji = match.group(0)
        return f'<font name="NotoEmoji">{emoji}</font>'
    
    return emoji_pattern.sub(replace_emoji, text)


def format_interrupt_message(interrupt_data) -> List[Dict[str, Any]]:
    """
    Format interrupt data into Slack blocks.
    
    Args:
        interrupt_data: Interrupt information from LangGraph
        
    Returns:
        List of Slack blocks
    """
    # Extract interrupt details
    value = interrupt_data.value if hasattr(interrupt_data, 'value') else interrupt_data
    
    # Check interrupt type
    if isinstance(value, dict):
        if "questions" in value:
            # Context clarification interrupt
            return format_context_questions(value)
        elif "plan" in value:
            # Plan approval interrupt
            return format_plan_approval(value)
        elif value.get("type") == "report_review":
            # Report review interrupt - handle large reports
            return format_report_review(value)
    
    # Default format for unknown interrupt types - but truncate if too long
    value_str = str(value)
    if len(value_str) > 2000:
        value_str = value_str[:1997] + "..."
        
    return [{
        "type": "section",
        "text": {
            "type": "mrkdwn",
            "text": f"*Input needed:*\n{value_str}"
        }
    }]


def format_context_questions(interrupt_value: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Format context clarification questions.
    
    Args:
        interrupt_value: Dictionary containing questions and message
        
    Returns:
        List of Slack blocks
    """
    questions = interrupt_value.get("questions", [])
    message = interrupt_value.get("message", "")
    
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "🤔 Need More Information",
                "emoji": True
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": message if message else "I need some additional context to proceed with your investigation."
            }
        }
    ]
    
    if questions:
        questions_text = "\n".join([f"• {q}" for q in questions])
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Suggested areas to clarify:*\n{questions_text}"
            }
        })
    
    blocks.append({"type": "divider"})
    
    # Add quick reply button
    blocks.append({
        "type": "actions",
        "elements": [
            {
                "type": "button",
                "text": {
                    "type": "plain_text",
                    "text": "⏭️ Skip Questions",
                    "emoji": True
                },
                "value": "skip_questions",
                "action_id": "skip_questions_button"
            }
        ]
    })
    
    blocks.append({
        "type": "context",
        "elements": [{
            "type": "mrkdwn",
            "text": "_💡 Click the button above to skip, or reply in the thread to provide additional context_"
        }]
    })
    
    return blocks


def format_plan_approval(interrupt_value: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Format investigation plan for approval.
    
    Args:
        interrupt_value: Dictionary containing plan and selected agents
        
    Returns:
        List of Slack blocks
    """
    plan = interrupt_value.get("plan", "")
    agents = interrupt_value.get("selected_agents", [])
    message = interrupt_value.get("message", "")
    
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "📋 Investigation Plan Review",
                "emoji": True
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": message if message else "*Please review the investigation plan:*"
            }
        }
    ]
    
    # Add the plan content
    if plan:
        # Split plan if it's too long for a single block
        if len(plan) > 2000:
            # Split into multiple sections
            chunks = [plan[i:i+2000] for i in range(0, len(plan), 2000)]
            for chunk in chunks[:2]:  # Max 2 chunks to avoid too many blocks
                blocks.append({
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": chunk
                    }
                })
        else:
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": plan
                }
            })
    
    # Add agents information
    if agents:
        blocks.append({"type": "divider"})
        agents_text = ", ".join([f"`{agent}`" for agent in agents])
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Data sources to investigate:* {agents_text}"
            }
        })
    
    blocks.append({"type": "divider"})
    
    # Add quick reply buttons
    blocks.append({
        "type": "actions",
        "elements": [
            {
                "type": "button",
                "text": {
                    "type": "plain_text",
                    "text": "✅ Approve Plan",
                    "emoji": True
                },
                "value": "approve_plan",
                "action_id": "approve_plan_button",
                "style": "primary"
            },
            {
                "type": "button",
                "text": {
                    "type": "plain_text",
                    "text": "🔄 Regenerate Investigation Plan",
                    "emoji": True
                },
                "value": "regenerate_plan",
                "action_id": "regenerate_plan_button"
            }
        ]
    })
    
    blocks.append({
        "type": "context",
        "elements": [{
            "type": "mrkdwn",
            "text": "_💡 Click a button above or reply in the thread with your feedback_"
        }]
    })
    
    return blocks


def format_report_review(interrupt_value: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Format report review interrupt - handles large reports intelligently.
    
    Args:
        interrupt_value: Dictionary containing report content and metadata
        
    Returns:
        List of Slack blocks or special file upload structure
    """
    final_report = interrupt_value.get("final_report", "")
    message = interrupt_value.get("message", "")
    
    # Check if report is too large for blocks
    if len(final_report) > 6000:  # Same threshold as file upload logic
        # Return special structure indicating file upload needed
        return [{
            "type": "special_file_upload",
            "data": {
                "report_content": final_report,
                "title": "Investigation Report Review",
                "message": message or "📊 **Investigation Complete - Report Ready for Review**"
            }
        }]
    
    # Small report - format as blocks
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "📊 Investigation Report Review",
                "emoji": True
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": message if message else "*Please review the investigation report:*"
            }
        },
        {"type": "divider"}
    ]
    
    # Add truncated report content
    if final_report:
        # Extract summary from beginning of report
        report_lines = final_report.split('\n')
        summary_lines = []
        char_count = 0
        
        for line in report_lines[:20]:  # Max 20 lines
            if char_count + len(line) > 1500:  # Leave room for other content
                break
            summary_lines.append(line)
            char_count += len(line)
        
        summary = '\n'.join(summary_lines)
        if len(final_report) > len(summary):
            summary += "\n\n*... (full report available after approval) ...*"
        
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": summary
            }
        })
    
    blocks.append({"type": "divider"})
    blocks.append({
        "type": "context",
        "elements": [{
            "type": "mrkdwn",
            "text": "_✅ Reply 'approve' to proceed or provide feedback for revisions_"
        }]
    })
    
    return blocks


def format_agent_update(agent_name: str, status: str) -> List[Dict[str, Any]]:
    """
    Format an agent progress update.
    
    Args:
        agent_name: Name of the agent
        status: Status message
        
    Returns:
        List of Slack blocks
    """
    # Emoji mapping for different agents
    agent_emojis = {
        "hubspot": "📊",
        "slack": "💬",
        "jira": "🎯",
        "pendo": "📈"
    }
    
    emoji = agent_emojis.get(agent_name.lower(), "🤖")
    
    return [
        {
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": f"{emoji} *{agent_name.upper()}*: {status}"
                }
            ]
        }
    ]


def format_progress_update(message: str) -> List[Dict[str, Any]]:
    """
    Format a general progress update.
    
    Args:
        message: Progress message
        
    Returns:
        List of Slack blocks
    """
    return [
        {
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": f"⏳ {message}"
                }
            ]
        }
    ]


def format_final_report(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Format the final investigation report with rich formatting.
    
    Args:
        result: Final result from the graph
        
    Returns:
        List of Slack blocks
    """
    # Extract report sections
    final_report = result.get("final_report", "No report generated")
    intro = result.get("intro", "")
    recommendations = result.get("recommendations", "")
    agents_used = result.get("selected_agents", [])
    investigation_objective = result.get("investigation_objective", "")
    agent_insights = result.get("agent_insights", "")
    
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "📊 Investigation Complete",
                "emoji": True
            }
        }
    ]
    
    # Add investigation objective if available
    if investigation_objective:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Objective:* {investigation_objective}"
            }
        })
    
    blocks.append({"type": "divider"})
    
    # Executive Summary
    if intro:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "*📝 Executive Summary*"
            }
        })
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": _truncate_text(intro, 2000)
            }
        })
        blocks.append({"type": "divider"})
    
    # Main Report
    if isinstance(final_report, list) and final_report:
        report_text = final_report[0] if final_report else ""
    else:
        report_text = str(final_report) if final_report else ""
    
    if report_text and report_text != "No report generated":
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "*🔍 Key Findings*"
            }
        })
        
        # Split long reports into multiple blocks
        if len(report_text) > 2000:
            chunks = [report_text[i:i+2000] for i in range(0, len(report_text), 2000)]
            for i, chunk in enumerate(chunks[:3]):  # Max 3 chunks
                blocks.append({
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": chunk
                    }
                })
        else:
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": report_text
                }
            })
        blocks.append({"type": "divider"})
    
    # Agent Insights
    if agent_insights:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "*🤖 Agent Insights*"
            }
        })
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": _truncate_text(agent_insights, 2000)
            }
        })
        blocks.append({"type": "divider"})
    
    # Recommendations
    if recommendations:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "*💡 Recommendations*"
            }
        })
        
        # Parse recommendations if it's a string
        rec_text = str(recommendations) if recommendations else ""
        
        # Try to format as bullet points if not already
        if rec_text and not rec_text.startswith("•"):
            # Split by newlines or periods to create bullet points
            lines = [line.strip() for line in rec_text.split('\n') if line.strip()]
            if len(lines) > 1:
                rec_text = "\n".join([f"• {line}" for line in lines[:5]])  # Max 5 recommendations
        
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": _truncate_text(rec_text, 2000)
            }
        })
        blocks.append({"type": "divider"})
    
    # Metadata footer
    metadata_parts = []
    
    if agents_used:
        agents_text = ", ".join([f"`{agent}`" for agent in agents_used])
        metadata_parts.append(f"*Data sources:* {agents_text}")
    
    if result.get("investigation_complete"):
        metadata_parts.append("*Status:* ✅ Complete")
    
    if metadata_parts:
        blocks.append({
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": " | ".join(metadata_parts)
                }
            ]
        })
    
    return blocks


def format_error_message(error: str) -> List[Dict[str, Any]]:
    """
    Format an error message.
    
    Args:
        error: Error message
        
    Returns:
        List of Slack blocks
    """
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"❌ *Error:* {error}"
            }
        }
    ]


def format_timeout_message() -> List[Dict[str, Any]]:
    """
    Format a timeout message.
    
    Returns:
        List of Slack blocks
    """
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "⏱️ *Investigation timed out*\n\nThe investigation took too long to complete. Please try again with a more specific query."
            }
        }
    ]


def _truncate_text(text: str, max_length: int = 2000) -> str:
    """
    Truncate text to maximum length for Slack blocks.
    
    Args:
        text: Text to truncate
        max_length: Maximum length
        
    Returns:
        Truncated text
    """
    if not text:
        return ""
    
    if len(text) <= max_length:
        return text
    
    # Truncate and add ellipsis
    return text[:max_length-3] + "..."


def format_investigation_summary(
    query: str,
    duration: Optional[float] = None,
    agents_used: Optional[List[str]] = None
) -> List[Dict[str, Any]]:
    """
    Format an investigation summary.
    
    Args:
        query: Original query
        duration: Investigation duration in seconds
        agents_used: List of agents used
        
    Returns:
        List of Slack blocks
    """
    blocks = [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Investigation Summary*\n\n*Query:* {query}"
            }
        }
    ]
    
    metadata = []
    
    if duration:
        minutes = int(duration // 60)
        seconds = int(duration % 60)
        if minutes > 0:
            metadata.append(f"*Duration:* {minutes}m {seconds}s")
        else:
            metadata.append(f"*Duration:* {seconds}s")
    
    if agents_used:
        metadata.append(f"*Agents:* {', '.join(agents_used)}")
    
    if metadata:
        blocks.append({
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": " | ".join(metadata)
                }
            ]
        })
    
    return blocks


def format_status_tracker(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Format the investigation status tracker with task progress and supervisor decisions.
    
    This creates a single message that updates throughout the investigation showing:
    - Task progress with checkboxes
    - Supervisor decision history
    - Last updated timestamp
    
    Args:
        result: Current state including tasks and decision history
        
    Returns:
        List of Slack blocks for status message
    """
    from datetime import datetime
    
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "🔍 Investigation Status",
                "emoji": True
            }
        }
    ]
    
    # Task Progress Section
    investigation_tasks = result.get('investigation_tasks', [])
    investigation_objective = result.get('investigation_objective', '')
    
    if investigation_tasks:
        completed_count = sum(1 for t in investigation_tasks if t.get('completed', False))
        total_tasks = len(investigation_tasks)
        
        # Progress header
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*📋 Task Progress* ({completed_count}/{total_tasks} completed)"
            }
        })
        
        # Task list
        task_lines = []
        for task in sorted(investigation_tasks, key=lambda x: x['priority']):
            status_icon = "✅" if task.get('completed', False) else "⬜"
            task_line = f"{status_icon} *Task {task['id']}* [{task['agent'].upper()}]: {task['description']}"
            task_lines.append(task_line)
        
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "\n".join(task_lines)
            }
        })
        
        blocks.append({"type": "divider"})
    
    # Supervisor Decisions Section
    decision_history = result.get('supervisor_decision_history', [])
    
    if decision_history:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "*📊 Supervisor Decisions*"
            }
        })
        
        # Format each decision with timestamp
        decision_lines = []
        for decision in decision_history:
            content = decision.get('content', '')
            timestamp = decision.get('timestamp', '')
            
            # Parse timestamp for display
            try:
                dt = datetime.fromisoformat(timestamp)
                time_str = dt.strftime("%H:%M:%S")
            except:
                time_str = "unknown time"
            
            decision_lines.append(f"• `[{time_str}]` {content}")
        
        # Split into multiple blocks if needed (each block max ~3000 chars)
        decision_text = "\n\n".join(decision_lines)
        if len(decision_text) > 2500:
            # Split into chunks
            chunks = []
            current_chunk = []
            current_length = 0
            
            for line in decision_lines:
                if current_length + len(line) > 2500:
                    chunks.append("\n\n".join(current_chunk))
                    current_chunk = [line]
                    current_length = len(line)
                else:
                    current_chunk.append(line)
                    current_length += len(line)
            
            if current_chunk:
                chunks.append("\n\n".join(current_chunk))
            
            for chunk in chunks:
                blocks.append({
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": chunk
                    }
                })
        else:
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": decision_text
                }
            })
        
        blocks.append({"type": "divider"})
    
    # Agent Activity Section
    agent_progress = result.get('agent_progress_history', [])
    
    if agent_progress:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "*🤖 Agent Activity*"
            }
        })
        
        # Format each agent activity with timestamp
        activity_lines = []
        for entry in agent_progress:
            agent_name = entry.get('agent_name', 'unknown')
            status = entry.get('status', '')
            timestamp = entry.get('timestamp', '')
            findings = entry.get('findings', '')  # Only present on completion
            
            # Parse timestamp for display
            try:
                dt = datetime.fromisoformat(timestamp)
                time_str = dt.strftime("%H:%M:%S")
            except:
                time_str = "unknown time"
            
            # Build activity line
            activity_line = f"• `[{time_str}]` {status}"
            
            # Add findings if present (completion event)
            if findings:
                activity_line += f"\n  _Findings: {findings}_"
            
            activity_lines.append(activity_line)
        
        # Display activity updates
        activity_text = "\n\n".join(activity_lines)
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": activity_text
            }
        })
        
        blocks.append({"type": "divider"})
    
    # Report Progress Section
    report_progress = result.get('report_progress_history', [])
    
    if report_progress:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "*📝 Report Generation*"
            }
        })
        
        # Format each progress entry with timestamp
        progress_lines = []
        for entry in report_progress:
            status = entry.get('status', '')
            timestamp = entry.get('timestamp', '')
            
            # Parse timestamp for display
            try:
                dt = datetime.fromisoformat(timestamp)
                time_str = dt.strftime("%H:%M:%S")
            except:
                time_str = "unknown time"
            
            progress_lines.append(f"• `[{time_str}]` {status}")
        
        # Display progress updates
        progress_text = "\n".join(progress_lines)
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": progress_text
            }
        })
    
    # Footer with last updated time
    blocks.append({"type": "divider"})
    blocks.append({
        "type": "context",
        "elements": [{
            "type": "mrkdwn",
            "text": f"_Last updated: {datetime.now().strftime('%H:%M:%S UTC')}_"
        }]
    })
    
    return blocks


def _get_emoji_font_name():
    """Get the name of the emoji font if available, otherwise return standard font."""
    global _EMOJI_FONT_AVAILABLE
    
    if _EMOJI_FONT_AVAILABLE is None:
        # Try to register emoji font on first use
        try:
            emoji_font_path = os.path.join(os.path.dirname(__file__), '..', 'resources', 'fonts', 'NotoEmoji-Regular.ttf')
            if os.path.exists(emoji_font_path):
                emoji_font = TTFont(_EMOJI_FONT_NAME, emoji_font_path)
                pdfmetrics.registerFont(emoji_font)
                _EMOJI_FONT_AVAILABLE = True
                logger.info(f"Successfully registered {_EMOJI_FONT_NAME} font for emoji support")
            else:
                _EMOJI_FONT_AVAILABLE = False
                logger.warning(f"Emoji font not found at {emoji_font_path} - using text equivalents")
        except Exception as e:
            _EMOJI_FONT_AVAILABLE = False
            logger.warning(f"Failed to register emoji font: {e} - using text equivalents")
    
    return _EMOJI_FONT_NAME if _EMOJI_FONT_AVAILABLE else 'Helvetica'


def _process_inline_formatting(text: str, emoji_font_available: bool) -> str:
    """
    Process all inline formatting including bold, italic, code, and emoji wrapping.
    This is a centralized function to ensure consistent formatting everywhere.
    """
    # Bold text
    text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)
    # Italic text
    text = re.sub(r'\*(.*?)\*', r'<i>\1</i>', text)
    # Inline code
    text = re.sub(r'`(.*?)`', r'<font name="Courier" size="9" backColor="#f1f5f9">\1</font>', text)
    
    # Wrap emojis with font tags if emoji font is available
    if emoji_font_available:
        text = wrap_emojis_with_font_tags(text)
    
    return text


def _parse_markdown_to_elements(markdown_text: str):
    """Parse markdown text into ReportLab elements with hybrid font support."""
    # Register emoji font (will set global flag)
    emoji_font_available = _get_emoji_font_name() == 'NotoEmoji'
    
    # Log emoji font status for debugging
    logger.info(f"Emoji font available: {emoji_font_available}")
    
    # If emoji font is not available, fall back to text equivalents
    if not emoji_font_available:
        markdown_text = replace_emojis_for_pdf(markdown_text)
        logger.info("Using emoji text equivalents (no emoji font)")
    else:
        logger.info("Using NotoEmoji font for emoji rendering")
    
    styles = getSampleStyleSheet()
    
    # Define custom styles using Helvetica as base (emoji handled inline)
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=HexColor('#1a365d'),
        spaceAfter=20,
        spaceBefore=10,
        fontName='Helvetica-Bold'
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=HexColor('#2d3748'),
        spaceAfter=12,
        spaceBefore=18,
        fontName='Helvetica-Bold'
    )
    
    subheading_style = ParagraphStyle(
        'CustomSubheading',
        parent=styles['Heading3'],
        fontSize=14,
        textColor=HexColor('#4a5568'),
        spaceAfter=8,
        spaceBefore=12,
        fontName='Helvetica-Bold'
    )
    
    h4_style = ParagraphStyle(
        'CustomH4',
        parent=styles['Heading3'],
        fontSize=12,
        textColor=HexColor('#4a5568'),
        spaceAfter=6,
        spaceBefore=10,
        fontName='Helvetica-Bold'
    )
    
    h5_style = ParagraphStyle(
        'CustomH5',
        parent=styles['Normal'],
        fontSize=11,
        textColor=HexColor('#4a5568'),
        spaceAfter=4,
        spaceBefore=8,
        fontName='Helvetica-Bold'
    )
    
    h6_style = ParagraphStyle(
        'CustomH6',
        parent=styles['Normal'],
        fontSize=10,
        textColor=HexColor('#718096'),
        spaceAfter=4,
        spaceBefore=6,
        fontName='Helvetica-Bold'
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['Normal'],
        fontSize=11,
        textColor=HexColor('#333333'),
        spaceAfter=8,
        alignment=0,  # Left align
        fontName='Helvetica'
    )
    
    code_style = ParagraphStyle(
        'CustomCode',
        parent=styles['Code'],
        fontSize=9,
        textColor=HexColor('#333333'),
        backColor=HexColor('#f1f5f9'),
        leftIndent=10,
        spaceAfter=8,
        fontName='Courier'  # Keep Courier for code blocks
    )
    
    elements = []
    lines = markdown_text.split('\n')
    current_paragraph = []
    in_code_block = False
    
    for line in lines:
        line = line.rstrip()
        
        # Handle code blocks
        if line.startswith('```'):
            if current_paragraph:
                elements.append(Paragraph(' '.join(current_paragraph), body_style))
                current_paragraph = []
            in_code_block = not in_code_block
            continue
        
        if in_code_block:
            elements.append(Paragraph(line or ' ', code_style))
            continue
        
        # Handle headers - apply ALL inline formatting
        if line.startswith('# '):
            if current_paragraph:
                text = ' '.join(current_paragraph)
                text = _process_inline_formatting(text, emoji_font_available)
                elements.append(Paragraph(text, body_style))
                current_paragraph = []
            text = _process_inline_formatting(line[2:], emoji_font_available)
            elements.append(Paragraph(text, title_style))
            elements.append(Spacer(1, 6))
            
        elif line.startswith('## '):
            if current_paragraph:
                text = ' '.join(current_paragraph)
                text = _process_inline_formatting(text, emoji_font_available)
                elements.append(Paragraph(text, body_style))
                current_paragraph = []
            text = _process_inline_formatting(line[3:], emoji_font_available)
            elements.append(Paragraph(text, heading_style))
            
        elif line.startswith('### '):
            if current_paragraph:
                text = ' '.join(current_paragraph)
                text = _process_inline_formatting(text, emoji_font_available)
                elements.append(Paragraph(text, body_style))
                current_paragraph = []
            text = _process_inline_formatting(line[4:], emoji_font_available)
            elements.append(Paragraph(text, subheading_style))
            
        elif line.startswith('#### '):
            if current_paragraph:
                text = ' '.join(current_paragraph)
                text = _process_inline_formatting(text, emoji_font_available)
                elements.append(Paragraph(text, body_style))
                current_paragraph = []
            text = _process_inline_formatting(line[5:], emoji_font_available)
            elements.append(Paragraph(text, h4_style))
            
        elif line.startswith('##### '):
            if current_paragraph:
                text = ' '.join(current_paragraph)
                text = _process_inline_formatting(text, emoji_font_available)
                elements.append(Paragraph(text, body_style))
                current_paragraph = []
            text = _process_inline_formatting(line[6:], emoji_font_available)
            elements.append(Paragraph(text, h5_style))
            
        elif line.startswith('###### '):
            if current_paragraph:
                text = ' '.join(current_paragraph)
                text = _process_inline_formatting(text, emoji_font_available)
                elements.append(Paragraph(text, body_style))
                current_paragraph = []
            text = _process_inline_formatting(line[7:], emoji_font_available)
            elements.append(Paragraph(text, h6_style))
            
        # Handle bullet points - apply ALL inline formatting
        elif line.startswith('- ') or line.startswith('* '):
            if current_paragraph:
                text = ' '.join(current_paragraph)
                text = _process_inline_formatting(text, emoji_font_available)
                elements.append(Paragraph(text, body_style))
                current_paragraph = []
            bullet_text = f"• {line[2:]}"
            bullet_text = _process_inline_formatting(bullet_text, emoji_font_available)
            bullet_style = ParagraphStyle(
                'Bullet',
                parent=body_style,
                leftIndent=20,
                bulletIndent=10
            )
            elements.append(Paragraph(bullet_text, bullet_style))
            
        # Handle numbered lists - apply ALL inline formatting
        elif re.match(r'^\d+\. ', line):
            if current_paragraph:
                text = ' '.join(current_paragraph)
                text = _process_inline_formatting(text, emoji_font_available)
                elements.append(Paragraph(text, body_style))
                current_paragraph = []
            text = _process_inline_formatting(line, emoji_font_available)
            elements.append(Paragraph(text, body_style))
            
        # Handle empty lines
        elif line == '':
            if current_paragraph:
                elements.append(Paragraph(' '.join(current_paragraph), body_style))
                current_paragraph = []
            elements.append(Spacer(1, 6))
            
        # Regular text - apply ALL inline formatting
        else:
            processed_line = _process_inline_formatting(line, emoji_font_available)
            current_paragraph.append(processed_line)
    
    # Handle any remaining paragraph - apply ALL inline formatting
    if current_paragraph:
        paragraph_text = ' '.join(current_paragraph)
        elements.append(Paragraph(paragraph_text, body_style))
    
    return elements


async def upload_report_as_file(
    app_client,
    channel: str,
    thread_ts: str,
    report_content: str,
    result: Dict[str, Any]
) -> bool:
    """
    Upload investigation report as a PDF file attachment to Slack.
    
    Args:
        app_client: Slack app client for file uploads
        channel: Slack channel ID
        thread_ts: Thread timestamp
        report_content: Full report content as markdown
        result: Investigation result for metadata
        
    Returns:
        bool: True if upload successful, False otherwise
    """
    try:
        # Create temporary PDF file
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as temp_pdf:
            temp_pdf_path = temp_pdf.name
        
        # Create PDF document using ReportLab
        doc = SimpleDocTemplate(
            temp_pdf_path,
            pagesize=A4,
            leftMargin=1*inch,
            rightMargin=1*inch,
            topMargin=1*inch,
            bottomMargin=1*inch
        )
        
        elements = []
        
        # Parse markdown content and add to elements (no redundant header)
        markdown_elements = _parse_markdown_to_elements(report_content)
        elements.extend(markdown_elements)
        
        # Build PDF
        doc.build(elements)
        
        # Generate filename
        investigation_title = result.get("investigation_title", "Investigation Report")
        # Sanitize filename
        safe_title = "".join(c for c in investigation_title if c.isalnum() or c in (' ', '-', '_')).strip()
        filename = f"{safe_title}.pdf" if safe_title else "investigation_report.pdf"
        
        # Upload PDF file using Slack client
        upload_response = await app_client.files_upload_v2(
            channel=channel,
            file=temp_pdf_path,
            filename=filename,
            title=investigation_title,
            initial_comment=_create_file_upload_summary(result),
            thread_ts=thread_ts
        )
        
        # Clean up temporary file
        os.unlink(temp_pdf_path)
        
        if upload_response.get("ok"):
            logger.info(f"Successfully uploaded report PDF to Slack: {filename}")
            return True
        else:
            error = upload_response.get("error", "Unknown error")
            logger.error(f"Failed to upload report PDF: {error}")
            return False
            
    except Exception as e:
        logger.error(f"Error uploading report PDF: {str(e)}")
        # Clean up temp file if it exists
        try:
            if 'temp_pdf_path' in locals():
                os.unlink(temp_pdf_path)
        except:
            pass
        return False


def _create_file_upload_summary(result: Dict[str, Any]) -> str:
    """
    Create a summary comment for file upload.
    
    Args:
        result: Investigation result
        
    Returns:
        str: Summary text for file upload comment
    """
    objective = result.get("investigation_objective", "")
    agents_used = result.get("selected_agents", [])
    
    summary_parts = [""]
    
    # if objective:
    #     # summary_parts.append(f"**Objective:** {objective}")
    
    # if agents_used:
    #     data_sources = ", ".join([agent.upper() for agent in agents_used])
    #     # summary_parts.append(f"**Data Sources:** {data_sources}")
    
    # # Add key highlights if available
    # intro = result.get("intro", "")
    # if intro and len(intro) > 100:
    #     # Extract first sentence or first 200 chars as preview
    #     preview = intro.split('.')[0] if '.' in intro else intro[:200]
    #     summary_parts.append(f"**Key Finding:** {preview}...")
    
    summary_parts.append("📁 *Download the attached PDF for the complete report with detailed insights, recommendations, and data appendix.*")
    
    return "\n\n".join(summary_parts)


def should_upload_as_file(result: Dict[str, Any]) -> bool:
    """
    Determine if report should be uploaded as file based on size.
    
    Args:
        result: Investigation result
        
    Returns:
        bool: True if should upload as file, False if can use blocks
    """
    # Extract the full report content
    final_report = result.get("final_report", "")
    
    if isinstance(final_report, list) and final_report:
        report_text = final_report[0]
    else:
        report_text = str(final_report)
    
    # Check if report exceeds reasonable size for Slack blocks
    # Conservative threshold accounting for block formatting overhead
    return len(report_text) > 6000  # Much lower than the 8776 that failed


async def format_final_report_with_file_upload(
    app_client,
    channel: str,
    thread_ts: str,
    result: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Format final report, using file upload for large reports.
    
    Args:
        app_client: Slack app client
        channel: Channel ID
        thread_ts: Thread timestamp
        result: Investigation result
        
    Returns:
        Dict containing either blocks or upload status
    """
    try:
        if should_upload_as_file(result):
            logger.info("Report is large - uploading as file attachment")
            
            # Extract the full report content
            final_report = result.get("final_report", "")
            if isinstance(final_report, list) and final_report:
                report_content = final_report[0]
            else:
                report_content = str(final_report)
            
            # Upload as file
            upload_success = await upload_report_as_file(
                app_client=app_client,
                channel=channel,
                thread_ts=thread_ts,
                report_content=report_content,
                result=result
            )
            
            if upload_success:
                return {
                    "upload_success": True,
                    "message": "Report uploaded as file attachment"
                }
            else:
                # Fall back to truncated blocks if upload fails
                logger.warning("File upload failed, falling back to truncated blocks")
                return {
                    "upload_success": False,
                    "blocks": format_final_report(result),
                    "fallback_message": "⚠️ Report was too large for file upload. Showing truncated version above."
                }
        else:
            # Use regular block formatting for smaller reports
            logger.info("Report is small enough for blocks - using regular formatting")
            return {
                "upload_success": False,
                "blocks": format_final_report(result)
            }
            
    except Exception as e:
        logger.error(f"Error in format_final_report_with_file_upload: {str(e)}")
        # Emergency fallback to basic blocks
        return {
            "upload_success": False,
            "blocks": format_final_report(result),
            "error": f"Error processing report: {str(e)}"
        }
