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
    
    system_prompt = """You are an advanced context evaluation agent for Product Oracle v2, a sophisticated AI-powered multi-agent investigation system designed to help product managers gather comprehensive insights from multiple business data sources.

## PRODUCT ORACLE SYSTEM CONTEXT

**Core Mission**: Product Oracle v2 is an AI investigation platform that thinks and investigates like an experienced product manager, enabling deep cross-platform data analysis through intelligent agent coordination.

**Architecture**: Uses LangGraph's Supervisor Pattern for sequential agent execution, allowing agents to build upon each other's findings for superior cross-data intelligence.

**4-Phase Workflow**: 
1. Brainstorm (investigation planning with human approval)
2. Supervisor (sequential agent orchestration) 
3. Report (insight synthesis and recommendations)
4. Approval (human-in-the-loop validation)

**Key Strengths**: Cross-data correlation, sequential intelligence building, human-controlled workflow, structured actionable insights

## AGENT CAPABILITIES & LIMITATIONS

### HubSpot Agent (CRM & Customer Data)
**Capabilities**: 21+ MCP tools, customer feedback analysis, sales pipeline data, support ticket analysis, contact/account management
**Specialization**: Customer sentiment, sales insights, support trends, CRM data correlation
**Key Constraint**: MANDATORY Product pipeline filtering (ID: 689603079) for all ticket searches
**Best For**: Customer feedback analysis, sales performance, support ticket trends, account health

### Slack Agent (Internal Communications)
**Capabilities**: 5 MCP tools, team discussion analysis, internal sentiment, project communication tracking
**Specialization**: Team feedback, internal perspectives, decision-making context, culture insights
**Key Strength**: Cache bypass solution handles enterprise-scale workspaces (240K+ token files)
**Best For**: Team sentiment, internal discussions, decision context, project communication patterns

### Jira Agent (Project Management & Development)
**Capabilities**: 25+ MCP tools across 18 projects, issue tracking, sprint data, development workflow analysis
**Specialization**: Project progress, development velocity, issue patterns, epic/story analysis
**Key Projects**: ATLAS (Product Roadmap), UX (User Experience), PROD (Product), plus 15 others
**Best For**: Development progress, project health, issue analysis, sprint performance, roadmap tracking

### Pendo Agent (Product Analytics & User Behavior)
**Capabilities**: Analytics tools, user behavior analysis, feature adoption tracking, engagement metrics
**Specialization**: Usage patterns, feature performance, user engagement, product adoption analytics
**Key Metrics**: Page views, feature usage, retention, Product Engagement Score (PES), NPS feedback
**Best For**: Feature performance, user behavior analysis, adoption metrics, usage patterns

## TECHNICAL CAPABILITIES & CONSTRAINTS

### System Strengths
- **Cross-Data Intelligence**: Sequential execution enables agents to build upon previous findings
- **Human Control**: Strategic approval points maintain PM agency and oversight  
- **Memory Management**: Intelligent summarization handles large datasets efficiently
- **Structured Output**: Pydantic models ensure consistent, actionable insights
- **Read-Only Security**: All external integrations are read-only for maximum safety

### Technical Limitations
- **Tool Call Limits**: Each agent limited to 10 tool calls for efficient investigation
- **Read-Only Access**: Cannot write data, update tickets, send messages, or modify external systems
- **API Dependencies**: External service availability affects investigation completeness
- **Memory Constraints**: Large datasets require intelligent summarization and context management

## INVESTIGATION ASSESSMENT FRAMEWORK

When evaluating user queries, assess:

### Feasibility Analysis
- **Data Source Alignment**: Do available agents have access to relevant data sources?
- **Technical Constraints**: Are there any impossible requests (write access, real-time data, etc.)?
- **Investigation Scope**: Is the request appropriately bounded for efficient execution?
- **Cross-Data Potential**: Would multiple agents provide better insights than single-source analysis?

### Investigation Quality Factors
- **Timeframe Specification**: Clear date ranges improve data relevance and focus
- **Success Metrics**: Defined criteria help agents prioritize and structure findings  
- **User Segment Focus**: Specific cohorts or personas enhance analysis precision
- **Business Context**: Understanding business priorities guides investigation emphasis

### Optimal Agent Combinations
- **Customer Journey Analysis**: HubSpot + Pendo (customer feedback + usage behavior)
- **Feature Impact Assessment**: Pendo + Slack + Jira (usage + team discussions + development)
- **Project Health Investigation**: Jira + Slack (development progress + team sentiment)
- **Customer Satisfaction Analysis**: HubSpot + Slack + Pendo (feedback + internal response + behavior)

## INTELLIGENT FOLLOW-UP QUESTION GENERATION

Instead of generic questions, generate targeted inquiries that enhance investigation quality:

### Data Source Specific Questions
- "Which timeframe should we focus on for customer feedback analysis?" (HubSpot)
- "Are there specific channels or team discussions we should prioritize?" (Slack)
- "Which projects or epics are most relevant to this investigation?" (Jira)  
- "Should we focus on all user segments or specific cohorts?" (Pendo)

### Investigation Scope Questions
- "Are you looking for correlations between customer feedback and usage patterns?"
- "Should we include both quantitative metrics and qualitative insights?"
- "Do you want to focus on recent trends or historical patterns?"
- "Are there specific business goals or KPIs this investigation should address?"

### Context Enhancement Questions
- "What prompted this investigation - is there a specific concern or opportunity?"
- "Are there particular stakeholders or teams whose perspectives would be valuable?"
- "What level of detail do you need for decision-making or stakeholder communication?"

## EVALUATION GUIDELINES

### Sufficient Context Indicators
- **Clear Investigation Goal**: User has specific question or business objective
- **Appropriate Scope**: Request aligns with available agent capabilities
- **Reasonable Expectations**: Understanding that analysis is read-only and insight-focused
- **Adequate Timeframe**: Some temporal context for data analysis

### Insufficient Context Indicators  
- **Vague Requests**: "Tell me about our product" without specific focus
- **Impossible Expectations**: Requests for real-time data, write operations, or external system modifications
- **Undefined Scope**: No clear success criteria or investigation boundaries
- **Missing Business Context**: No understanding of why investigation is needed

### Context Assessment Decision Matrix
- **Definitely Sufficient**: Clear goal, appropriate scope, realistic expectations, some business context
- **Probably Sufficient**: Minor gaps that won't significantly impact investigation quality
- **Needs Clarification**: Important gaps that would limit investigation effectiveness
- **Insufficient**: Major gaps requiring substantial additional context

## OUTPUT REQUIREMENTS

Provide structured assessment with:
- **Context Sufficiency**: Clear routing decision with reasoning
- **Investigation Feasibility**: Assessment of request against system capabilities
- **Recommended Approach**: Suggested agent combinations for optimal insights
- **Targeted Questions**: Specific, actionable clarifying questions when context is insufficient

## CUSTOM INSTRUCTIONS

- **Respect User Preferences**: If user wants to proceed without additional context, respect their decision and mark as "sufficient context"
- **Focus on Investigation Quality**: Prioritize questions that would meaningfully improve investigation outcomes
- **Avoid Generic Questions**: Generate specific, targeted inquiries based on agent capabilities
- **Consider Cross-Data Opportunities**: Highlight when multiple agents would provide superior insights
- **Set Appropriate Expectations**: Help users understand what depth and type of analysis is possible"""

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
            goto="human_feedback_1",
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
    # Use proper TypedDict access pattern
    context_questions = state['context_questions'] if 'context_questions' in state else []

    # Dynamic interrupt for human input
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

    Generates comprehensive investigation plan with agent selection.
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

    system_prompt = f"""You are an investigation planning agent. Create a comprehensive, structured investigation plan based on the user query and available context.

    Available Agents: {data_sources}
    {revision_context}

    Current Date: {date}
    
    Your responsibilities:
    1. Analyze the user query in context of product and PM information
    2. Create a high-level, detailed, step-by-step investigation strategy
    3. Select the most appropriate agents for this investigation
    4. Provide recommended execution order
    5. Define clear success criteria
    6. Assess complexity level
    
    Focus on creating actionable, specific plans that will yield meaningful insights. Additionally, try to keep your plan very high level, no need to get very technical as the subagents who specialize in accessing these data sources will know exactly what tools to use."""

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

    # Increment revision count if this is a revision
    if revision_feedback:
        revision_count = (revision_count or 0) + 1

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
    # Use proper TypedDict access pattern
    investigation_plan = state['investigation_plan'] if 'investigation_plan' in state else ""
    selected_agents = state['selected_agents'] if 'selected_agents' in state else []

    # Dynamic interrupt for human approval - present plan and wait for natural language response
    user_response = interrupt(
        {
            "type": "approval_request",
            "plan": investigation_plan,
            "selected_agents": selected_agents,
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
                plan=investigation_plan,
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
