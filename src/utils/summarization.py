"""
Chunked Summarization Utilities

Handles large tool outputs by splitting them into manageable chunks
and summarizing each chunk to prevent context window overflow.
"""

from typing import Optional
from langchain_core.messages.utils import count_tokens_approximately


async def summarize_large_content(
    content: str,
    context_str: str,
    tool_name: str,
    agent_type: str = "investigation"
) -> str:
    """
    Recursively summarize content in 19,500 character chunks.
    
    Args:
        content: The tool output content to summarize
        context_str: Context from recent messages
        tool_name: Name of the tool that produced the output
        agent_type: Type of agent for context-specific prompts
        
    Returns:
        Concatenated summaries of all chunks
    """
    CHUNK_SIZE = 19500
    MAX_CHUNKS = 5  # Safety limit to prevent infinite loops
    
    if len(content) <= CHUNK_SIZE:
        # Content fits in one chunk - summarize normally
        return await summarize_chunk(content, context_str, tool_name, agent_type, chunk_info=None)
    
    # Content needs chunking
    summaries = []
    chunks = []
    
    # Split into chunks
    for i in range(0, len(content), CHUNK_SIZE):
        if len(chunks) >= MAX_CHUNKS:
            # Hit safety limit - include truncation notice
            remaining = len(content) - i
            summaries.append(f"\n[TRUNCATED: {remaining} characters omitted due to safety limit]")
            break
        chunks.append(content[i:i + CHUNK_SIZE])
    
    # Summarize each chunk
    total_chunks = len(chunks)
    for idx, chunk in enumerate(chunks, 1):
        chunk_info = f"Part {idx}/{total_chunks}"
        summary = await summarize_chunk(chunk, context_str, tool_name, agent_type, chunk_info)
        summaries.append(summary)
    
    # Concatenate with clear separators
    return "\n\n---\n\n".join(summaries)


async def summarize_chunk(
    content: str,
    context_str: str,
    tool_name: str,
    agent_type: str,
    chunk_info: Optional[str]
) -> str:
    """
    Summarize a single chunk of content.
    
    Args:
        content: Content chunk to summarize
        context_str: Context from recent messages
        tool_name: Name of the tool
        agent_type: Type of agent for context-specific prompts
        chunk_info: Optional label like "Part 1/3"
        
    Returns:
        Formatted summary with metadata
    """
    from src.llm_factory import create_llm
    from src.state_schemas import ToolOutputSummary
    
    llm = create_llm(model_name="claude-sonnet-4-20250514")
    
    chunk_prefix = f" ({chunk_info})" if chunk_info else ""
    
    # Customize prompt based on agent type
    context_specific_instructions = _get_context_instructions(agent_type)
    
    summary_prompt = f"""TASK: Summarize this tool output{chunk_prefix} while preserving ALL critical information.

⚠️ CONSTRAINT: Preserve ALL factual data exactly as provided. DO NOT add interpretations, generate missing metrics, or infer business impacts not explicitly stated in the tool output. Your summary must be a faithful condensation of the actual data retrieved, not an analysis with added conclusions.

FORBIDDEN: Creating percentages, dollar amounts, user counts, or trend statements not present in the original tool output.
REQUIRED: Maintain complete factual accuracy while condensing content.

CONTEXT (Last few messages):
{context_str}

TOOL OUTPUT TO SUMMARIZE:
Tool Name: {tool_name}
Original Length: {len(content)} characters

{content}

TASK:
Generate a comprehensive summary that integrates all important information into well-structured text, plus extract critical data separately.

FORMAT YOUR RESPONSE AS:
1. content_summary: Write a detailed summary that naturally incorporates:
{context_specific_instructions}
   - Action items and next steps
   - Any data quality observations

2. critical_data: Extract only the most essential metrics, IDs, dates, and numerical data that must be preserved for citations

Target: Less than 2000 tokens while maintaining complete data integrity."""

    try:
        structured_llm = llm.with_structured_output(ToolOutputSummary)
        summary_result = await structured_llm.ainvoke(summary_prompt)
        
        token_estimate = count_tokens_approximately(summary_result.content_summary)
        
        formatted = f"""[SUMMARIZED{chunk_prefix}: {len(content)} chars → ~{token_estimate} tokens]

{summary_result.content_summary}

{f"Critical Data: {summary_result.critical_data}" if summary_result.critical_data else ""}"""
        
        return formatted
        
    except Exception as e:
        # If summarization fails, return truncated content with error notice
        print(f"Warning: Chunk summarization failed: {e}")
        truncated = content[:2000] + "..." if len(content) > 2000 else content
        return f"[SUMMARIZATION FAILED - Raw content truncated]: {truncated}"


def _get_context_instructions(agent_type: str) -> str:
    """Get context-specific summarization instructions based on agent type."""
    
    instructions_map = {
        "hubspot": """   - Key findings and insights from HubSpot ticket data
   - Important entities (people, companies, tickets, product tags) mentioned
   - Critical metrics and ticket status information
   - Product pipeline stages and related data""",
        
        "jira": """   - Key findings and insights from Jira project data
   - Important issues, epics, sprints, and projects mentioned
   - Critical dates, assignees, and project metrics
   - Status updates and workflow changes
   - Priority issues and blockers identified""",
        
        "pendo": """   - Key findings and insights from Pendo analytics data
   - Important pages, features, and user behaviors mentioned
   - Critical metrics, conversion rates, and engagement numbers
   - User segments and adoption patterns
   - Product usage trends and anomalies identified
   - IMPORTANT: Keep names attached to their corresponding IDs for pages and features""",
        
        "slack": """   - Key findings and insights from Slack communications
   - Important channels, users, and message threads mentioned
   - Critical dates, timestamps, and communication metrics
   - Communication patterns and sentiment observations""",
        
        "investigation": """   - Key findings and insights
   - Important entities mentioned
   - Critical metrics and numbers in context"""
    }
    
    return instructions_map.get(agent_type, instructions_map["investigation"])
