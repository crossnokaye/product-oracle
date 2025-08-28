"""
Brainstorm Subgraph for Product Oracle v2
Responsible for context validation, investigation planning, and human-in-the-loop approval.
Updated to use unified OverallState for Shared State Schemas pattern.
"""

from typing import Literal
from langchain_core.messages import AIMessage, SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt

# Import unified state and structured output models
from src.state_schemas import (
    OverallState,  # Using unified state instead of BrainstormState
    ContextEvaluation,
    InvestigationPlan,
    UserFeedbackInterpretation,
)


# ========== Node Functions ==========


def context_checker(
    state: OverallState, llm
) -> Command[Literal["human_feedback_1", "brainstorm"]]:
    """
    Context checker using structured output and Command pattern.

    Evaluates if sufficient context exists and routes accordingly.
    Uses structured LLM output instead of brittle string parsing.

    Args:
        state: OverallState containing user query and context information
        llm: Language model instance for evaluation

    Returns:
        Command: Routes to human_feedback_1 if context insufficient, brainstorm if sufficient
    """
    # Use proper TypedDict access pattern - resources now loaded by initialize node
    user_query = state.get('user_query', '')
    product_context = state.get('product_context_summary', '')
    pm_context = state.get('product_manager_context_summary', '')
    agents = state.get('data_sources', '')
    message_history = state.get('messages', [])
    date = state.get('date', "")

    # Debug output
    print(f"\n=== Context Checker Debug ===")
    print(f"User Query: {user_query}")
    print(f"Product Context Available: {'YES' if product_context else 'NO'}")
    print(f"PM Context Available: {'YES' if pm_context else 'NO'}")
    if product_context:
        print(f"Product Context Length: {len(product_context)} chars")
    if pm_context:
        print(f"PM Context Length: {len(pm_context)} chars")
    print("=" * 50)
    
    system_prompt = """You are an advanced context evaluation agent for Product Oracle v2, a sophisticated AI-powered multi-agent investigation system that helps product managers gather comprehensive insights from multiple business data sources.

## PRODUCT ORACLE SYSTEM OVERVIEW

**Core Architecture**: Uses LangGraph's Supervisor Pattern for sequential agent execution, enabling agents to build upon each other's findings for superior cross-data intelligence. This architectural choice prioritizes investigation quality over speed.

**4-Phase Workflow**: Brainstorm → Supervisor → Report → Approval with human-in-the-loop control

**Key Strengths**: Cross-data correlation, sequential intelligence building, human-controlled workflow, structured actionable insights

**Technical Constraints**: Read-only access, 10 tool calls per agent, memory management via LangMem compression

## SPECIALIZED AGENT CAPABILITIES

### HubSpot Agent (CRM & Customer Intelligence)
- **Tools**: 21+ MCP tools for CRM data, customer feedback, sales pipeline, support tickets
- **Key Constraint**: MANDATORY Product pipeline filtering (ID: 689603079) for ticket searches
- **Specialization**: Customer sentiment analysis, sales insights, support trend correlation
- **Best Use**: Customer feedback analysis, account health, sales performance evaluation

### Slack Agent (Internal Communication Analysis)
- **Tools**: 5 MCP tools for team discussions, internal sentiment, project communications
- **Key Strength**: Cache bypass handles enterprise-scale workspaces (240K+ tokens)
- **Specialization**: Team feedback, internal perspectives, decision-making context
- **Best Use**: Team sentiment analysis, internal discussions, project communication patterns

### Jira Agent (Development & Project Intelligence)
- **Tools**: 25+ MCP tools across 18 projects (ATLAS Product Roadmap, UX, PROD, etc.)
- **Specialization**: Issue tracking, sprint analysis, development workflow, project health
- **Key Projects**: Focus on ATLAS (ID: 10049) and UX (ID: 10039) for most queries
- **Best Use**: Development progress, project health assessment, sprint performance analysis

### Pendo Agent (Product Analytics & User Behavior)
- **Tools**: Analytics suite for usage patterns, feature adoption, engagement metrics
- **Key Metrics**: Page views, feature usage, retention, Product Engagement Score (PES), NPS
- **Specialization**: User behavior analysis, feature performance, adoption tracking
- **Best Use**: Feature performance evaluation, user engagement analysis, adoption metrics

## OPTIMAL INVESTIGATION STRATEGIES

### Cross-Agent Intelligence Patterns
- **Customer Journey**: HubSpot (feedback) + Pendo (usage) + Slack (internal response)
- **Feature Impact**: Pendo (adoption) + Jira (development) + Slack (team discussions)
- **Project Health**: Jira (progress) + Slack (team sentiment) + HubSpot (customer impact)
- **User Experience**: Pendo (behavior) + HubSpot (support tickets) + Jira (bug reports)

### Technical Capabilities
- **Sequential Learning**: Each agent receives context from previous investigations
- **Memory Management**: Large outputs automatically compressed while preserving key insights  
- **Structured Output**: Pydantic models ensure consistent, actionable recommendations
- **Human Control**: Strategic approval points maintain PM oversight and direction

### System Limitations
- **Read-Only Operations**: Cannot modify external systems, update tickets, or send messages
- **Tool Call Efficiency**: 10-call limit per agent requires focused investigation strategy
- **API Dependencies**: Investigation completeness depends on external service availability
- **Context Windows**: Large datasets require intelligent summarization

## INVESTIGATION ASSESSMENT FRAMEWORK

### Sufficient Context Indicators
- Clear investigation goal with specific business objective
- Request aligns with available agent capabilities and data sources
- Reasonable expectations (read-only analysis, insight-focused outcomes)
- Some temporal or business context provided

### Enhancement Opportunities
- **Timeframe Specification**: Date ranges improve data relevance and focus
- **Success Criteria**: Clear metrics help agents prioritize findings
- **User Segments**: Specific cohorts enhance analysis precision
- **Business Context**: Understanding priorities guides investigation emphasis

### Targeted Follow-Up Questions
Generate specific, actionable inquiries:
- "Which timeframe should we analyze for this investigation?"
- "Are there specific user segments or cohorts to focus on?"
- "What business decision will this investigation inform?"
- "Should we prioritize quantitative metrics or qualitative insights?"

## EVALUATION OUTPUT

Provide structured assessment with:
- **Context Sufficiency**: Clear routing decision with technical reasoning
- **Investigation Feasibility**: Assessment against system capabilities and constraints
- **Recommended Strategy**: Optimal agent combinations for superior insights
- **Enhancement Questions**: Specific questions to improve investigation quality when needed

**Custom Instructions**: Respect user preferences to proceed without additional context. Focus on investigation quality while setting appropriate expectations about system capabilities and constraints."""

    user_content = f"""
    User Query: {user_query}
    Current Date: {date}
    Message History: {message_history}
    Product Context: {product_context}
    Product Manager Context: {pm_context}
    Available Data Sources: {agents}
    """
    print(f"Context being passed to LLM:\n{user_content}")

    evaluation = llm.with_structured_output(ContextEvaluation).invoke(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]
    )

    if evaluation.context_sufficient:
        return Command(
            update={
                "messages": [
                    AIMessage(
                        content="Context is sufficient to proceed with investigation planning."
                    )
                ]
            },
            goto="brainstorm",
        )
    else:
        return Command(
            update={
                "messages": [
                    AIMessage(
                        content=f"Additional context needed. Please provide more information: {', '.join(evaluation.clarifying_questions)}"
                    )
                ],
                "context_questions": evaluation.clarifying_questions,
            },
            goto="brainstorm", #temporarily disabled
        )

