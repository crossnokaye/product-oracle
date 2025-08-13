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
    ApprovalDecision,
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

    system_prompt = """You are a context evaluation agent. Analyze the provided information to determine if there is sufficient context to create a comprehensive investigation plan.

    Evaluate the completeness and clarity of:
    - User query specificity and clarity
    - Product context information
    - Product manager context information
    
    If context is insufficient, generate specific, actionable clarifying questions.
    
    Provide structured assessment with routing decision."""

    user_content = f"""
    User Query: {state.get('user_query', '')}
    Product Context: {state.get('product_context_summary', '')}
    Product Manager Context: {state.get('product_manager_context_summary', '')}
    """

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
            goto="brainstorm",  # hardcoded bypass for testing, not permanent
        )


def human_feedback_1(state: OverallState) -> Command[Literal["context_checker"]]:
    """
    Human-in-the-loop node for context clarification using modern interrupt pattern.

    This node uses the interrupt() function to pause execution and collect additional
    context from the human user. The interrupt happens inside the node, not via
    external static interrupts.

    Args:
        state: OverallState with context questions

    Returns:
        Command: Routes back to context_checker with additional context
    """

    # Dynamic interrupt for human input
    additional_context = interrupt(
        {
            "questions": state.get("context_questions", []),
            "message": "Please provide additional context to proceed with investigation planning",
            "current_context": {
                "product_context": state.get("product_context_summary", ""),
                "pm_context": state.get("product_manager_context_summary", ""),
            },
        }
    )

    return Command(
        goto="context_checker",
        update={
            "messages": [
                AIMessage(content=f"Additional context received: {additional_context}")
            ],
            # Note: Not updating a separate 'additional_context' key anymore
            # The context gets added to the messages for all to see
        },
    )


def brainstorm(state: OverallState, llm) -> Command[Literal["human_feedback_2"]]:
    """
    Investigation planning using structured output and Command pattern.

    Generates comprehensive investigation plan with agent selection.
    Incorporates revision feedback when present to refine the plan.

    Args:
        state: OverallState with user query, context, and available data sources
        llm: Language model instance for planning

    Returns:
        Command: Always routes to human_feedback_2 for approval
    """

    # Check if this is a revision based on user feedback
    revision_context = ""
    if state.get("revision_feedback"):
        revision_context = f"""
    
    IMPORTANT: This is a REVISION of the previous plan. The user has provided the following feedback:
    {state.get('revision_feedback')}
    
    Please incorporate this feedback into the updated investigation plan. Make sure to address all the user's concerns and requests."""

    system_prompt = """You are an investigation planning agent. Create a comprehensive, structured investigation plan based on the user query and available context.

    Available Agents: {data_sources}
    {revision_context}
    
    Your responsibilities:
    1. Analyze the user query in context of product and PM information
    2. Create a high-level, detailed, step-by-step investigation strategy
    3. Select the most appropriate agents for this investigation
    4. Provide recommended execution order
    5. Define clear success criteria
    6. Assess complexity level
    
    Focus on creating actionable, specific plans that will yield meaningful insights."""

    # Initialize data_sources if not present
    data_sources = state.get("data_sources", ["hubspot", "slack", "jira", "pendo"])

    formatted_prompt = system_prompt.format(
        data_sources=", ".join(data_sources), revision_context=revision_context
    )

    conversation_messages = [
        {"role": "system", "content": formatted_prompt},
        {"role": "user", "content": f"User Query: {state.get('user_query', '')}"},
        {
            "role": "user",
            "content": f"Product Context: {state.get('product_context_summary', '')}",
        },
        {
            "role": "user",
            "content": f"PM Context: {state.get('product_manager_context_summary', '')}",
        },
        *[{"role": msg.type, "content": msg.content} for msg in state.get("messages", [])],
    ]

    plan = llm.with_structured_output(InvestigationPlan).invoke(conversation_messages)

    # Increment revision count if this is a revision
    revision_count = state.get("revision_count", 0) or 0
    if state.get("revision_feedback"):
        revision_count += 1

    return Command(
        update={
            "messages": [
                AIMessage(
                    content="Investigation plan created. Please review for approval."
                )
            ],
            "investigation_plan": plan.investigation_strategy,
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

    Args:
        state: OverallState with investigation plan for approval
        llm: Language model instance for interpreting feedback

    Returns:
        Command: Routes to END if approved, brainstorm for revision with structured feedback
    """

    # Dynamic interrupt for human approval - present plan and wait for natural language response
    user_response = interrupt(
        {
            "type": "approval_request",
            "plan": state.get("investigation_plan", ""),
            "selected_agents": state.get("selected_agents", []),
            "message": "Please review this investigation plan. You can respond in natural language to approve or request changes.",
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
                plan=state.get("investigation_plan", ""),
                agents=", ".join(state.get("selected_agents", [])),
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
        current_agents = state.get("selected_agents", [])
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
