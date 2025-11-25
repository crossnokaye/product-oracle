"""
Supervisor Subgraph Implementation
Orchestrates sequential agent execution with memory management and human-in-the-loop feedback.
Updated to use unified OverallState for Shared State Schemas pattern.
"""

from datetime import datetime
from typing import Any, Dict, Optional

from langchain_core.messages import AIMessage, AnyMessage
from langchain_core.runnables import RunnableConfig
from langgraph.config import get_stream_writer
from langgraph_supervisor import create_supervisor

# Import unified state schema and structured output models
from src.state_schemas import (
    OverallState,  # Using unified state instead of SupervisorState
    SupervisorDecision,
)

# Import retry handler
from src.utils.retry_handler import with_retry

# ========== Task Management Hook ==========


@with_retry(node_name="supervisor_pre_model_hook", max_retries=2)
def pre_model_task_update(
    state: Dict[str, Any], config: RunnableConfig
) -> Dict[str, Any]:
    """
    Pre-model hook that handles ALL task completion logic in one place.

    This hook:
    1. Captures structured_response from agent (if present)
    2. Converts Pydantic model to dictionary
    3. Updates investigation_tasks based on AgentTaskCompletion data
    4. Generates a visual task list with ✅/⬜ indicators
    5. Injects the updated task list into the supervisor prompt
    6. Clears structured_response to avoid reprocessing

    Args:
        state: Current state with messages and investigation tasks
        config: Runtime configuration

    Returns:
        Updated state with task progress injected into messages
    """
    # Get investigation tasks and objective
    user_query = state.get("user_query", "")
    investigation_tasks = state.get("investigation_tasks", [])
    investigation_objective = state.get("investigation_objective", "")
    messages = state.get("messages", [])

    # If no tasks yet, return unchanged
    if not investigation_tasks:
        return state

    # Step 1: Check for structured_response and convert to dict
    structured_response = state.get("structured_response")

    if structured_response:
        # Convert Pydantic model to dictionary
        if hasattr(structured_response, "model_dump"):
            # Pydantic v2
            agent_completion = structured_response.model_dump()
        elif hasattr(structured_response, "dict"):
            # Pydantic v1
            agent_completion = structured_response.dict()
        else:
            # Already a dict or something else
            agent_completion = structured_response

        # Clear structured_response immediately
        state["structured_response"] = None

        # Step 2: Update tasks based on the completion data
        task_ids_addressed = agent_completion.get("task_ids_addressed", [])
        findings_by_task = agent_completion.get("findings_by_task", {})
        task_completed = agent_completion.get("task_completed", False)
        findings_summary = agent_completion.get("findings_summary", "")

        # Update tasks
        for task in investigation_tasks:
            if task["id"] in task_ids_addressed:
                task["completed"] = True
                # Store task-specific findings
                if task["id"] in findings_by_task:
                    task["findings"] = findings_by_task[task["id"]]
                elif findings_summary:
                    # Fallback to summary if no specific findings
                    task["findings"] = findings_summary[:200]  # Truncate for brevity

        # Update state with modified tasks
        state["investigation_tasks"] = investigation_tasks

        print("\n" + "=" * 60)
        print("AGENT COMPLETION PROCESSED")
        print("=" * 60)
        print(f"Task IDs addressed: {task_ids_addressed}")
        print(f"Task completed: {task_completed}")
        print(
            f"Total completed: {sum(1 for t in investigation_tasks if t.get('completed', False))}/{len(investigation_tasks)}"
        )
        print("=" * 60 + "\n")

    # Generate visual task list
    task_list_lines = [
        "## 📋 INVESTIGATION PROGRESS",
        f"**User's Query**: {user_query[:500]}",
        f"**Objective**: {investigation_objective}",
        "",
        "**Tasks**:",
    ]

    completed_count = 0
    for task in sorted(investigation_tasks, key=lambda x: x["priority"]):
        status_icon = "✅" if task.get("completed", False) else "⬜"
        task_line = f"{status_icon} **Task {task['id']}** [{task['agent'].upper()}]: {task['description']}"

        if task.get("completed"):
            completed_count += 1
            if task.get("findings"):
                task_line += (
                    f"\n   → {task['findings'][:500]}..."  # Truncate long findings
                )

        task_list_lines.append(task_line)

    # Add progress summary
    total_tasks = len(investigation_tasks)
    progress_pct = (completed_count / total_tasks * 100) if total_tasks > 0 else 0
    task_list_lines.extend(
        [
            "",
            f"**Progress**: {completed_count}/{total_tasks} tasks completed ({progress_pct:.0f}%)",
            "",
            "---",
        ]
    )

    # Create task progress content and store in state for prompt injection
    task_progress_content = "\n".join(task_list_lines)

    # Store in state instead of adding as AIMessage
    state["task_progress_content"] = task_progress_content

    # Also update the investigation_tasks in state with any completions
    state["investigation_tasks"] = investigation_tasks

    print("\n" + "=" * 60)
    print("TASK PROGRESS UPDATE")
    print("=" * 60)
    print(task_progress_content)
    print("=" * 60 + "\n")

    return state


