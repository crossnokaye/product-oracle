# Report Subgraph Overview

## Overview
The Report subgraph is responsible for generating a comprehensive final report based on the investigation work completed by the supervisor and agent orchestration. It follows a linear processing flow to create standardized, professional reports for product managers. The subgraph operates within its own `ReportState` schema and integrates with the overall orchestration through state transformation wrappers.

## Dependencies
```python
from typing import TypedDict, Annotated, list, str, Dict, Literal
from langchain_core.messages import AnyMessage, AIMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.types import Command
from langmem.short_term import RunningSummary
from pydantic import BaseModel, Field
```

## Structured Output Models

```python
class AgentInsightsOutput(BaseModel):
    """Structured output for agent insights generation"""
    insights_content: str = Field(description="Main insights content in markdown format")
    key_findings: list[str] = Field(description="List of key findings discovered")
    data_confidence: float = Field(default=1.0, description="Confidence in the insights (0.0-1.0)")
    insights_complete: bool = Field(default=True, description="Whether insights generation is complete")

class RecommendationsOutput(BaseModel):
    """Structured output for recommendations generation"""
    recommendations_content: str = Field(description="Main recommendations content in markdown format")
    next_steps: list[str] = Field(description="Specific next steps to take")
    additional_investigations: list[str] = Field(default=[], description="Potential areas for further investigation")
    priority_level: str = Field(default="medium", description="Priority level: low, medium, high")

class IntroductionOutput(BaseModel):
    """Structured output for introduction generation"""
    title: str = Field(description="Investigation report title")
    executive_summary: str = Field(description="Brief executive summary for PM overview")
    intro_content: str = Field(description="Full introduction content in markdown format")
    report_scope: str = Field(description="Brief description of investigation scope")
```

## State Schema
```python
class ReportState(BaseState):
    """State schema for report subgraph - inherits messages and context from BaseState"""
    user_query: str                              # Original user query from OverallState
    investigation_plan: list[str]                # Investigation plan from OverallState
    selected_agents: list[str]                   # Agents that were used in investigation
    agent_summaries: list[str]                   # Completed agent summaries from supervisor
    context: dict[str, RunningSummary]           # Inherited context for coordination
    intro: str                                   # Generated introduction section
    agent_insights: str                          # Generated insights section
    recommendations: str                         # Generated recommendations section
    final_report: list[str]                      # Final compiled report
```

## Node Functions

### 1. Generate Agent Insights Node
```python
def generate_agent_insights(state: ReportState) -> Command[Literal["generate_recommendations"]]:
    """
    Agent insights generation using structured output.
    
    Analyzes investigation data to generate comprehensive insights that answer the user's query.
    Uses structured LLM output for reliable data processing and validation.
    
    Args:
        state: ReportState containing user query, investigation plan, and agent summaries
        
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
    
    user_content = f"""
    User Query: {state['user_query']}
    Investigation Plan: {', '.join(state['investigation_plan']) if state['investigation_plan'] else 'No specific plan provided'}
    Selected Agents: {', '.join(state['selected_agents'])}
    
    Agent Investigation Results:
    {chr(10).join(f"- {summary}" for summary in state['agent_summaries'])}
    
    Additional Context from Investigation:
    {chr(10).join(f"- {msg.content}" for msg in state['messages'][-5:] if hasattr(msg, 'content'))}
    """
    
    insights_output = llm.with_structured_output(AgentInsightsOutput).invoke([
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ])
    
    return Command(
        update={
            "messages": [AIMessage(content="Agent insights generated successfully.")],
            "agent_insights": insights_output.insights_content
        },
        goto="generate_recommendations"
    )
```

