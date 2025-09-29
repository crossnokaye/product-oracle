"""
Slack Formatters for Product Oracle v2
Rich Block Kit formatting for all Slack message types.
"""

import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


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
    
    # Default format for unknown interrupt types
    return [{
        "type": "section",
        "text": {
            "type": "mrkdwn",
            "text": f"*Input needed:*\n{str(value)}"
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
    blocks.append({
        "type": "context",
        "elements": [{
            "type": "mrkdwn",
            "text": "_💡 Reply in this thread to provide additional context, or say 'skip' to proceed without it_"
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
    blocks.append({
        "type": "context",
        "elements": [{
            "type": "mrkdwn",
            "text": "_✅ Reply 'approve' to proceed or provide feedback for changes_"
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