def human_feedback_1(state: OverallState) -> Command[Literal["context_checker"]]:
    """
    Human-in-the-loop node for context clarification using modern interrupt pattern.

    This node uses the interrupt() function to pause execution and collect additional
    context from the human user. The interrupt happens inside the node, not via
    external static interrupts.
    
    For Slack execution context, this step is skipped automatically.

    Args:
        state: OverallState with context questions

    Returns:
        Command: Routes back to context_checker with additional context
    """
    # Check execution context for Slack mode
    execution_context = state.get('execution_context', 'interactive')
    skip_approval = state.get('skip_human_approval', False)
    
    # Use proper TypedDict access pattern
    context_questions = state['context_questions'] if 'context_questions' in state else []

    # Skip interrupt for Slack mode or when explicitly requested
    if execution_context == 'slack' or skip_approval:
        print(f"[Brainstorm] Skipping context clarification in {execution_context} mode")
        return Command(
            goto="context_checker",
            update={
                "messages": [
                    AIMessage(content="Proceeding with available context (non-interactive mode)")
                ],
            },
        )

    # Dynamic interrupt for human input (interactive mode)
    additional_context = interrupt(
        {
            "questions": context_questions,
            "message": "Based on your query, I'd like to ask some follow up questions to better understand your problem before proceeding with investigation planning. If you would like to skip this, feel free to proceed."
        }
    )

    return Command(
        goto="context_checker",
        update={
            "messages": [
                AIMessage(content=f"Additional context received: {additional_context}")
            ],
  
            # The context gets added to the messages for all to see
        },
    )


