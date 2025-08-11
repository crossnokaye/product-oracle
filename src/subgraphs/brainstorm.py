"""
Brainstorm Subgraph for Product Oracle v2
Responsible for context validation, investigation planning, and human-in-the-loop approval.
"""

from typing import Literal
from langchain_core.messages import AIMessage
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt

# Import state and structured output models
from src.state_schemas import (
    BrainstormState,
    ContextEvaluation,
    InvestigationPlan,
    ApprovalDecision
)


# ========== Node Functions ==========

def context_checker(state: BrainstormState, llm) -> Command[Literal["human_feedback_1", "brainstorm"]]:
    """
    Context checker using structured output and Command pattern.
    
    Evaluates if sufficient context exists and routes accordingly.
    Uses structured LLM output instead of brittle string parsing.
    
    Args:
        state: BrainstormState containing user query and context information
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
    User Query: {state['user_query']}
    Product Context: {state['product_context_summary']}
    Product Manager Context: {state['product_manager_context_summary']}
    """
    
    evaluation = llm.with_structured_output(ContextEvaluation).invoke([
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ])
    
    if evaluation.context_sufficient:
        return Command(
            update={
                "messages": [AIMessage(content="Context is sufficient to proceed with investigation planning.")]
            },
            goto="brainstorm"
        )
    else:
        return Command(
            update={
                "messages": [AIMessage(content=f"Additional context needed. Please provide more information: {', '.join(evaluation.clarifying_questions)}")],
                "context_questions": evaluation.clarifying_questions
            },
            goto="human_feedback_1"
        )


def human_feedback_1(state: BrainstormState) -> Command[Literal["context_checker"]]:
    """
    Human-in-the-loop node for context clarification using modern interrupt pattern.
    
    This node uses the interrupt() function to pause execution and collect additional 
    context from the human user. The interrupt happens inside the node, not via 
    external static interrupts.
    
    Args:
        state: BrainstormState with context questions
        
    Returns:
        Command: Routes back to context_checker with additional context
    """
    
    # Dynamic interrupt for human input
    additional_context = interrupt({
        "questions": state.get("context_questions", []),
        "message": "Please provide additional context to proceed with investigation planning",
        "current_context": {
            "product_context": state.get("product_context_summary", ""),
            "pm_context": state.get("product_manager_context_summary", "")
        }
    })
    
    return Command(
        goto="context_checker",
        update={
            "messages": [AIMessage(content=f"Additional context received: {additional_context}")],
            "additional_context": additional_context
        }
    )


def brainstorm(state: BrainstormState, llm) -> Command[Literal["human_feedback_2"]]:
    """
    Investigation planning using structured output and Command pattern.
    
    Generates comprehensive investigation plan with agent selection.
    Uses structured LLM output instead of manual string parsing.
    
    Args:
        state: BrainstormState with user query, context, and available data sources
        llm: Language model instance for planning
        
    Returns:
        Command: Always routes to human_feedback_2 for approval
    """
    
    system_prompt = """You are an investigation planning agent. Create a comprehensive, structured investigation plan based on the user query and available context.

    Available Data Sources: {data_sources}
    
    Your responsibilities:
    1. Analyze the user query in context of product and PM information
    2. Create a detailed, step-by-step investigation strategy
    3. Select the most appropriate data sources/agents for this investigation
    4. Provide recommended execution order
    5. Define clear success criteria
    6. Assess complexity level
    
    Focus on creating actionable, specific plans that will yield meaningful insights."""
    
    formatted_prompt = system_prompt.format(
        data_sources=", ".join(state["data_sources"])
    )
    
    conversation_messages = [
        {"role": "system", "content": formatted_prompt},
        {"role": "user", "content": f"User Query: {state['user_query']}"},
        {"role": "user", "content": f"Product Context: {state['product_context_summary']}"},
        {"role": "user", "content": f"PM Context: {state['product_manager_context_summary']}"},
        *[{"role": msg.type, "content": msg.content} for msg in state["messages"]]
    ]
    
    plan = llm.with_structured_output(InvestigationPlan).invoke(conversation_messages)
    
    return Command(
        update={
            "messages": [AIMessage(content="Investigation plan created. Please review for approval.")],
            "investigation_plan": plan.investigation_strategy,
            "selected_agents": plan.selected_agents
        },
        goto="human_feedback_2"
    )


def human_feedback_2(state: BrainstormState) -> Command[Literal["brainstorm"]]:
    """
    Human approval processing using modern interrupt pattern for deployment.
    
    Uses interrupt() function to pause execution and collect human approval decision.
    The interrupt happens inside the node for proper deployment patterns.
    
    Args:
        state: BrainstormState with investigation plan for approval
        
    Returns:
        Command: Routes to END if approved, brainstorm for revision
    """
    
    # Dynamic interrupt for human approval
    approval_response = interrupt({
        "type": "approval_request",
        "plan": state.get("investigation_plan", ""),
        "selected_agents": state.get("selected_agents", []),
        "question": "Do you approve this investigation plan?",
        "options": ["approve", "revise", "clarify"]
    })
    
    # Process the approval response
    if approval_response.get("decision") == "approve":
        return Command(
            update={
                "messages": [AIMessage(content="Investigation plan approved. Ready to proceed to agent execution.")]
            },
            goto=END
        )
    else:
        # Handle revision or clarification requests
        feedback_message = approval_response.get("feedback", "Plan needs revision")
        return Command(
            update={
                "messages": [AIMessage(content=f"Revising investigation plan based on feedback: {feedback_message}")],
                "revision_feedback": feedback_message
            },
            goto="brainstorm"
        )


# ========== Graph Construction ==========

def build_brainstorm_subgraph(llm, checkpointer=None):
    """
    Build and return the brainstorm subgraph using Command pattern and dynamic interrupts.
    
    Args:
        llm: Language model instance for LLM nodes
        checkpointer: Optional checkpointer for state persistence
        
    Returns:
        Compiled brainstorm subgraph
    """
    
    # Initialize graph with BrainstormState schema
    builder = StateGraph(BrainstormState)
    
    # Create node functions with llm closure
    def context_checker_node(state: BrainstormState):
        return context_checker(state, llm)
    
    def brainstorm_node(state: BrainstormState):
        return brainstorm(state, llm)
    
    # Add nodes - Command pattern eliminates need for conditional edge functions
    builder.add_node("context_checker", context_checker_node)
    builder.add_node("human_feedback_1", human_feedback_1)  
    builder.add_node("brainstorm", brainstorm_node)
    builder.add_node("human_feedback_2", human_feedback_2)
    
    # Simple edge flow - Command pattern handles all routing logic
    builder.add_edge(START, "context_checker")
    
    # Add explicit edge from human_feedback_2 to END for proper termination
    builder.add_edge("human_feedback_2", END)
    
    # Compile with checkpointer only - no static interrupts needed for production HIL
    if checkpointer:
        return builder.compile(checkpointer=checkpointer)
    else:
        return builder.compile()
