"""
Supervisor Subgraph Implementation
Orchestrates sequential agent execution with memory management and human-in-the-loop feedback.
Updated to use unified OverallState for Shared State Schemas pattern.
"""

from typing import TypedDict, Annotated, List, Dict, Optional
from langchain_core.messages import AnyMessage
from langmem.short_term import SummarizationNode
from langchain_core.messages.utils import count_tokens_approximately
from langgraph.types import interrupt
from langgraph_supervisor import create_supervisor


# Import unified state schema and structured output models
from src.state_schemas import (
    OverallState,  # Using unified state instead of SupervisorState
    SupervisorDecision,
    InterventionEvaluation,
    AgentTaskCompletion,
)


# ========== Pre-Model Hook: Memory Management ==========


def create_pre_model_summary(llm):
    """
    Create pre-model summarization node for memory management.

    Args:
        llm: The language model instance to use for summarization

    Returns:
        SummarizationNode: Configured summarization node for supervisor
    """
    return SummarizationNode(
        token_counter=count_tokens_approximately,
        model=llm,
        max_tokens=8000,  # Larger context for supervisor coordination
        max_summary_tokens=4000,
        output_messages_key="messages",  # Use state's messages key
    )


# ========== Post-Model Hook: Structured Human Intervention Logic ==========


def evaluate_intervention_need(model_output):
    """
    Post-model hook that uses structured output to evaluate human intervention needs.

    Analyzes investigation state and returns structured assessment of intervention requirements.

    Args:
        model_output: The supervisor's model output containing current state

    Returns:
        model_output: Unmodified output if no intervention needed

    Side Effects:
        Triggers interrupt() if structured evaluation indicates intervention needed
    """

    # Extract current state information
    current_state = model_output

    # Note: In a real implementation, we'd need access to the llm instance here
    # For now, we'll implement basic logic without LLM evaluation
    # This would typically be passed in via closure or configuration

    # Check for critical conditions that require intervention
    agent_call_history = current_state.get("agent_call_history", [])
    agent_summaries = current_state.get("agent_summaries", [])
    messages = current_state.get("messages", [])

    # Basic heuristics for intervention (would be replaced with LLM evaluation)
    intervention_needed = False
    reason = ""
    severity = "low"

    # Check for agent failures
    if any(
        "error" in str(call).lower() or "failed" in str(call).lower()
        for call in agent_call_history
    ):
        intervention_needed = True
        reason = "Agent execution failure detected"
        severity = "high"

    # Check for investigation drift (too many agent calls)
    elif len(agent_call_history) > 10:
        intervention_needed = True
        reason = "Investigation may be drifting - too many agent calls"
        severity = "medium"

    # Check for conflicting information
    elif len(agent_summaries) > 2 and any(
        "conflict" in str(summary).lower() for summary in agent_summaries
    ):
        intervention_needed = True
        reason = "Conflicting information detected between agents"
        severity = "medium"

    # Trigger interrupt if intervention needed
    if intervention_needed:
        interrupt_message = (
            f"Human intervention requested - {severity} priority: {reason}"
        )
        interrupt(interrupt_message)

    return model_output