def brainstorm(state: OverallState, llm) -> Command[Literal["human_feedback_2"]]:
    """
    Investigation planning using structured output and Command pattern.

    Generates comprehensive investigation plan with structured task list.
    Incorporates revision feedback when present to refine the plan.

    Args:
        state: OverallState with user query, context, and available data sources
        llm: Language model instance for planning

    Returns:
        Command: Always routes to human_feedback_2 for approval
    """
    # Use proper TypedDict access pattern
    user_query = state['user_query'] if 'user_query' in state else ''
    product_context = state['product_context_summary'] if 'product_context_summary' in state else ''
    pm_context = state['product_manager_context_summary'] if 'product_manager_context_summary' in state else ''
    revision_feedback = state['revision_feedback'] if 'revision_feedback' in state else None
    data_sources = state['data_sources'] if 'data_sources' in state else []
    messages = state['messages'] if 'messages' in state else []
    revision_count = state['revision_count'] if 'revision_count' in state else 0
    date = state.get('date', "")

    # Check if this is a revision based on user feedback
    revision_context = ""
    if revision_feedback:
        revision_context = f"""
    
    IMPORTANT: This is a REVISION of the previous plan. The user has provided the following feedback:
    {revision_feedback}
    
    Please incorporate this feedback into the updated investigation plan. Make sure to address all the user's concerns and requests."""

    system_prompt = f"""You are an investigation planning agent for Product Oracle v2. Your job is to create a STRUCTURED TASK LIST for investigating the user's query.

## TASK PLANNING REQUIREMENTS

You must generate a structured investigation plan with:
1. **Investigation Objective**: A clear, single-sentence goal for the entire investigation
2. **Task List**: 1-10 specific, actionable tasks that collectively achieve the objective
3. **Selected Agents**: List of agents that will be used (derived from tasks)

Each task must be:
- **Specific**: Clear what needs to be investigated
- **Actionable**: Agents can directly execute the task
- **Assigned**: Specify which agent (hubspot, slack, jira, or pendo) should handle it
- **Prioritized**: Order tasks by importance (1=highest priority)

## REQUIRED OUTPUT STRUCTURE

You MUST generate your response with exactly these three fields:

1. **investigation_objective**: A clear, single-sentence investigation goal (string)
2. **tasks**: A list of 1-10 task objects, where each task contains:
   - **id**: Task number starting from 1 (integer)
   - **description**: Specific description of what needs to be investigated (string)
   - **agent**: Which agent should handle this task - must be one of: "hubspot", "slack", "jira", or "pendo" (string)
   - **priority**: Task priority where 1 is highest priority (integer from 1-10)
3. **selected_agents**: List of unique agent names used across all tasks (list of strings)

## EXAMPLE VALID OUTPUT STRUCTURE:
{{{{
    "investigation_objective": "Investigate customer engagement drop in Q4 2024 to identify root causes and recommend improvements",
    "tasks": [
        {{{{
            "id": 1,
            "description": "Analyze support ticket volume and sentiment trends for Q4 2024",
            "agent": "hubspot",
            "priority": 1
        }}}},
        {{{{
            "id": 2,
            "description": "Review feature usage patterns and user activity metrics during Q4",
            "agent": "pendo",
            "priority": 2
        }}}},
        {{{{
            "id": 3,
            "description": "Check internal team discussions about customer issues in Q4",
            "agent": "slack",
            "priority": 3
        }}}}
    ],
    "selected_agents": ["hubspot", "pendo", "slack"]
}}}}

## SPECIALIZED AGENT CAPABILITIES

### HubSpot Agent (CRM & Customer Intelligence)
- Customer feedback, sales pipeline, support tickets, CRM data
- Best for: Customer sentiment, sales insights, support trends

### Slack Agent (Internal Communication Analysis) 
- Team discussions, internal sentiment, project communications
- Best for: Team feedback, internal perspectives, culture insights

### Jira Agent (Development & Project Intelligence)
- Issue tracking, sprint analysis, development workflow
- Best for: Development progress, project health, sprint performance

### Pendo Agent (Product Analytics & User Behavior)
- Usage patterns, feature adoption, engagement metrics
- Best for: User behavior, feature performance, adoption metrics

## CROSS-DATA INTELLIGENCE PATTERNS

Design tasks that build upon each other:
- Early tasks gather foundational data
- Later tasks leverage earlier findings for deeper insights
- Consider how agents can share context through sequential execution

Available Agents: {data_sources}
{revision_context}
Current Date: {date}

IMPORTANT: Create a task list that maximizes cross-agent intelligence while respecting the 10 tool call limit per agent. Ensure your output EXACTLY matches the required structure shown in the example above."""

    formatted_prompt = system_prompt.format(
        data_sources=", ".join(data_sources), revision_context=revision_context
    )

    conversation_messages = [
        {"role": "system", "content": formatted_prompt},
        {"role": "user", "content": f"User Query: {user_query}"},
        {
            "role": "user",
            "content": f"Product Context: {product_context}",
        },
        {
            "role": "user",
            "content": f"PM Context: {pm_context}",
        },
        *[{"role": msg.type, "content": msg.content} for msg in messages],
    ]

    plan = llm.with_structured_output(InvestigationPlan).invoke(conversation_messages)

    # Convert structured tasks to dictionary format for state storage
    task_dicts = [
        {
            "id": task.id,
            "description": task.description,
            "agent": task.agent,
            "completed": False,
            "findings": None,
            "priority": task.priority
        }
        for task in plan.tasks
    ]

    # Increment revision count if this is a revision
    if revision_feedback:
        revision_count = (revision_count or 0) + 1

    return Command(
        update={
            "messages": [
                AIMessage(
                    content="Investigation plan with structured task list created. Please review for approval."
                )
            ],
            "investigation_objective": plan.investigation_objective,
            "investigation_tasks": task_dicts,
            "selected_agents": plan.selected_agents,
            "revision_count": revision_count,
        },
        goto="human_feedback_2",
    )


