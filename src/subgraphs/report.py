"""
Simplified Report Subgraph for Product Oracle v2

Single-pass report generation with flexible structure determined by LLM.
Eliminates redundancy through unified generation approach while maintaining
transparency through comprehensive appendices.

Key Features:
- 2-node architecture (generate → finalize)
- Flexible report structure with mandatory Executive Summary and Recommendations
- Messages as single source of truth
- Comprehensive detail with no length constraints
- Full transparency through appendices
"""

import datetime
from typing import Any, Dict, Literal

# LangChain imports
from langchain_core.messages import AIMessage, SystemMessage
from langchain_core.messages.utils import count_tokens_approximately
from langgraph.config import RunnableConfig, get_stream_writer

# LangGraph imports
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

# State schemas
from src.state_schemas import OverallState, SimplifiedReportOutput

# Import retry handler
from src.utils.retry_handler import with_retry

# ========== Helper Functions (Reused from report.py) ==========


def _emit_report_progress(node_name: str, status: str):
    """
    Emit a custom stream event for report progress updates.

    Args:
        node_name: Name of the report node executing
        status: Status message describing what's happening
    """
    try:
        from datetime import timezone

        writer = get_stream_writer()
        if writer:
            writer(
                {
                    "type": "report_progress",
                    "node_name": node_name,
                    "status": status,
                    "timestamp": datetime.datetime.now(timezone.utc).isoformat(),
                }
            )
            print(f"[REPORT PROGRESS] {node_name}: {status}")
    except Exception as e:
        print(f"Warning: Could not emit report progress event: {e}")