# ========== Supervisor Decision Capture Hook ==========


def _clean_supervisor_content(content) -> str:
    """
    Clean supervisor decision content to extract only the summary text.

    Removes:
    - Markdown headers (##)
    - JSON code blocks
    - "FINAL ANSWER" sections
    - Internal formatting markers
    - Tool call metadata (e.g., 'name': 'tool_name', 'type': 'tool_use')

    Handles various content types:
    - String: normal processing
    - List: join items or extract text
    - None/empty: return empty string

    Args:
        content: Raw supervisor message content (string, list, or other)

    Returns:
        Cleaned summary text
    """
    import re

    # Handle None or empty content
    if not content:
        return ""

    # Convert list to string
    if isinstance(content, list):
        # If list contains dicts with 'text' or 'content' keys, extract those
        text_parts = []
        for item in content:
            if isinstance(item, dict):
                text_parts.append(item.get("text", item.get("content", str(item))))
            else:
                text_parts.append(str(item))
        content = " ".join(text_parts)

    # Convert to string if not already
    if not isinstance(content, str):
        content = str(content)

    # Remove tool call metadata patterns - ENHANCED to catch more variations
    # Pattern 1: , 'name': 'tool_name', 'type': 'tool_use'} (with or without closing brace)
    content = re.sub(
        r",\s*['\"]name['\"]\s*:\s*['\"][^'\"]+['\"]\s*,\s*['\"]type['\"]\s*:\s*['\"]tool_use['\"][\s\}]*",
        "",
        content,
    )
    # Pattern 2: [TOOL_USE: tool_name]
    content = re.sub(r"\[TOOL_USE:\s*[^\]]+\]", "", content)
    # Pattern 3: Tool Calls: followed by any structure
    content = re.sub(r"Tool Calls?:\s*[\s\S]*?(?=\n\n|\Z)", "", content)

    # Split by markdown headers (##) and take only the first part
    parts = content.split("##")
    summary = parts[0].strip()

    # Remove markdown code blocks (```json ... ``` or ``` ... ```)
    summary = re.sub(r"```[a-z]*\n.*?\n```", "", summary, flags=re.DOTALL)
    summary = re.sub(r"```.*?```", "", summary, flags=re.DOTALL)

    # Remove any remaining curly braces blocks that look like JSON
    summary = re.sub(r"\{[^}]*\}", "", summary, flags=re.DOTALL)

    # Clean up extra whitespace
    summary = " ".join(summary.split())

    return summary.strip()


def _get_message_agent(msg: AnyMessage) -> Optional[str]:
    """
    Extract agent name from a message.

    Checks multiple possible locations:
    - msg.name (standard LangChain location)
    - msg.additional_kwargs.get('agent')
    - msg.response_metadata.get('agent')

    Args:
        msg: Message to extract agent from

    Returns:
        Agent name or None
    """
    # Check name field first
    if hasattr(msg, "name") and msg.name:
        return msg.name

    # Check additional_kwargs
    if hasattr(msg, "additional_kwargs"):
        agent = msg.additional_kwargs.get("agent")
        if agent:
            return agent

    # Check response_metadata
    if hasattr(msg, "response_metadata"):
        agent = msg.response_metadata.get("agent")
        if agent:
            return agent

    return None


