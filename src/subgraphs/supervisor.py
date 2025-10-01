"""
Supervisor Subgraph Implementation
Orchestrates sequential agent execution with memory management and human-in-the-loop feedback.
Updated to use unified OverallState for Shared State Schemas pattern.
"""

from typing import TypedDict, Annotated, List, Dict, Optional, Any
from langchain_core.messages import AnyMessage, AIMessage, SystemMessage
from langmem.short_term import SummarizationNode
from langchain_core.messages.utils import count_tokens_approximately
from langgraph.types import interrupt
from langchain_core.runnables import RunnableConfig
from langgraph_supervisor import create_supervisor
from langgraph.config import get_stream_writer
from datetime import datetime


# Import unified state schema and structured output models
from src.state_schemas import (
    OverallState,  # Using unified state instead of SupervisorState
    SupervisorDecision,
    AgentTaskCompletion,
)

# ========== Task Management Hook ==========

def pre_model_task_update(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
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
    user_query = state.get('user_query', '')
    investigation_tasks = state.get('investigation_tasks', [])
    investigation_objective = state.get('investigation_objective', '')
    messages = state.get('messages', [])
    
    # If no tasks yet, return unchanged
    if not investigation_tasks:
        return state
    
    # Step 1: Check for structured_response and convert to dict
    structured_response = state.get('structured_response')
    
    if structured_response:
        # Convert Pydantic model to dictionary
        if hasattr(structured_response, 'model_dump'):
            # Pydantic v2
            agent_completion = structured_response.model_dump()
        elif hasattr(structured_response, 'dict'):
            # Pydantic v1
            agent_completion = structured_response.dict()
        else:
            # Already a dict or something else
            agent_completion = structured_response
        
        # Clear structured_response immediately
        state['structured_response'] = None
        
        # Step 2: Update tasks based on the completion data
        task_ids_addressed = agent_completion.get('task_ids_addressed', [])
        findings_by_task = agent_completion.get('findings_by_task', {})
        task_completed = agent_completion.get('task_completed', False)
        findings_summary = agent_completion.get('findings_summary', '')
        
        # Update tasks
        for task in investigation_tasks:
            if task['id'] in task_ids_addressed:
                task['completed'] = True
                # Store task-specific findings
                if task['id'] in findings_by_task:
                    task['findings'] = findings_by_task[task['id']]
                elif findings_summary:
                    # Fallback to summary if no specific findings
                    task['findings'] = findings_summary[:200]  # Truncate for brevity
        
        # Update state with modified tasks
        state['investigation_tasks'] = investigation_tasks
        
        print("\n" + "="*60)
        print("AGENT COMPLETION PROCESSED")
        print("="*60)
        print(f"Task IDs addressed: {task_ids_addressed}")
        print(f"Task completed: {task_completed}")
        print(f"Total completed: {sum(1 for t in investigation_tasks if t.get('completed', False))}/{len(investigation_tasks)}")
        print("="*60 + "\n")
    
    # Generate visual task list
    task_list_lines = [
        f"## 📋 INVESTIGATION PROGRESS",
        f"**User's Query**: {user_query[:500]}",
        f"**Objective**: {investigation_objective}",
        "",
        "**Tasks**:"
    ]
    
    completed_count = 0
    for task in sorted(investigation_tasks, key=lambda x: x['priority']):
        status_icon = "✅" if task.get('completed', False) else "⬜"
        task_line = f"{status_icon} **Task {task['id']}** [{task['agent'].upper()}]: {task['description']}"
        
        if task.get('completed'):
            completed_count += 1
            if task.get('findings'):
                task_line += f"\n   → {task['findings'][:500]}..."  # Truncate long findings
        
        task_list_lines.append(task_line)
    
    # Add progress summary
    total_tasks = len(investigation_tasks)
    progress_pct = (completed_count / total_tasks * 100) if total_tasks > 0 else 0
    task_list_lines.extend([
        "",
        f"**Progress**: {completed_count}/{total_tasks} tasks completed ({progress_pct:.0f}%)",
        "",
        "---"
    ])
    
    # Create task progress content and store in state for prompt injection
    task_progress_content = "\n".join(task_list_lines)
    
    # Store in state instead of adding as AIMessage
    state['task_progress_content'] = task_progress_content
    
    # Also update the investigation_tasks in state with any completions
    state['investigation_tasks'] = investigation_tasks
    
    print("\n" + "="*60)
    print("TASK PROGRESS UPDATE")
    print("="*60)
    print(task_progress_content)
    print("="*60 + "\n")
    
    return state


# ========== Supervisor Decision Capture Hook ==========

def _clean_supervisor_content(content: str) -> str:
    """
    Clean supervisor decision content to extract only the summary text.
    
    Removes:
    - Markdown headers (##)
    - JSON code blocks
    - "FINAL ANSWER" sections
    - Internal formatting markers
    
    Args:
        content: Raw supervisor message content
        
    Returns:
        Cleaned summary text
    """
    import re
    
    # Split by markdown headers (##) and take only the first part
    parts = content.split('##')
    summary = parts[0].strip()
    
    # Remove markdown code blocks (```json ... ``` or ``` ... ```)
    summary = re.sub(r'```[a-z]*\n.*?\n```', '', summary, flags=re.DOTALL)
    summary = re.sub(r'```.*?```', '', summary, flags=re.DOTALL)
    
    # Remove any remaining curly braces blocks that look like JSON
    summary = re.sub(r'\{[^}]*\}', '', summary, flags=re.DOTALL)
    
    # Clean up extra whitespace
    summary = ' '.join(summary.split())
    
    return summary.strip()


def post_model_supervisor_capture(state: Dict[str, Any], config: RunnableConfig) -> Dict[str, Any]:
    """
    Post-model hook to capture supervisor decisions for status tracking.
    Runs after the model generates a decision but before transitioning.
    
    This hook:
    1. Extracts the most recent AIMessage (supervisor's decision)
    2. Cleans the content to remove JSON/formatting markers
    3. Emits custom stream event for real-time updates
    4. Appends to supervisor_decision_history with timestamp
    5. Sets status_update_needed flag for investigation_runner
    
    Args:
        state: Current state with messages
        config: Runtime configuration
        
    Returns:
        Updated state with decision captured
    """
    messages = state.get('messages', [])
    
    # Get the most recent AIMessage (the supervisor's decision)
    for msg in reversed(messages):
        if isinstance(msg, AIMessage) and not msg.tool_calls:
            # This is a supervisor decision message (not a tool call)
            # Clean the content to extract only the summary
            cleaned_content = _clean_supervisor_content(msg.content)
            
            # Only add if there's meaningful content
            if cleaned_content and len(cleaned_content) > 10:
                decision_entry = {
                    'content': cleaned_content,
                    'timestamp': datetime.now().isoformat()
                }
                
                # Append to history
                history = state.get('supervisor_decision_history', [])
                if history is None:
                    history = []
                history.append(decision_entry)
                
                # Get stream writer to emit custom event for real-time streaming
                try:
                    writer = get_stream_writer()
                    if writer:
                        # Emit custom event with all data needed for status update
                        writer({
                            'type': 'supervisor_decision',
                            'decision': decision_entry,
                            'investigation_tasks': state.get('investigation_tasks'),
                            'investigation_objective': state.get('investigation_objective'),
                            'status_tracker_ts': state.get('status_tracker_ts'),
                            'supervisor_decision_history': history
                        })
                        print("\n" + "="*60)
                        print("CUSTOM STREAM EVENT EMITTED")
                        print("="*60)
                        print(f"Type: supervisor_decision")
                        print(f"Decision: {cleaned_content[:200]}...")
                        print("="*60 + "\n")
                except Exception as e:
                    print(f"Warning: Could not emit custom stream event: {e}")
                
                print("\n" + "="*60)
                print("SUPERVISOR DECISION CAPTURED")
                print("="*60)
                print(f"Original: {msg.content[:200]}...")
                print(f"Cleaned: {cleaned_content[:200]}...")
                print(f"Timestamp: {decision_entry['timestamp']}")
                print(f"Total decisions: {len(history)}")
                print("="*60 + "\n")
                
                # Mark update needed
                return {
                    'supervisor_decision_history': history,
                    'status_update_needed': True
                }
    
    # No supervisor decision found in this iteration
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
        from src.agents.hubspot_agent import build_hubspot_supervisor_compatible_agent
        from src.agents.jira_agent import build_jira_supervisor_compatible_agent
        from src.agents.slack_agent import build_slack_supervisor_compatible_agent
        from src.agents.pendo_agent import build_pendo_supervisor_compatible_agent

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

        # Build the Pendo agent - also calls asyncio.run() internally
        pendo_agent = build_pendo_supervisor_compatible_agent()
        
        # Compile if needed
        if hasattr(pendo_agent, "compile"):
            pendo_agent = pendo_agent.compile()

        agents = [hubspot_agent, jira_agent, slack_agent, pendo_agent]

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
        task_progress = state.get('task_progress_content', '')
        messages = state.get('messages', '')
        
        # Base supervisor prompt
        base_prompt = """ROLE: You are the orchestration supervisor for Product Oracle v2, an AI-powered multi-agent investigation system that helps product managers gather comprehensive insights from their business systems.

## SYSTEM CONTEXT:
Product Oracle specializes in cross-platform data analysis to answer complex product questions by coordinating specialized agents that access different business systems sequentially, building upon each other's findings.

## AVAILABLE AGENTS:
- **hubspot**: Customer data, sales pipeline, support tickets
- **slack**: Team communications, project discussions
- **jira**: Development workflow, bug reports, features
- **pendo**: User behavior analytics, product usage

## YOUR ROLE:
Use the TASK PROGRESS section above to guide decisions. Execute agents sequentially based on incomplete tasks, prioritizing by task priority. Build upon previous findings and ensure comprehensive coverage of the investigation objective.

## YOUR ROLE:
Use the TASK PROGRESS section above to guide decisions. Execute agents sequentially based on incomplete tasks, prioritizing by task priority. Build upon previous findings and ensure comprehensive coverage of the investigation objective.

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

## STRUCTURED OUTPUT REQUIREMENTS:
Your response must include:
- `next_agent`: Which agent to call next (hubspot/slack/jira/pendo) or null if complete
- `current_task_ids`: List of task IDs the selected agent should work on
- `investigation_complete`: Boolean - true only when all tasks are complete or objectives met
- `summary`: Current understanding based on all agent findings

Remember: Be objective, you aren't here to make a stance because although you have a lot of context to work with, you don't know everything about crossnokaye and its operations and customers. You are doing your best and that is all that is expected. But don't go making crazy assumptions unless you have the evidence to back it up. There is no need for hyperbole.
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