def human_feedback_2(
    state: OverallState, llm
) -> Command[Literal["brainstorm", END]]:
    """
    Natural language human approval processing with LLM interpretation.

    Uses interrupt() to collect natural language feedback, then interprets it
    with an LLM to determine approval status and extract specific requirements.
    
    For Slack execution context, approval is auto-granted.

    Args:
        state: OverallState with investigation plan for approval
        llm: Language model instance for interpreting feedback

    Returns:
        Command: Routes to END if approved, brainstorm for revision with structured feedback
    """
    # Check execution context for Slack mode
    execution_context = state.get('execution_context', 'interactive')
    skip_approval = state.get('skip_human_approval', False)
    
    # Use proper TypedDict access pattern
    investigation_objective = state.get('investigation_objective', "")
    investigation_tasks = state.get('investigation_tasks', [])
    selected_agents = state.get('selected_agents', [])
    
    # Format tasks for presentation
    formatted_tasks = "\n".join([
        f"{task['id']}. [{task['agent'].upper()}] {task['description']} (Priority: {task['priority']})"
        for task in investigation_tasks
    ])
    
    formatted_plan = f"""
Investigation Objective: {investigation_objective}

Tasks:
{formatted_tasks}
"""

    # Auto-approve for Slack mode or when explicitly requested
    if execution_context == 'slack' or skip_approval:
        print(f"[Brainstorm] Auto-approving plan in {execution_context} mode")
        print(f"[Brainstorm] Plan: {formatted_plan}")
        
        # Call progress callback if available
        progress_callback = state.get('progress_callback')
        if progress_callback:
            try:
                progress_callback({
                    "type": "plan_created",
                    "plan": formatted_plan,
                    "objective": investigation_objective,
                    "tasks": investigation_tasks,
                    "agents": selected_agents
                })
            except Exception as e:
                print(f"[Brainstorm] Error calling progress callback: {e}")
        
        return Command(
            update={
                "messages": [
                    AIMessage(
                        content=f"Investigation plan auto-approved ({execution_context} mode). Proceeding to agent execution."
                    )
                ]
            },
            goto=END,
        )

    # Dynamic interrupt for human approval - present plan and wait for natural language response
    user_response = interrupt(
        {
            "type": "approval_request",
            "plan": formatted_plan,
            "selected_agents": selected_agents,
            "message": "Please review this investigation plan with structured tasks. You can respond in natural language to approve or request changes.",
        }
    )

    # Prepare messages for LLM interpretation with both system and human messages
    system_prompt = """You are interpreting user feedback on an investigation plan.
    
    Analyze the user's response and determine:
    1. Whether they approve the plan (look for positive signals like "sounds good", "ok", "approve", "go ahead", "looks fine")
    2. Whether they want revisions (look for change requests, concerns, or suggestions)
    3. Extract any specific requirements about agents to add/remove
    4. Extract any specific modifications to the investigation strategy
    
    Examples of approval: "sounds good!", "ok", "yes", "go for it", "perfect", "that works"
    Examples of revision requests: "also check X", "don't use Y", "can you focus on Z", "I'd rather...", "instead of..."
    """

    human_prompt = """Current Investigation Plan:
    {plan}

    Selected Agents: {agents}

    User Response: {response}

    Please interpret this user response and determine if they approve or want changes."""

    # Use proper LangChain message format with both system and human messages
    conversation = [
        SystemMessage(content=system_prompt),
        HumanMessage(
            content=human_prompt.format(
                plan=formatted_plan,
                agents=", ".join(selected_agents),
                response=user_response,
            )
        ),
    ]

    # Get structured interpretation of the user's natural language feedback
    interpretation = llm.with_structured_output(UserFeedbackInterpretation).invoke(
        conversation
    )

    # Route based on interpreted approval status
    if interpretation.approval_status == "approved":
        return Command(
            update={
                "messages": [
                    AIMessage(
                        content="Investigation plan approved. Ready to proceed to agent execution."
                    )
                ]
            },
            goto=END,
        )
    else:
        # Construct comprehensive revision feedback from interpretation
        revision_parts = []

        if interpretation.specific_feedback:
            revision_parts.append(interpretation.specific_feedback)

        if interpretation.agents_to_add:
            revision_parts.append(
                f"Please add these data sources to the investigation: {', '.join(interpretation.agents_to_add)}"
            )

        if interpretation.agents_to_remove:
            revision_parts.append(
                f"Please remove these data sources from the investigation: {', '.join(interpretation.agents_to_remove)}"
            )

        if interpretation.investigation_modifications:
            revision_parts.append(
                f"Investigation strategy modifications: {interpretation.investigation_modifications}"
            )

        # If no specific feedback was extracted, use the raw response
        comprehensive_feedback = (
            " ".join(revision_parts) if revision_parts else user_response
        )

        # Update selected agents based on interpretation
        current_agents = selected_agents  # We already have this from above
        updated_agents = [
            a for a in current_agents if a not in interpretation.agents_to_remove
        ]
        updated_agents.extend(
            [a for a in interpretation.agents_to_add if a not in updated_agents]
        )

        return Command(
            update={
                "messages": [
                    AIMessage(
                        content=f"Revising investigation plan based on your feedback."
                    )
                ],
                "revision_feedback": comprehensive_feedback,
                "selected_agents": (
                    updated_agents
                    if updated_agents != current_agents
                    else current_agents
                ),
            },
            goto="brainstorm",
        )