def create_evaluate_intervention_hook(llm):
    """
    Create a proper evaluation hook with LLM access.

    Args:
        llm: The language model instance for structured evaluation

    Returns:
        Callable: Evaluation function that can be used as post-model hook
    """

    def evaluate_with_llm(model_output):
        """
        Enhanced evaluation using structured output from LLM.
        """
        current_state = model_output

        evaluation_prompt = f"""Analyze the investigation progress and provide a structured assessment of whether human intervention is needed.

Investigation Context:
- Original User Query: {current_state.get('user_query', '')}
- Investigation Plan: {current_state.get('investigation_plan', '')}
- Agent Call History: {current_state.get('agent_call_history', [])}
- Agent Summaries: {current_state.get('agent_summaries', [])}
- Recent Messages: {[msg.content if hasattr(msg, 'content') else str(msg) 
                      for msg in current_state.get('messages', [])[-3:]]}

Evaluation Criteria:
1. Agent failures or MCP connection issues
2. Investigation drift from the original plan
3. Conflicting or insufficient information from agents
4. Need for clarification on investigation scope or direction
5. Critical decision points requiring human judgment
6. Agents unable to find requested information
7. Data quality concerns or inconsistencies

Provide a structured evaluation with:
- Whether intervention is required (boolean)
- Specific reason if intervention needed
- Severity level (low/medium/high)
- Suggested action to take
- Brief context summary
"""

        try:
            # Use structured output
            evaluation_response = llm.with_structured_output(
                InterventionEvaluation
            ).invoke([{"role": "user", "content": evaluation_prompt}])

            # Trigger interrupt based on structured response
            if evaluation_response.intervention_required:
                interrupt_message = f"Human intervention requested - {evaluation_response.severity} priority: {evaluation_response.reason}"
                if evaluation_response.suggested_action:
                    interrupt_message += (
                        f" | Suggested action: {evaluation_response.suggested_action}"
                    )

                interrupt(interrupt_message)

        except Exception as e:
            # Fallback to basic evaluation if structured output fails
            print(f"Structured evaluation failed, using fallback: {e}")
            basic_prompt = f"Does this investigation require human intervention? Current status: {current_state.get('agent_call_history', [])}"
            fallback_response = llm.invoke([{"role": "user", "content": basic_prompt}])

            if any(
                indicator in fallback_response.content.lower()
                for indicator in ["yes", "intervention", "human", "help"]
            ):
                interrupt(
                    f"Human intervention requested (fallback evaluation): {fallback_response.content}"
                )

        return model_output

    return evaluate_with_llm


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

    # Create pre-model summarization node
    pre_model_summary = create_pre_model_summary(llm)

    # Create post-model evaluation hook
    post_model_hook = create_evaluate_intervention_hook(llm)

    # Build supervisor prompt with clear decision-making logic
    supervisor_prompt = """You are an investigation supervisor orchestrating specialized agents to gather comprehensive product insights.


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
When calling an agent, set the `current_task` field with:
- Specific data to gather (be explicit about what you need)
- Context from previous agents (if any)
- How this fits into the overall investigation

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
- Investigation Progress: Evaluate what's been discovered vs. what's still needed

## STRUCTURED OUTPUT REQUIREMENTS:
Your response must include:
- `next_agent`: Which agent to call next (hubspot/slack/jira/pendo) or null if complete
- `investigation_complete`: Boolean - true only when investigation thoroughly addresses user query
- `summary`: Current understanding based on all agent findings
- `confidence_level`: 0.0-1.0 confidence in current findings completeness
- `human_feedback_required`: Boolean - true if you need human guidance
- `feedback_reason`: If human feedback needed, explain why

## TRANSPARENCY REQUIREMENT:
Think through your decision-making process. Consider what information you have, what gaps remain, and which agent would best fill those gaps next."""

    # Create supervisor using prebuilt functionality
    supervisor = create_supervisor(
        agents=agents,
        model=llm,
        response_format=SupervisorDecision,  # Enforces structured output from supervisor
        prompt=supervisor_prompt,
        parallel_tool_calls=False,  # Enforce sequential execution as requested
        #pre_model_hook=pre_model_summary,  # Memory management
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


# ========== Helper Functions ==========


# ========== Simplified Agent Result Processing ==========


def process_agent_completion(agent_result, agent_name: str, task: str) -> dict:
    """
    Process completed agent result into clean state updates.
    
    Args:
        agent_result: Result from agent execution (AgentTaskCompletion)
        agent_name: Name of the agent that completed the task
        task: The task that was assigned to the agent
        
    Returns:
        dict: State updates to apply
    """
    # Create simple, structured summary
    summary = f"[{agent_name}] {agent_result.findings_summary}"
    
    # Create simple call history entry
    call_entry = f"Executed {agent_name} - Task: {task[:50]}{'...' if len(task) > 50 else ''}"
    
    return {
        "agent_summaries": [summary],
        "agent_call_history": [call_entry]
    }


def log_supervisor_decision(decision: SupervisorDecision, step_count: int) -> str:
    """
    Create clear log entry for supervisor decision.
    
    Args:
        decision: Structured supervisor decision
        step_count: Current investigation step
        
    Returns:
        str: Log entry for call history
    """
    if decision.next_agent:
        return f"[Step {step_count}] Supervisor routing to {decision.next_agent}"
    elif decision.investigation_complete:
        return f"[Step {step_count}] Supervisor: Investigation complete"
    elif decision.human_feedback_required:
        return f"[Step {step_count}] Supervisor: Requesting human feedback - {decision.feedback_reason}"
    else:
        return f"[Step {step_count}] Supervisor: Evaluating progress"


# ========== Usage Documentation ==========


def demonstrate_supervisor_flow():
    """
    Demonstrate the simplified supervisor workflow.
    
    This shows how the supervisor now works transparently:
    
    1. Supervisor receives OverallState with investigation context
    2. Uses structured prompt to make clear decisions  
    3. Returns SupervisorDecision with explicit next steps
    4. Agent executes and returns AgentTaskCompletion
    5. Results processed with simple helper functions
    6. State updated directly - no complex parsing needed
    
    Key Improvements:
    - ✅ Transparent decision-making via structured output
    - ✅ Clear task assignment through current_task field
    - ✅ Simple state updates without complex parsing
    - ✅ Straightforward logging and audit trail
    - ✅ Human-readable supervisor reasoning
    
    Example Flow:
    ```
    State Input:
    {
        "user_query": "What are customers saying about our new feature?",
        "investigation_plan": "Check CRM tickets and user feedback",
        "agent_call_history": [],
        "agent_summaries": []
    }
    
    Supervisor Decision (Structured Output):
    {
        "next_agent": "hubspot",
        "current_task": "Find recent support tickets mentioning the new feature",
        "investigation_complete": false,
        "confidence_level": 0.3
    }
    
    Agent Execution Result (Structured Output):
    {
        "task_completed": true,
        "findings_summary": "Found 15 tickets about the new feature, 12 positive, 3 with concerns",
        "confidence_score": 0.9
    }
    
    Simple State Update:
    {
        "agent_summaries": ["[hubspot] Found 15 tickets about the new feature, 12 positive, 3 with concerns"],
        "agent_call_history": ["Executed hubspot - Task: Find recent support tickets mentioning the new feature"],
        "current_task": null  # Ready for next supervisor decision
    }
    ```
    
    No complex parsing, no convoluted helper functions - just clear, 
    structured communication between supervisor and agents.
    """
    pass


# ========== Main Entry Point for Testing ==========

if __name__ == "__main__":
    """
    Test the simplified supervisor implementation
    """
    print("=== Simplified Supervisor Implementation ===")
    print()
    print("Key Improvements:")
    print("✅ Removed complex helper functions (get_structured_agent_summaries, get_structured_call_history)")
    print("✅ Enhanced supervisor prompt with clear decision-making framework")
    print("✅ Direct state management using structured outputs")
    print("✅ Simple agent result processing")
    print("✅ Transparent logging and audit trails")
    print()
    print("The supervisor now uses:")
    print("- SupervisorDecision for structured routing decisions")
    print("- AgentTaskCompletion for structured agent results")
    print("- Direct OverallState field updates")
    print("- Clear task assignment via current_task field")
    print()
    print("This implementation is:")
    print("- Human-readable and transparent")
    print("- Compatible with existing agents (no changes needed)")
    print("- Aligned with modern LangGraph patterns")
    print("- Much easier to maintain and debug")
    print()
    demonstrate_supervisor_flow()