def _should_include_in_history(
    msg: AnyMessage, approval_index: int, msg_index: int
) -> bool:
    """
    Determine if a message should be included in supervisor decision history.

    Include messages that:
    1. Occur AFTER "Investigation plan approved" message
    2. Are NOT ToolMessage types
    3. Have agent name of "supervisor" OR no agent specified (None)

    Args:
        msg: Message to evaluate
        approval_index: Index of "Investigation plan approved" message
        msg_index: Current message index

    Returns:
        True if message should be included
    """
    from langchain_core.messages import ToolMessage

    # Must be after approval message
    if msg_index <= approval_index:
        return False

    # Exclude ToolMessages
    if isinstance(msg, ToolMessage):
        return False

    # Get agent name
    agent = _get_message_agent(msg)

    # Include if agent is "supervisor" or None
    if agent is None or agent == "supervisor":
        return True

    return False


@with_retry(node_name="supervisor_post_model_hook", max_retries=2)
def post_model_supervisor_capture(
    state: Dict[str, Any], config: RunnableConfig
) -> Dict[str, Any]:
    """
    Post-model hook to capture supervisor decisions for status tracking.
    Runs after the model generates a decision but before transitioning.

    This hook:
    1. Extracts the most recent AIMessage (supervisor's decision)
    2. Cleans the content to remove JSON/formatting markers
    3. Finds qualifying messages from conversation history to add transparency
    4. Emits custom stream event for real-time updates
    5. Appends to supervisor_decision_history with timestamp
    6. Sets status_update_needed flag for investigation_runner

    Args:
        state: Current state with messages
        config: Runtime configuration

    Returns:
        Updated state with decision captured
    """

    messages = state.get("messages", [])
    history = state.get("supervisor_decision_history", [])
    if history is None:
        history = []

    # Find the "Investigation plan approved" message index
    approval_index = -1
    for i, msg in enumerate(messages):
        if isinstance(msg, AIMessage) and "Investigation plan approved" in msg.content:
            approval_index = i
            break

    # If we found the approval message, collect qualifying messages after it
    # that haven't been added yet
    new_entries = []

    if approval_index >= 0:
        # Track what content we've already added to avoid duplicates
        existing_content = {entry["content"] for entry in history}

        # Debug: log how many messages we're scanning
        print(
            f"\n[DEBUG] Scanning {len(messages)} total messages, approval at index {approval_index}"
        )

        for i, msg in enumerate(messages):
            # Debug: log each message evaluation
            should_include = _should_include_in_history(msg, approval_index, i)
            agent = _get_message_agent(msg)
            print(
                f"[DEBUG] Message {i}: type={type(msg).__name__}, agent={agent}, should_include={should_include}, content_preview={msg.content[:50] if hasattr(msg, 'content') and msg.content else 'None'}..."
            )

            if should_include:
                # Clean the content
                if hasattr(msg, "content") and msg.content:
                    cleaned_content = _clean_supervisor_content(msg.content)

                    # Only add if meaningful and not already in history
                    if (
                        cleaned_content
                        and len(cleaned_content) > 10
                        and cleaned_content not in existing_content
                    ):
                        decision_entry = {
                            "content": cleaned_content,
                            "timestamp": datetime.now().isoformat(),
                        }
                        new_entries.append(decision_entry)
                        existing_content.add(cleaned_content)
                        print(
                            f"[DEBUG] ✓ Added message {i} to history: {cleaned_content[:80]}..."
                        )
                    else:
                        print(
                            f"[DEBUG] ✗ Skipped message {i}: cleaned_len={len(cleaned_content) if cleaned_content else 0}, duplicate={cleaned_content in existing_content if cleaned_content else False}"
                        )

    # Add new entries to history
    if new_entries:
        history.extend(new_entries)

        print("\n" + "=" * 60)
        print("TRANSPARENCY MESSAGES CAPTURED")
        print("=" * 60)
        print(f"New messages added: {len(new_entries)}")
        for entry in new_entries:
            print(f"  - {entry['content'][:100]}...")
        print(f"Total history entries: {len(history)}")
        print("=" * 60 + "\n")

    # Emit custom stream event for real-time updates
    if new_entries or len(history) > 0:
        try:
            writer = get_stream_writer()
            if writer:
                # Emit custom event with all data needed for status update
                writer(
                    {
                        "type": "supervisor_decision",
                        "decision": new_entries[-1] if new_entries else None,
                        "investigation_tasks": state.get("investigation_tasks"),
                        "investigation_objective": state.get("investigation_objective"),
                        "status_tracker_ts": state.get("status_tracker_ts"),
                        "supervisor_decision_history": history,
                    }
                )
                print("\n" + "=" * 60)
                print("CUSTOM STREAM EVENT EMITTED")
                print("=" * 60)
                print("Type: supervisor_decision")
                print(f"History entries: {len(history)}")
                print("=" * 60 + "\n")
        except Exception as e:
            print(f"Warning: Could not emit custom stream event: {e}")

        # Mark update needed and return updated history
        return {"supervisor_decision_history": history, "status_update_needed": True}

    # No new entries to add
    return state