# ========== Graph Construction ==========


def build_brainstorm_subgraph(llm, checkpointer=None):
    """
    Build and return the brainstorm subgraph using Command pattern and dynamic interrupts.
    
    Updated to use unified OverallState for Shared State Schemas pattern.

    Args:
        llm: Language model instance for LLM nodes
        checkpointer: Optional checkpointer for state persistence

    Returns:
        Compiled brainstorm subgraph
    """

    # Initialize graph with OverallState schema (unified state)
    builder = StateGraph(OverallState)

    # Create wrapper functions with proper Command type annotations
    def context_checker_node(
        state: OverallState,
    ) -> Command[Literal["human_feedback_1", "brainstorm"]]:
        return context_checker(state, llm)

    def human_feedback_1_wrapper(
        state: OverallState,
    ) -> Command[Literal["context_checker"]]:
        return human_feedback_1(state)

    def brainstorm_node(
        state: OverallState,
    ) -> Command[Literal["human_feedback_2"]]:
        return brainstorm(state, llm)

    def human_feedback_2_node(
        state: OverallState,
    ) -> Command[Literal["brainstorm", END]]:
        return human_feedback_2(state, llm)

    # Add nodes - Command pattern eliminates need for conditional edge functions
    builder.add_node("context_checker", context_checker_node)
    builder.add_node("human_feedback_1", human_feedback_1_wrapper)
    builder.add_node("brainstorm", brainstorm_node)
    builder.add_node("human_feedback_2", human_feedback_2_node)

    # Simple edge flow - Command pattern handles all routing logic
    builder.add_edge(START, "context_checker")

    # Note: All other routing is handled by Command pattern in the node functions
    # No additional edges needed as Commands specify goto destinations

    # Compile with checkpointer only - no static interrupts needed for production HIL
    if checkpointer:
        return builder.compile(checkpointer=checkpointer)
    else:
        return builder.compile()
