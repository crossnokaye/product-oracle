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


# Import unified state schema and structured output models
from src.state_schemas import (
    OverallState,  # Using unified state instead of SupervisorState
    SupervisorDecision,
    InterventionEvaluation,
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
                task_line += f"\n   → {task['findings'][:100]}..."  # Truncate long findings
        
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
        
        # Base supervisor prompt
        base_prompt = """You are an investigation supervisor orchestrating specialized agents to gather comprehensive product insights.

## AVAILABLE AGENTS & SPECIALIZATIONS:
- **hubspot**: CRM data, sales pipeline, customer relationships, support tickets, account details
- **slack**: Internal communications, team discussions, project updates, company culture insights
- **jira**: Development workflow, bug reports, feature requests, project management data
- **pendo**: User behavior analytics, feature usage, engagement metrics, product performance

## DECISION-MAKING FRAMEWORK:

### 1. AGENT SELECTION CRITERIA:
- Choose the agent whose data source most directly answers the current investigation need
- Consider dependencies: some data sources provide context for others
- Prioritize agents based on investigation plan sequence

### 2. TASK ASSIGNMENT PROCESS:
Use the investigation plan to guide agent selection and execution:
- Select agents based on data source relevance to the current investigation
- Pass context from previous agents through the shared state
- Build upon findings from earlier agent executions

### 3. COMPLETION CRITERIA:
Investigation is complete when:
- All key questions from the user query are addressed
- Sufficient data gathered from relevant sources
- No critical gaps remain that would benefit from additional agents
- Confidence level is above 0.8 for core findings

### 4. SEQUENTIAL EXECUTION RULES:
- Execute ONE agent at a time
- Wait for agent completion before deciding next steps
- Use agent findings to inform subsequent agent selection
- Build upon previous agent discoveries

## CURRENT STATE ANALYSIS:
- Investigation Progress: Review the TASK PROGRESS section to see completed and pending tasks
- Select agents to work on incomplete tasks with highest priority
- Consider task dependencies - some tasks may need results from others

## STRUCTURED OUTPUT REQUIREMENTS:
Your response must include:
- `next_agent`: Which agent to call next (hubspot/slack/jira/pendo) or null if complete
- `current_task_ids`: List of task IDs the selected agent should work on
- `investigation_complete`: Boolean - true only when all tasks are complete or objectives met
- `summary`: Current understanding based on all agent findings
- `confidence_level`: 0.0-1.0 confidence in current findings completeness
- `human_feedback_required`: Boolean - true if you need human guidance
- `feedback_reason`: If human feedback needed, explain why

## TRANSPARENCY REQUIREMENT:
Think through your decision-making process. Consider what information you have, what gaps remain, and which agent would best fill those gaps next."""
        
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
        # post_model_hook=post_model_hook,  # Structured evaluation (temporarily disabling)
        state_schema=OverallState,  # Using unified state schema
        add_handoff_back_messages=True,  # Preserve handoff context
        output_mode="full_history",  # Maintain complete conversation history
    )

    # Compile with checkpointer if provided
    if checkpointer:
        return supervisor.compile(checkpointer=checkpointer)
    else:
        return supervisor.compile()