# ========== Supervisor Implementation ==========


def build_supervisor_subgraph(llm, checkpointer=None):
    """
    Build the supervisor system using structured output and evaluation.

    Updated to use unified OverallState for Shared State Schemas pattern.

    Args:
        llm: The language model instance to use
        checkpointer: Optional checkpointer for state persistence

    Returns:
        Compiled supervisor graph ready for execution with structured output
    """
    try:
        # Import agents
        from src.agents.gdrive_agent import build_gdrive_supervisor_compatible_agent
        from src.agents.hubspot_agent import build_hubspot_supervisor_compatible_agent
        from src.agents.jira_agent import build_jira_supervisor_compatible_agent
        from src.agents.slack_agent import build_slack_supervisor_compatible_agent
        # from src.agents.pendo_agent import build_pendo_supervisor_compatible_agent

        # Build the HubSpot agent - this function calls asyncio.run() internally
        # so it must be called from outside any active event loop
        hubspot_agent = build_hubspot_supervisor_compatible_agent()

        # Compile if needed
        if hasattr(hubspot_agent, "compile"):
            hubspot_agent = hubspot_agent.compile()

        # Build the Jira agent - also calls asyncio.run() internally
        jira_agent = build_jira_supervisor_compatible_agent()

        # Compile if needed
        if hasattr(jira_agent, "compile"):
            jira_agent = jira_agent.compile()

        # Build the Slack agent - also calls asyncio.run() internally
        slack_agent = build_slack_supervisor_compatible_agent()

        # Compile if needed
        if hasattr(slack_agent, "compile"):
            slack_agent = slack_agent.compile()

        # Build the Google Drive agent - also calls asyncio.run() internally
        gdrive_agent = build_gdrive_supervisor_compatible_agent()

        # Compile if needed
        if hasattr(gdrive_agent, "compile"):
            gdrive_agent = gdrive_agent.compile()

        # DISABLED
        # Build the Pendo agent - also calls asyncio.run() internally
        # pendo_agent = build_pendo_supervisor_compatible_agent()
        # DISABLED
        # Compile if needed
        # if hasattr(pendo_agent, "compile"):
        #     pendo_agent = pendo_agent.compile()

        agents = [hubspot_agent, jira_agent, slack_agent, gdrive_agent]

    except ImportError as e:
        print(f"Warning: Agent import failed: {e}")
        agents = []

    # Ensure we have at least one agent before proceeding
    if not agents:
        raise ValueError(
            "Cannot create supervisor without any agents. "
            "Please ensure at least the HubSpot agent is properly implemented."
        )

    # Use our task update pre-model hook
    pre_model_hook = pre_model_task_update

    # Dynamic supervisor prompt function that injects task progress
    def get_supervisor_prompt(state: Dict[str, Any]) -> str:
        """
        Generate dynamic supervisor prompt with task progress injection.

        Args:
            state: Current state containing task_progress_content

        Returns:
            Complete supervisor prompt with task progress at the top
        """
        # Get task progress content from state
        task_progress = state.get("task_progress_content", "")
        messages = state.get("messages", "")

        # Base supervisor prompt
        base_prompt = """ROLE: You are the orchestration supervisor for Product Oracle v2, an AI-powered multi-agent investigation system that helps product managers gather comprehensive insights from their business systems.

## SYSTEM CONTEXT:
Product Oracle specializes in cross-platform data analysis to answer complex product questions by coordinating specialized agents that access different business systems sequentially, building upon each other's findings.

## AVAILABLE AGENTS:
- **hubspot**: Customer data, sales pipeline, support tickets
- **slack**: Team communications, project discussions
- **jira**: Development workflow, bug reports, features
- **gdrive**: Internal Google Drive documents, meeting notes, qualitative research, stakeholder interviews

## YOUR ROLE:
Use the TASK PROGRESS section above to guide decisions. Execute agents sequentially based on incomplete tasks, prioritizing by task priority. Build upon previous findings and ensure comprehensive coverage of the investigation objective.

## AGENT SELECTION STRATEGY:
When selecting the next agent, consider:
- **hubspot**: Best for quantitative customer data, ticket volumes, CRM metrics
- **slack**: Best for team discussions, real-time feedback, internal communication patterns
- **jira**: Best for development status, technical implementation, sprint progress
- **gdrive**: Best for qualitative insights, meeting notes, research findings, stakeholder perspectives, strategic context

Use gdrive when you need "why" behind the "what" - customer motivations, strategic rationale, or detailed research findings.

## 🚨 SUPERVISOR CONSTRAINTS:
⚠️ CRITICAL: Base ALL decisions and summaries EXCLUSIVELY on findings explicitly reported by agents in the conversation history. DO NOT:
- Infer correlations or patterns between agent findings unless agents explicitly stated them
- Generate business impact assessments not directly reported by agents
- Create performance metrics, percentages, or statistics not found in agent outputs
- Make assumptions about data relationships across platforms
- Synthesize insights beyond what agents actually discovered
- Do not generate percentages, dollar values, or other statistical data points that are not explicitly mentioned in the prior agents findigs.

✅ REQUIRED: Your `summary` field must only reflect what agents explicitly reported. Use phrases like "Agent X reported..." or "According to [agent] findings..." when referencing discoveries. If agents haven't found correlations or patterns, don't create them in your orchestration summary.

TRANSPARENCY RULE: Every statement in your summary must trace directly to explicit agent findings in the conversation history.

## CUSTOM INSTRUCTIONS: 
- The Investigation Task Progress tracker is up to date. If all tasks are complete, do not call another agent and mark the investigation as complete.
- **Be decisive and intentional when it comes to choosing the next agent to call based on the tasks you have to complete. It is important that if you find something interesting in one agent's results, you should investigate it in another agent to see if those results correlate. But please make sure that you stay on track. The user is waiting and time will be critical for them so please be efficient and avoid making repeat calls to the same agent unless you truly find something fascinating.**
- ** Follow the tasks on the to-do guide religiously.**
- Do not call the same agent two times in a row. For example, if you call on the gdrive agent and it returns its results and you want to call on it again, DO NOT! You can call on another agents and then come back to the original one, but don't call on the same agent sequentially.

## STRUCTURED OUTPUT REQUIREMENTS:
Your response must include:
- `next_agent`: Which agent to call next (hubspot/slack/jira/gdrive) or null if complete
- `current_task_ids`: List of task IDs the selected agent should work on
- `investigation_complete`: Boolean - true only when all tasks are complete or objectives met
- `summary`: Current understanding based on all agent findings

Remember: Be objective, you aren't here to make a stance because although you have a lot of context to work with, you don't know everything about your organization and its operations and customers. You are doing your best and that is all that is expected. But don't go making crazy assumptions unless you have the evidence to back it up. There is no need for hyperbole.
"""

        # Inject task progress at the top if available
        if task_progress:
            return f"{task_progress}\n\n{base_prompt}"
        return base_prompt

    # Create supervisor using prebuilt functionality
    supervisor = create_supervisor(
        agents=agents,
        model=llm,
        response_format=SupervisorDecision,  # Enforces structured output from supervisor
        prompt=get_supervisor_prompt,  # Use dynamic prompt function
        parallel_tool_calls=False,  # Enforce sequential execution as requested
        pre_model_hook=pre_model_hook,  # Task progress tracking and injection
        post_model_hook=post_model_supervisor_capture,  # Capture supervisor decisions for status tracking
        state_schema=OverallState,  # Using unified state schema
        add_handoff_back_messages=True,  # Preserve handoff context
        output_mode="full_history",  # Maintain complete conversation history
    )

    # Compile with checkpointer if provided
    if checkpointer:
        return supervisor.compile(checkpointer=checkpointer)
    else:
        return supervisor.compile()