def write_messages_debug(messages):
    """Write formatted messages data to debug file for inspection."""
    try:
        import os

        debug_path = os.path.join("tests", "debug_messages.txt")

        with open(debug_path, "w", encoding="utf-8") as f:
            f.write("DEBUG MESSAGES LOG\n")
            f.write("=" * 50 + "\n\n")

            if not messages:
                f.write("No messages to display.\n")
                return

            for i, msg in enumerate(messages, 1):
                f.write(f"=== MESSAGE {i} ===\n")

                # Extract message type
                msg_type = (
                    msg.__class__.__name__ if hasattr(msg, "__class__") else "Unknown"
                )
                f.write(f"Type: {msg_type}\n")

                # Extract agent name if available
                if hasattr(msg, "name") and msg.name:
                    f.write(f"Agent: {msg.name}\n")

                # Extract and format content
                content = ""
                if hasattr(msg, "content"):
                    if isinstance(msg.content, str):
                        content = msg.content
                    elif isinstance(msg.content, list):
                        content_parts = []
                        for part in msg.content:
                            if isinstance(part, dict):
                                if part.get("type") == "text":
                                    content_parts.append(part.get("text", ""))
                                elif part.get("type") == "tool_use":
                                    content_parts.append(
                                        f"[TOOL_USE: {part.get('name', 'unknown')}]"
                                    )
                            else:
                                content_parts.append(str(part))
                        content = " ".join(content_parts)
                    else:
                        content = str(msg.content)

                f.write(f"Content: {content}\n")

                # Extract tool calls if available
                if hasattr(msg, "tool_calls") and msg.tool_calls:
                    f.write("Tool Calls:\n")
                    for tool_call in msg.tool_calls:
                        tool_name = tool_call.get("name", "unknown")
                        tool_args = tool_call.get("args", {})
                        f.write(f"  - Tool: {tool_name}\n")
                        if tool_args:
                            args_str = ", ".join(
                                [f"{k}={v}" for k, v in tool_args.items()]
                            )
                            f.write(f"    Args: {args_str}\n")

                if hasattr(msg, "tool_call_id") and msg.tool_call_id:
                    f.write(f"Tool Call ID: {msg.tool_call_id}\n")

                if msg_type == "ToolMessage":
                    if hasattr(msg, "name") and msg.name:
                        f.write(f"Tool Name: {msg.name}\n")

                f.write("\n" + "-" * 30 + "\n\n")

            f.write(f"Total Messages: {len(messages)}\n")
            f.write(
                f"Generated at: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            )

    except Exception as e:
        print(f"Debug write failed: {e}")


def write_final_report_debug(final_report):
    """Write final report markdown data to debug file for inspection."""
    try:
        import os

        debug_path = os.path.join("tests", "final_report.md")

        with open(debug_path, "w", encoding="utf-8") as f:
            if not final_report:
                f.write("# Final Report\n\nNo final report content available.\n")
                return

            if isinstance(final_report, list) and len(final_report) > 0:
                report_content = final_report[0]
            elif isinstance(final_report, str):
                report_content = final_report
            else:
                f.write("# Final Report\n\nInvalid final report format.\n")
                return

            f.write(report_content)

    except Exception as e:
        print(f"Final report debug write failed: {e}")


def format_task_progress_for_pdf(task_progress: str) -> str:
    """
    Format task progress with proper spacing for PDF rendering.
    Ensures tasks and their findings (→ lines) are on separate lines with proper spacing.
    """
    if not task_progress:
        return ""

    lines = task_progress.split("\n")
    formatted_lines = []

    for i, line in enumerate(lines):
        stripped = line.strip()

        # Section headers - add with extra spacing
        if any(
            header in line
            for header in [
                "**User's Query**:",
                "**Objective**:",
                "**Tasks**:",
                "**Progress**:",
            ]
        ):
            formatted_lines.append(line)
            # formatted_lines.append('')
            formatted_lines.append("")
            continue

        # Task lines (✅ or ⬜) - check if finding is on same line
        if stripped.startswith(("✅", "⬜")):
            # Check if there's a → on the same line
            if "→" in line:
                # Split at the arrow
                parts = line.split("→", 1)
                task_part = parts[0].rstrip()
                finding_part = "→ " + parts[1].strip() if len(parts) > 1 else ""

                # Add task line
                formatted_lines.append(task_part)
                formatted_lines.append("")

                # Add finding line if present
                if finding_part:
                    formatted_lines.append(finding_part)
                    formatted_lines.append("")
            else:
                # No arrow on this line, add normally
                formatted_lines.append(line)
                formatted_lines.append("")
            continue

        # Finding lines that start with → (might be on their own line already)
        if stripped.startswith("→"):
            formatted_lines.append(line)
            formatted_lines.append("")
            continue

        # Separator lines
        if stripped == "---":
            formatted_lines.append(line)
            formatted_lines.append("")
            formatted_lines.append("")
            continue

        # Regular lines
        formatted_lines.append(line)

    return "\n".join(formatted_lines)


def format_messages_debug(messages) -> str:
    """Format message history as readable markdown for transparency."""
    if not messages:
        return "No message history available."

    lines = ["### Investigation Message History"]
    lines.append("")
    lines.append(
        "*Complete decision log showing the AI's reasoning and data gathering process:*"
    )
    lines.append("")

    for i, msg in enumerate(messages, 1):
        lines.append(f"#### Message {i}")
        lines.append("")

        msg_type = msg.__class__.__name__ if hasattr(msg, "__class__") else "Unknown"
        lines.append(f"**Type**: {msg_type}")

        if hasattr(msg, "name") and msg.name:
            lines.append(f"**Agent**: {msg.name}")

        content = ""
        if hasattr(msg, "content"):
            if isinstance(msg.content, str):
                content = msg.content
            elif isinstance(msg.content, list):
                content_parts = []
                for part in msg.content:
                    if isinstance(part, dict):
                        if part.get("type") == "text":
                            content_parts.append(part.get("text", ""))
                        elif part.get("type") == "tool_use":
                            content_parts.append(
                                f"[TOOL_USE: {part.get('name', 'unknown')}]"
                            )
                    else:
                        content_parts.append(str(part))
                content = " ".join(content_parts)
            else:
                content = str(msg.content)

        lines.append("")
        lines.append("**Content**:")
        lines.append("```")
        lines.append(content)  # Show all content, no truncation
        lines.append("```")
        lines.append("")

        if hasattr(msg, "tool_calls") and msg.tool_calls:
            lines.append("**Tool Calls**:")
            for tool_call in msg.tool_calls:
                tool_name = tool_call.get("name", "unknown")
                tool_args = tool_call.get("args", {})
                lines.append(f"- Tool: `{tool_name}`")
                if tool_args:
                    args_str = ", ".join([f"{k}={v}" for k, v in tool_args.items()])
                    lines.append(f"  - Args: {args_str}")
            lines.append("")

        if hasattr(msg, "tool_call_id") and msg.tool_call_id:
            lines.append(f"**Tool Call ID**: {msg.tool_call_id}")
            lines.append("")

        if msg_type == "ToolMessage":
            if hasattr(msg, "name") and msg.name:
                lines.append(f"**Tool Name**: {msg.name}")
                lines.append("")

        lines.append("---")
        lines.append("")

    lines.append(f"**Total Messages**: {len(messages)}")
    lines.append("")

    return "\n".join(lines)


def calculate_investigation_metrics(state: OverallState) -> Dict[str, Any]:
    """Calculate key metrics from the investigation."""
    investigation_tasks = state.get("investigation_tasks", [])

    total_tasks = len(investigation_tasks)
    completed_tasks = sum(1 for t in investigation_tasks if t.get("completed", False))
    completion_rate = (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0

    return {
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "completion_rate": f"{completion_rate:.0f}%",
        "agents_used": ", ".join(state.get("selected_agents", [])),
        "message_count": len(state.get("messages", [])),
    }


# ========== Report Generation Nodes ==========


@with_retry(node_name="report_generate", max_retries=2)
async def generate_report(
    state: OverallState, config: RunnableConfig = None, llm=None
) -> Command[Literal["finalize_report"]]:
    """
    Generate complete investigation report in single LLM call.

    This node replaces the multi-node sequential generation with a single
    comprehensive pass that eliminates redundancy while maintaining quality.
    The LLM has complete freedom to structure the report based on investigation
    needs, with only Executive Summary and Recommendations being mandatory.

    Args:
        state: Current investigation state
        config: LangGraph RunnableConfig (optional, used by retry wrapper)
        llm: Language model instance passed from builder
    """

    if llm is None:
        raise ValueError("LLM instance is required for report generation")

    # Emit progress update
    _emit_report_progress(
        "generate_report", "Generating comprehensive investigation report..."
    )

    # Extract investigation context
    user_query = state.get("user_query", "Investigation query not specified")
    investigation_objective = state.get("investigation_objective", "")
    task_progress_content = state.get("task_progress_content", "")
    messages = state.get("messages", [])
    selected_agents = state.get("selected_agents", [])
    date = state.get("date", datetime.datetime.now().strftime("%Y-%m-%d"))

    # Create system message with all instructions and context
    system_instructions = f"""Generate a comprehensive investigation report based on the conversation history provided.

## INVESTIGATION CONTEXT
**User Query**: {user_query}
**Objective**: {investigation_objective}
**Date**: {date}
**Data Sources**: {", ".join([agent.upper() for agent in selected_agents])}

## TASK PROGRESS TRACKER
{task_progress_content}

---

## REPORT STRUCTURE REQUIREMENTS

### MANDATORY SECTIONS:
2. **Title**
    - A simple title for the investigation report.

2. **Executive Summary**
   - High-level summary of key findings so that a Product manager at a quick glance can see what the short findings are. Think of an abstract in an academic paper. We aren't going into the greatest details because that is the purpose of the main content of the investigation report. We are just giving a quick summary of the findings. Should be roughly 2-6 sentences. The rest of the details is saved for the main content of the investigation report. It should bw like a TLDR for the reader

3. **Investigation Report (main content)**
    - Go into as much depth and detail as possible (to a rational degree) using only the data available in the complete messages log as the single source of truth. Be tactical with the information you use and only use it if it is useful and relevant. You may find a lot of useless information so make sure you are only providing what is most important. This sections can be split however you want. Make sure to be clear where each source of data you use comes from (slack, hubspot, jira, gdrive, etc.). Use quotations from actual messages history data and raw data to support your findings as much as possible. Channel your investigator energy and deliver a great report to answer the user's query! The content and detail of this section will depend on the type of query you are investigating and please make the report proportional too that. We also don't want a very long and verbose report that the user will get no value off of because it is too long or has too much redundant detail. Be very tactical with what you include. In general, please don't create a report that is more than 20000 characters (chars) long. This should roughly equate to 4000 words. Small reports should be less than 5000 characters or 1000 words. So keep the range between 1000 words to 4000 words long.

4. **Recommendations** 
   - Prioritized action items/Next Steps
   - CUSTOM INSTRUCTIONS: Make sure to keep your recommendations concise, honest, and realistic. Understand that while you are assiting the user in their request, that you don't come across as overreactive in your recommendations and that you keep them tempered. Your job isn't to tell them what to do, you are to recommend based on your findings. If you find common patterns or details across the data that aren't immedietely recognizeable, say them! We want the recommendations to be as smart as possible while minimizing the drama associated with them.
   - This section must be short. Just listed your quick recommendations and send them. This section should be less that 250 words. 

### FLEXIBLE INVESTIGATION CONTENT:
Structure the main investigation report based on what makes sense for this specific investigation. Consider including:
- **Key Findings**: Organized by theme or importance
- **Insights by Data Source**: If multiple sources analyzed
- **Cross-Platform Patterns**: If correlations exist across data sources
- **Detailed Analysis**: Deep dives where warranted
- **Timeline Analysis**: If relevant to investigation
- **Custom sections**: Any structure that serves the investigation

Feel free to create whatever sections make sense. The goal is to tell a complete, non-redundant story. As a reminder, you are not required to use all of these sections, these are just recommendations. Be concise and remember the <1000 to 4000 word limit.

---

## MARKDOWN STYLE GUIDE

Follow these formatting conventions for consistency:

**Headers:**
- Use `#` for main title (if needed in investigation_report)
- Use `##` for major sections (Key Findings, Cross-Platform Patterns, etc.)
- Use `###` for subsections
- Use `####` for sub-subsections

**Lists:**
- Use `-` for bullet points
- Use `1.` for numbered lists
- Indent nested lists with 2 spaces

**Emphasis:**
- Use `**bold**` for key terms and emphasis
- Use `*italic*` for subtle emphasis
- Use `> blockquotes` for important callouts

**Code/Data:**
- Use backticks for `inline code` or data values
- Use triple backticks for code blocks

**Sections:**
- Separate major sections with blank lines
---

## CRITICAL CONSTRAINTS

⚠️ **YOU MUST ONLY use information explicitly found in the conversation history. DO NOT generate, infer, or extrapolate any data points, metrics, percentages, dollar amounts, or specific details that are not directly stated in the messages.**

**FORBIDDEN:**
- Creating specific percentages (e.g., "15% decline") not in the data
- Inventing dollar amounts (e.g., "$2.3M at risk") not stated
- Making up correlation coefficients (e.g., "0.78 correlation") not calculated
- Generating precise metrics not found in the data
- Inferring business impacts not explicitly discussed

**REQUIRED:**
- Quote directly from conversation when possible
- Use phrases like "investigation revealed..." or "conversation indicated..."
- Stay general when specifics aren't provided in source data
- Acknowledge data limitations explicitly
- Be transparent about what you don't know

**IMPORTANT:** The information collected may be incomplete and almost certainly does not show the full truth. Preemptively acknowledge potential knowledge gaps to encourage the user to verify results. For example, some MCP tools may not be working correctly or provide the whole picture. Stay transparent above all else!

**REMEMBER:** Be objective. You aren't here to make definitive claims because although you have context, you don't know everything about the organization. You are doing your best with available information. There is no need for hyperbole.

---

## OUTPUT REQUIREMENTS

- **Be proportionally comprehensive**: Length limits are reliant on the type of report you are generating and its comprehensiveness. There is no minimum word count, but the maximum is less that 4000.
- **Avoid redundancy**: Each fact mentioned once, in its most logical location
- **Cite evidence**: Reference specific findings from conversation
- **Stay objective**: Present analysis, don't make definitive claims
- **Acknowledge limitations**: Note gaps in data or areas needing verification
- **Use markdown formatting**: Follow the style guide for consistency

---

## JSON OUTPUT STRUCTURE

You must return a JSON object with exactly 3 fields:

{{
  "title": "Title of the report",

  "executive_summary": "High-level C-suite summary covering key findings, metrics, strategic implications, and confidence assessment... This is the TLDR of the entire report, make it count",
  
  "investigation_report": "Main content of your investigation report.",
  
  "recommendations": "Strategic Recommendations"
}}

Each field should contain well-formatted markdown following the style guide.

---

**FINAL VALIDATION**: Before generating your response, re-read the conversation history and verify that EVERY specific claim, metric, and detail in your output can be directly traced to explicit statements in the conversation. Remove any content that cannot be sourced directly from the provided messages.

CUSTOM INSTRUCTIONS: 
    - Treat this report as if this is an academic report. Use complete body paragraphs and use as much direct and quotational evidence as possible to suppport your claims. 
    - For any authentification messages, don't mention anything about an email address associated with the authentication for any of the agents. This is because this is the credentials to allow the product oracle to find and retrieve data. Mentioning this is not necessary.
"""

    # Prepare messages for LLM: system message + conversation history
    # This passes messages directly as structured objects instead of stringifying them
    system_message = SystemMessage(content=system_instructions)

    # Combine system message with actual conversation messages
    all_messages = [system_message] + messages

    # Generate report using structured output
    try:
        print("\n" + "=" * 60)
        print("GENERATING SIMPLIFIED REPORT")
        print("=" * 60)
        print(f"System instructions length: {len(system_instructions)} characters")
        print(f"Total messages in conversation: {len(messages)}")
        print(f"Total messages to LLM (including system): {len(all_messages)}")

        # Calculate approximate token count
        total_tokens = count_tokens_approximately(all_messages)
        print(f"Approximate total tokens: {total_tokens:,}")

        # Generate report using structured output (ASYNC)
        # Pass messages directly as structured message objects instead of stringifying
        print("\n--- Generating structured report output ---")
        report_output = await llm.with_structured_output(
            SimplifiedReportOutput
        ).ainvoke(all_messages)

        print("✅ Structured output parsed")
        print(f"   Type: {type(report_output)}")
        print(f"   Model: {report_output.__class__.__name__}")

        # EXPLICIT VALIDATION: Check all required fields
        print("\n--- VALIDATING REQUIRED FIELDS ---")
        validation_errors = []

        if (
            not report_output.executive_summary
            or len(report_output.executive_summary.strip()) == 0
        ):
            validation_errors.append("executive_summary is missing or empty")
        else:
            print(
                f"✅ executive_summary: {len(report_output.executive_summary)} characters"
            )

        if (
            not report_output.investigation_report
            or len(report_output.investigation_report.strip()) == 0
        ):
            validation_errors.append("investigation_report is missing or empty")
        else:
            print(
                f"✅ investigation_report: {len(report_output.investigation_report)} characters"
            )

        if (
            not report_output.recommendations
            or len(report_output.recommendations.strip()) == 0
        ):
            validation_errors.append("recommendations is missing or empty")
        else:
            print(
                f"✅ recommendations: {len(report_output.recommendations)} characters"
            )

        # If any fields are missing, raise an error
        if validation_errors:
            error_msg = (
                f"Structured output validation failed: {', '.join(validation_errors)}"
            )
            print(f"\n❌ {error_msg}")
            print("\nActual field values:")
            print(
                f"  - executive_summary: {'<empty>' if not report_output.executive_summary else f'{len(report_output.executive_summary)} chars'}"
            )
            print(
                f"  - investigation_report: {'<empty>' if not report_output.investigation_report else f'{len(report_output.investigation_report)} chars'}"
            )
            print(
                f"  - recommendations: {'<empty>' if not report_output.recommendations else f'{len(report_output.recommendations)} chars'}"
            )
            raise ValueError(error_msg)

        print("=" * 60 + "\n")

    except Exception as e:
        print(f"\n❌ Error generating report: {type(e).__name__}: {e}")
        # Print full traceback for debugging
        import traceback

        print("Full traceback:")
        print(traceback.format_exc())

        # Print diagnostic info
        print("\nDiagnostics:")
        print(f"  - System instructions length: {len(system_instructions)} characters")
        print(f"  - Total messages: {len(all_messages)} (including system message)")
        print(f"  - Conversation messages: {len(messages)}")
        print(f"  - Approximate total tokens: {total_tokens:,}")
        print(f"  - Selected agents: {selected_agents}")

        # If we have a partially populated report_output, show what we got
        if "report_output" in locals():
            print("\nPartially populated fields:")
            print(
                f"  - executive_summary: {'<empty>' if not report_output.executive_summary else f'{len(report_output.executive_summary)} chars'}"
            )
            print(
                f"  - investigation_report: {'<empty>' if not report_output.investigation_report else f'{len(report_output.investigation_report)} chars'}"
            )
            print(
                f"  - recommendations: {'<empty>' if not report_output.recommendations else f'{len(report_output.recommendations)} chars'}"
            )

        # Fallback to minimal report
        report_output = SimplifiedReportOutput(
            executive_summary="Error generating executive summary. Please review investigation findings in the message history.",
            investigation_report="## Investigation Results\n\nThe investigation completed but encountered an error during report generation. Please review the complete message history in Appendix A for detailed findings.",
            recommendations="## Recommendations\n\n1. Review the complete investigation message history for findings\n2. Address any errors encountered during report generation\n3. Re-run investigation if necessary",
        )

    return Command(
        update={
            "messages": [
                AIMessage(
                    content="Comprehensive investigation report generated successfully."
                )
            ],
            "title": report_output.title,
            "executive_summary": report_output.executive_summary,
            "investigation_report": report_output.investigation_report,
            "recommendations": report_output.recommendations,
        },
        goto="finalize_report",
    )


@with_retry(node_name="report_finalize", max_retries=2)
async def finalize_report(state: OverallState, config: RunnableConfig = None) -> dict:
    """
    Compile final report with all sections and transparency appendices.

    This node combines the generated report sections with metadata and
    appendices for complete transparency and debugging capability.

    Args:
        state: Current investigation state
        config: LangGraph RunnableConfig (optional, used by retry wrapper)
    """

    # Emit progress update
    _emit_report_progress(
        "finalize_report", "Compiling final report with appendices..."
    )

    print("\n" + "=" * 60)
    print("FINALIZING INVESTIGATION REPORT")
    print("=" * 60)

    # Extract generated report sections
    title = state.get("title", "Investigation Report")
    executive_summary = state.get("executive_summary", "")
    investigation_report = state.get("investigation_report", "")
    recommendations = state.get("recommendations", "")

    # Extract investigation metadata
    user_query = state.get("user_query", "")
    selected_agents = state.get("selected_agents", [])
    messages = state.get("messages", [])

    # Format task progress with proper spacing for PDF
    task_progress_tracker = format_task_progress_for_pdf(
        state.get("task_progress_content", "")
    )

    # Calculate metrics
    metrics = calculate_investigation_metrics(state)

    # Calculate total token count
    write_messages_debug(messages)
    total_tokens = sum(
        count_tokens_approximately(str(msg.content))
        for msg in messages
        if hasattr(msg, "content")
    )

    # Format message history for appendix
    messages_debug_section = format_messages_debug(messages)

    # Create structured report with professional formatting
    report_sections = [
        # Report Title
        f"# {title}",
        "",
        "---",
        # Executive Summary
        "# Executive Summary",
        "",
        executive_summary,
        "",
        "---"
        # "",
        # # Task Progress Tracker
        # task_progress_tracker,
        # "",
        "",
        # Main Investigation Report
        investigation_report,
        "",
        "---",
        "",
        # Recommendations
        recommendations,
        "",
        "---",
        "",
        # Metadata footer
        "## Report Metadata",
        "",
        f"- **Generated**: {datetime.datetime.now().strftime('%Y-%m-%d at %H:%M:%S')}",
        f"- **Investigation Query**: {user_query}",
        f"- **Data Sources**: {', '.join([a.upper() for a in selected_agents])}",
        f"- **Tasks Completed**: {metrics['completed_tasks']}/{metrics['total_tasks']} ({metrics['completion_rate']})",
        f"- **Messages Analyzed**: {metrics['message_count']}",
        f"- **Total Token Count**: {total_tokens:,}",
        "- **Report Version**: 4.0 (Simplified)",
        "",
        "---",
        "",
        # Transparency appendix
        "## Appendix A: Investigation Decision Log",
        "",
        messages_debug_section,
        "",
        "---",
        "",
        "*This report was generated by Product Oracle v2 :)*",
    ]

    # Join sections with proper spacing
    compiled_report = "\n".join(report_sections)

    print("Report sections compiled:")
    print(f"  - Executive Summary: {'✅' if executive_summary else '❌'}")
    print(f"  - Investigation Report: {'✅' if investigation_report else '❌'}")
    print(f"  - Recommendations: {'✅' if recommendations else '❌'}")
    print(f"  - Task Progress: {'✅' if task_progress_tracker else '❌'}")
    print(f"  - Messages Debug Log: {'✅' if messages else '❌'}")
    print(f"Total report length: {len(compiled_report)} characters")
    print("=" * 60 + "\n")

    # Write final report to debug file
    write_final_report_debug([compiled_report])

    # Return final report
    return {
        "messages": [
            AIMessage(
                content="Final report compiled with full data transparency appendix."
            )
        ],
        "final_report": [compiled_report],
    }


# ========== Graph Construction ==========


def build_report_subgraph(llm=None, checkpointer=None):
    """
    Build the simplified report subgraph with 2-node architecture.

    This implementation uses a single comprehensive LLM call to generate
    the entire report, eliminating redundancy through unified generation.
    The LLM has complete freedom to structure content based on investigation
    needs, with only Executive Summary and Recommendations being mandatory.

    Args:
        llm: Language model instance (optional, for testing)
        checkpointer: Checkpointer instance (optional, for persistence)

    Returns:
        StateGraph: Compiled report subgraph with 2-node execution
    """

    # Initialize graph with OverallState schema (unified state)
    builder = StateGraph(OverallState)

    # Create wrapper functions that properly pass parameters to retry wrapper
    # Retry wrapper expects: (state, config, **kwargs)
    # We pass: state, config=None, llm=llm (as kwarg)
    async def generate_report_wrapper(
        state: OverallState,
    ) -> Command[Literal["finalize_report"]]:
        return await generate_report(state, config=None, llm=llm)

    async def finalize_report_wrapper(state: OverallState) -> dict:
        return await finalize_report(state, config=None)

    # Add nodes
    builder.add_node("generate_report", generate_report_wrapper)
    builder.add_node("finalize_report", finalize_report_wrapper)

    # Define linear flow
    builder.add_edge(START, "generate_report")
    # Command routing handles generate_report -> finalize_report
    builder.add_edge("finalize_report", END)

    print("✅ Simplified report subgraph configured")
    print("   Flow: generate_report → finalize_report")
    print("   Architecture: Single-pass generation with flexible structure")

    # Compile with checkpointer if provided
    if checkpointer:
        return builder.compile(checkpointer=checkpointer)
    else:
        return builder.compile()
