"""
Report Subgraph for Product Oracle v2
Generates comprehensive final reports based on investigation work completed by supervisor and agent orchestration.
Updated to use unified OverallState for Shared State Schemas pattern.
"""

from typing import Literal
import datetime

# LangGraph imports
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command

# LangChain imports
from langchain_core.messages import AIMessage

# State schemas - Using unified state
from src.state_schemas import (
    OverallState,  # Using unified state instead of ReportState
    AgentInsightsOutput,
    RecommendationsOutput,
    IntroductionOutput,
)

# ========== Node Functions ==========


def generate_agent_insights(
    state: OverallState, llm
) -> Command[Literal["generate_recommendations"]]:
    """
    Agent insights generation using structured output.

    Analyzes investigation data to generate comprehensive insights that answer the user's query.
    Uses structured LLM output for reliable data processing and validation.

    Args:
        state: OverallState containing user query, investigation plan, and agent summaries
        llm: Language model instance

    Returns:
        Command: Routes to generate_recommendations with insights content
    """

    system_prompt = """You are an expert data analyst specializing in product investigation reports. Your task is to analyze the investigation data and generate comprehensive insights that directly answer the user's query.

Create detailed insights that:
1. Synthesize findings from all agent investigations
2. Directly address the user's original question
3. Highlight key patterns, trends, or discoveries
4. Connect data points across different sources
5. Provide actionable intelligence for product decisions

Format your output in clear, professional markdown with appropriate headers and structure."""

    # Handle investigation_plan which is now a string instead of a list
    investigation_plan_str = state.get('investigation_plan', 'No specific plan provided')
    
    # Extract agent findings from messages instead of deprecated agent_summaries
    agent_messages = [msg for msg in state.get('messages', []) if hasattr(msg, 'content')]
    
    user_content = f"""
User Query: {state.get('user_query', '')}
Investigation Plan: {investigation_plan_str}
Selected Agents: {', '.join(state.get('selected_agents', []))}

Investigation Messages History:
{chr(10).join(f"- {msg.content}" for msg in agent_messages[-10:] if hasattr(msg, 'content'))}
"""

    insights_output = llm.with_structured_output(AgentInsightsOutput).invoke(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]
    )

    return Command(
        update={
            "messages": [AIMessage(content="Agent insights generated successfully.")],
            "agent_insights": insights_output.insights_content,
        },
        goto="generate_recommendations",
    )


def generate_recommendations(
    state: OverallState, llm
) -> Command[Literal["generate_intro"]]:
    """
    Recommendations generation using structured output.

    Generates actionable next steps and additional investigation recommendations
    based on the insights and original investigation scope.

    Args:
        state: OverallState with user query, investigation plan, and agent summaries
        llm: Language model instance

    Returns:
        Command: Routes to generate_intro with recommendations content
    """

    system_prompt = """You are a strategic product advisor specializing in actionable recommendations. Based on the investigation findings, generate practical next steps and additional investigation opportunities.

Your recommendations should:
1. Provide specific, actionable next steps based on the findings
2. Identify potential areas requiring further investigation
3. Prioritize recommendations by impact and feasibility
4. Address any gaps or limitations in the current investigation
5. Consider both short-term and long-term strategic implications

Format your output in clear, professional markdown with prioritized sections."""

    # Handle investigation_plan which is now a string
    investigation_plan_str = state.get('investigation_plan', 'No specific plan provided')
    
    # Extract agent findings from messages instead of deprecated agent_summaries
    agent_messages = [msg for msg in state.get('messages', []) if hasattr(msg, 'content')]
    
    user_content = f"""
User Query: {state.get('user_query', '')}
Investigation Plan: {investigation_plan_str}
Selected Agents: {', '.join(state.get('selected_agents', []))}

Investigation Messages History:
{chr(10).join(f"- {msg.content}" for msg in agent_messages[-10:] if hasattr(msg, 'content'))}
"""

    recommendations_output = llm.with_structured_output(RecommendationsOutput).invoke(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]
    )

    return Command(
        update={
            "messages": [AIMessage(content="Recommendations generated successfully.")],
            "recommendations": recommendations_output.recommendations_content,
        },
        goto="generate_intro",
    )