### 2. Generate Recommendations Node
```python
def generate_recommendations(state: ReportState) -> Command[Literal["generate_intro"]]:
    """
    Recommendations generation using structured output.
    
    Generates actionable next steps and additional investigation recommendations
    based on the insights and original investigation scope.
    
    Args:
        state: ReportState with user query, investigation plan, and agent summaries
        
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
    
    user_content = f"""
    User Query: {state['user_query']}
    Investigation Plan: {', '.join(state['investigation_plan']) if state['investigation_plan'] else 'No specific plan provided'}
    Selected Agents: {', '.join(state['selected_agents'])}
    
    Agent Investigation Results:
    {chr(10).join(f"- {summary}" for summary in state['agent_summaries'])}
    """
    
    recommendations_output = llm.with_structured_output(RecommendationsOutput).invoke([
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ])
    
    return Command(
        update={
            "messages": [AIMessage(content="Recommendations generated successfully.")],
            "recommendations": recommendations_output.recommendations_content
        },
        goto="generate_intro"
    )
```

### 3. Generate Introduction Node
```python
def generate_intro(state: ReportState) -> Command[Literal["finalize_report"]]:
    """
    Introduction generation using structured output.
    
    Creates a professional introduction with title and executive summary
    based on the generated insights and recommendations for PM consumption.
    
    Args:
        state: ReportState with generated insights and recommendations
        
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
    
    user_content = f"""
    Original Investigation Query: {state['user_query']}
    
    Generated Insights Summary:
    {state['agent_insights'][:500]}...
    
    Generated Recommendations Summary:
    {state['recommendations'][:500]}...
    """
    
    intro_output = llm.with_structured_output(IntroductionOutput).invoke([
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ])
    
    return Command(
        update={
            "messages": [AIMessage(content="Introduction and executive summary generated successfully.")],
            "intro": intro_output.intro_content
        },
        goto="finalize_report"
    )
```

### 4. Finalize Report Node (Python Logic)
```python
def finalize_report(state: ReportState) -> dict:
    """
    Python logic function to compile the final structured report.
    
    Concatenates intro, agent_insights, and recommendations into a cohesive,
    professional report document with proper formatting and structure.
    
    Args:
        state: ReportState with all generated sections
        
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
        f"*Report generated on {__import__('datetime').datetime.now().strftime('%Y-%m-%d at %H:%M:%S')}*",
        f"*Investigation completed using: {', '.join(state.get('selected_agents', []))}*"
    ]
    
    # Join sections with proper spacing
    compiled_report = "\n".join(report_sections)
    
    return {
        "messages": [AIMessage(content="Final report compilation completed successfully.")],
        "final_report": [compiled_report]
    }
```

## Graph Construction

```python
def build_report_subgraph() -> StateGraph:
    """Build and return the report subgraph with linear processing flow"""
    
    # Initialize graph with ReportState schema
    builder = StateGraph(ReportState)
    
    # Add nodes - Command pattern handles routing automatically
    builder.add_node("generate_agent_insights", generate_agent_insights)
    builder.add_node("generate_recommendations", generate_recommendations)
    builder.add_node("generate_intro", generate_intro)
    builder.add_node("finalize_report", finalize_report)
    
    # Linear edge flow - matches PDF visualization
    builder.add_edge(START, "generate_agent_insights")
    builder.add_edge("finalize_report", END)
    
    # Compile with basic configuration
    return builder.compile()
```

## Integration with Main Graph

The report subgraph integrates with the main orchestration through the existing state transformation wrapper pattern defined in `state_transformations_overview.md`:

```python
def call_report_subgraph(state: OverallState) -> dict:
    """Transform OverallState to ReportState and backa"""
    
    # Transform to ReportState
    report_input = {
        "messages": state["messages"],
        "context": state.get("context", {}),
        "user_query": state["user_query"][0] if state["user_query"] else "",
        "investigation_plan": state.get("investigation_plan", []),
        "selected_agents": state.get("selected_agents", []),
        "agent_summaries": state.get("agent_summaries", []),  # Fixed typo
        "intro": "",
        "agent_insights": "",
        "recommendations": "",
        "final_report": []
    }
    
    # Invoke report subgraph
    result = report_subgraph.invoke(report_input)
    
    # Transform back to OverallState keys
    return {
        "messages": result["messages"],
        "context": merge_context(state.get("context", {}), result["context"]),
        "final_report": result["final_report"]
    }
```