def generate_intro(state: OverallState, llm) -> Command[Literal["finalize_report"]]:
    """
    Introduction generation using structured output.

    Creates a professional introduction with title and executive summary
    based on the generated insights and recommendations for PM consumption.

    Args:
        state: OverallState with generated insights and recommendations
        llm: Language model instance

    Returns:
        Command: Routes to finalize_report with introduction content
    """

    system_prompt = """You are an executive communications specialist. Create a compelling introduction for a product investigation report that enables a product manager to understand the key findings at a glance.

Your introduction should include:
1. A clear, descriptive title for the investigation
2. A concise executive summary highlighting the most important findings
3. A brief overview of the investigation scope and methodology
4. Key takeaways that a busy PM can grasp immediately

Format your output in professional, executive-level language suitable for leadership consumption."""

    # Use .get() for Optional fields
    agent_insights = state.get('agent_insights', '')
    recommendations = state.get('recommendations', '')
    
    user_content = f"""
Original Investigation Query: {state.get('user_query', '')}

Generated Insights Summary:
{agent_insights[:500] if agent_insights else 'No insights generated'}...

Generated Recommendations Summary:
{recommendations[:500] if recommendations else 'No recommendations generated'}...
"""

    intro_output = llm.with_structured_output(IntroductionOutput).invoke(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]
    )

    return Command(
        update={
            "messages": [
                AIMessage(
                    content="Introduction and executive summary generated successfully."
                )
            ],
            "intro": intro_output.intro_content,
        },
        goto="finalize_report",
    )


def finalize_report(state: OverallState) -> dict:
    """
    Python logic function to compile the final structured report.

    Concatenates intro, agent_insights, and recommendations into a cohesive,
    professional report document with proper formatting and structure.

    Args:
        state: OverallState with all generated sections

    Returns:
        dict: State update with compiled final report
    """

    # Create structured report with professional formatting
    report_sections = [
        "# Product Investigation Report",
        "",
        "---",
        "",
        state.get("intro", ""),
        "",
        "---",
        "",
        "## Investigation Insights",
        "",
        state.get("agent_insights", ""),
        "",
        "---",
        "",
        "## Recommendations & Next Steps",
        "",
        state.get("recommendations", ""),
        "",
        "---",
        "",
        f"*Report generated on {datetime.datetime.now().strftime('%Y-%m-%d at %H:%M:%S')}*",
        f"*Investigation completed using: {', '.join(state.get('selected_agents', []))}*",
    ]

    # Join sections with proper spacing
    compiled_report = "\n".join(report_sections)

    # final_report is Optional[List[str]] in OverallState
    return {
        "messages": [
            AIMessage(content="Final report compilation completed successfully.")
        ],
        "final_report": [compiled_report],
    }


# ========== Graph Construction ==========


def build_report_subgraph(llm=None, checkpointer=None):
    """
    Build and return the report subgraph with linear processing flow.
    
    Updated to use unified OverallState for Shared State Schemas pattern.

    Args:
        llm: Language model instance (optional, for testing)
        checkpointer: Checkpointer instance (optional, for persistence)

    Returns:
        StateGraph: Compiled report subgraph ready for execution
    """

    # Initialize graph with OverallState schema (unified state)
    builder = StateGraph(OverallState)

    # Create wrapper functions that include llm parameter
    def generate_agent_insights_wrapper(
        state: OverallState,
    ) -> Command[Literal["generate_recommendations"]]:
        return generate_agent_insights(state, llm)

    def generate_recommendations_wrapper(
        state: OverallState,
    ) -> Command[Literal["generate_intro"]]:
        return generate_recommendations(state, llm)

    def generate_intro_wrapper(
        state: OverallState,
    ) -> Command[Literal["finalize_report"]]:
        return generate_intro(state, llm)

    # Add nodes - Command pattern handles routing automatically
    builder.add_node("generate_agent_insights", generate_agent_insights_wrapper)
    builder.add_node("generate_recommendations", generate_recommendations_wrapper)
    builder.add_node("generate_intro", generate_intro_wrapper)
    builder.add_node("finalize_report", finalize_report)

    # Linear edge flow - matches PDF visualization
    builder.add_edge(START, "generate_agent_insights")
    builder.add_edge("finalize_report", END)

    # Compile with checkpointer and return
    if checkpointer:
        return builder.compile(checkpointer=checkpointer)
    else:
        return builder.compile()
