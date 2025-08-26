"""
Report Subgraph for Product Oracle v2
Generates comprehensive final reports using sequential execution for context-aware generation.
Each node builds on previous outputs to create rich, citation-backed insights with full data transparency.
"""

from typing import Literal, List, Dict, Any
import datetime
from langchain_core.messages.utils import count_tokens_approximately

# LangGraph imports
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, Send

# LangChain imports
from langchain_core.messages import AIMessage

# State schemas - Using unified state
from src.state_schemas import (
    OverallState,  # Using unified state instead of ReportState
    # New report overhaul models
    TaskInsightMappingOutput,
    AgentSpecificInsightsOutput,
    CrossPlatformPatternsOutput,
    InsightsOverviewOutput,
    # Existing models  
    RecommendationsOutput,
    IntroductionOutput,
)
import json

# ========== Helper Functions ==========

def write_messages_debug(messages):
    """Write raw messages data to debug file for inspection."""
    try:
        import os
        debug_path = os.path.join("tests", "debug_messages.txt")
        with open(debug_path, 'w') as f:
            f.write(str(messages))
    except Exception as e:
        print(f"Debug write failed: {e}")

def extract_task_details(investigation_tasks: List[Dict[str, Any]]) -> str:
    """Format investigation tasks with their findings for context."""
    if not investigation_tasks:
        return "No structured tasks available."
    
    task_lines = []
    for task in sorted(investigation_tasks, key=lambda x: x.get('priority', 99)):
        status = "✅" if task.get('completed', False) else "⬜"
        task_line = f"{status} **Task {task['id']}** [{task['agent'].upper()}]: {task['description']}"
        if task.get('findings'):
            task_line += f"\n   → Finding: {task['findings'][:200]}..."
        task_lines.append(task_line)
    
    return "\n".join(task_lines)

def extract_messages_context(messages: List[Any], max_tokens: int = 50000) -> str:
    """Extract relevant content from messages while respecting token limits."""
    if not messages:
        return "No messages available."
    
    # Start from most recent and work backwards
    relevant_messages = []
    current_tokens = 0
    
    for msg in reversed(messages):
        if hasattr(msg, 'content'):
            msg_content = str(msg.content)
            msg_tokens = count_tokens_approximately(msg_content)
            
            if current_tokens + msg_tokens > max_tokens:
                break
                
            # Add message type prefix for context
            if hasattr(msg, '__class__'):
                msg_type = msg.__class__.__name__
                formatted_msg = f"[{msg_type}]: {msg_content}"
            else:
                formatted_msg = msg_content
                
            relevant_messages.append(formatted_msg)
            current_tokens += msg_tokens
    
    # Reverse to maintain chronological order
    relevant_messages.reverse()
    
    return "\n---\n".join(relevant_messages)

def calculate_investigation_metrics(state: OverallState) -> Dict[str, Any]:
    """Calculate key metrics from the investigation."""
    investigation_tasks = state.get('investigation_tasks', [])
    
    total_tasks = len(investigation_tasks)
    completed_tasks = sum(1 for t in investigation_tasks if t.get('completed', False))
    completion_rate = (completed_tasks / total_tasks * 100) if total_tasks > 0 else 0
    
    return {
        'total_tasks': total_tasks,
        'completed_tasks': completed_tasks,
        'completion_rate': f"{completion_rate:.0f}%",
        'agents_used': ', '.join(state.get('selected_agents', [])),
        'message_count': len(state.get('messages', []))
    }

# ========== New Sequential Report Nodes ==========

# def generate_task_to_insight_mapping(state: OverallState, llm) -> Command[Literal["generate_insights_by_agent"]]:
#     """First node: Map each task to its primary discovered insight with citations."""
    
#     investigation_tasks = state.get('investigation_tasks', [])
#     tool_call_appendix = state.get('tool_call_appendix', [])
#     messages = state.get('messages', [])
#     user_query = state.get('user_query', '')
    
#     # Build citation reference
#     citation_ref = "\n".join([
#         f"[{entry['citation_id']}]: {entry['tool_name']} by {entry['agent_name']}"
#         for entry in (tool_call_appendix or [])[:20]  # Show first 20 for reference
#     ])
    
#     prompt = f"""Map each investigation task to its primary discovered insight with citations.
    
# ## USER QUERY: {user_query}

# ## INVESTIGATION TASKS:
# {json.dumps(investigation_tasks, indent=2)}

# ## AVAILABLE CITATIONS:
# {citation_ref}
# Total of {len(tool_call_appendix or [])} tool calls available in appendix.

# ## TOOL CALL DATA (Appendix):
# Review the tool_call_appendix for specific data to cite. Each citation should follow format: [1-tool_name-agent_name]

# ## REQUIREMENTS:
# 1. For each task ID, identify the PRIMARY insight discovered
# 2. Include citation references like [1-hubspot_search_objects-hubspot] 
# 3. Note any tasks that weren't fully addressed
# 4. Extract unexpected findings not tied to specific tasks
# 5. Assess overall task completion

# ## CONVERSATION HISTORY:
# {messages}

# Remember: Include specific citations from the tool_call_appendix for data transparency."""
    
#     try:
#         output = llm.with_structured_output(TaskInsightMappingOutput).invoke([
#             {"role": "system", "content": "You are mapping investigation tasks to their discovered insights with citations."},
#             {"role": "user", "content": prompt}
#         ])
        
#         print(f"✅ Mapped {len(output.task_mappings)} tasks to insights")
#         print(f"   Unmapped findings: {len(output.unmapped_findings)}")
        
#     except Exception as e:
#         print(f"❌ Error in task mapping: {e}")
#         output = TaskInsightMappingOutput(
#             task_mappings={},
#             unmapped_findings=[],
#             completion_assessment="Error mapping tasks to insights"
#         )
    
#     return Command(
#         update={
#             "task_to_insight_mapping": output.task_mappings,
#             "messages": [AIMessage(content=f"Mapped {len(output.task_mappings)} tasks to insights with citations")]
#         },
#         goto="generate_insights_by_agent"
#     )

def generate_insights_by_agent(state: OverallState, llm) -> Command[Literal["generate_cross_platform_patterns"]]:
    """Second node: Organize insights by source agent with citations."""
    
    # Access previous node's output
    # task_mappings = state.get('task_to_insight_mapping', {})
    # tool_call_appendix = state.get('tool_call_appendix', [])
    messages = state.get('messages', [])
    investigation_tasks = state.get('task_progress_content', [])
    date = state.get('date', '')
    #This prompt needs to be revamped
    prompt = f"""Organize key insights by their source agent.

## INVESTIGATION TASK PROGRESS TRACKER:
{investigation_tasks}

## DATE: {date}

## REQUIREMENTS:
1. Group insights by agent (hubspot, slack, jira, pendo)
2. Note how different agents' findings relate or conflict

"""
    
    try:
        output = llm.with_structured_output(AgentSpecificInsightsOutput).invoke([
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"Conversation History: {messages}"}
        ])
        
        print(f"✅ Organized insights for {len(output.insights_by_agent)} agents")
        for agent, insights in output.insights_by_agent.items():
            print(f"   {agent}: {len(insights)} insights")
        
    except Exception as e:
        print(f"❌ Error organizing agent insights: {e}")
        output = AgentSpecificInsightsOutput(
            insights_by_agent={},
            data_quality_by_agent={},
            agent_collaboration_notes=""
        )
    
    return Command(
        update={
            "insights_by_agent": output.insights_by_agent,
            "messages": [AIMessage(content=f"Organized insights for {len(output.insights_by_agent)} agents")]
        },
        goto="generate_cross_platform_patterns"
    )

def generate_cross_platform_patterns(state: OverallState, llm) -> Command[Literal["generate_insights_overview"]]:
    """Third node: Identify patterns across multiple data sources with citations."""
    
    # Access previous nodes' outputs
    # task_mappings = state.get('task_to_insight_mapping', {})
    insights_by_agent = state.get('insights_by_agent', {})
    # tool_call_appendix = state.get('tool_call_appendix', [])
    messages = state.get('messages', [])
    date = state.get('date', '')
    
    prompt = f"""Identify patterns that span multiple data sources with citations.
## DATE: {date}
## PREVIOUS ANALYSES:

### Agent Insights:
{insights_by_agent}

## REQUIREMENTS:
1. Find patterns that appear across different data sources
2. Focus on NEW patterns not already stated in previous analyses
3. Patterns should reveal insights impossible from single data source
"""
    
    try:
        output = llm.with_structured_output(CrossPlatformPatternsOutput).invoke([
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"Previous Report Output (Please try to build off of previous insights rather than repeating them. The last thing we want is to be repetitive):{insights_by_agent}\n\nConversation History: {messages}"}
        ])
        
        print(f"✅ Identified {len(output.patterns)} cross-platform patterns")
        print(f"   Correlation strength: {output.correlation_strength}")
        
    except Exception as e:
        print(f"❌ Error identifying patterns: {e}")
        output = CrossPlatformPatternsOutput(
            patterns=["Unable to identify cross-platform patterns"],
            pattern_confidence={},
            correlation_strength="Error in analysis"
        )
    
    return Command(
        update={
            "cross_platform_patterns": output.patterns,
            "messages": [AIMessage(content=f"Identified {len(output.patterns)} cross-platform patterns with citations")]
        },
        goto="generate_insights_overview"
    )

def generate_insights_overview(state: OverallState, llm) -> Command[Literal["generate_recommendations"]]:
    """Fourth node: Synthesize all insights into executive overview with citations."""
    
    # Access ALL previous nodes' outputs
    # task_mappings = state.get('task_to_insight_mapping', {})
    insights_by_agent = state.get('insights_by_agent', {})
    cross_patterns = state.get('cross_platform_patterns', [])
    # tool_call_appendix = state.get('tool_call_appendix', [])
    user_query = state.get('user_query', '')
    investigation_objective = state.get('investigation_objective', '')
    task_progress_content = state.get('task_progress_content')
    messages = state.get('messages', [])
    date = state.get('date', '')
    
    prompt = f"""Create executive synthesis of all investigation insights with key citations.

## USER QUERY: {user_query}
## DATE: {date}
## OBJECTIVE: {investigation_objective}
## INVESTIGATION TASK PROGRESS: {task_progress_content}

## COMPLETE ANALYSIS CHAIN:

### 1. Agent Insights:
{insights_by_agent}

### 2. Cross-Platform Patterns:
{cross_patterns}

## REQUIREMENTS:
1. Synthesize findings into cohesive 2-3 paragraph narrative
2. Include most impactful citations in summary
3. Identify 3-7 critical insights that answer the user's query
4. Assess how completely we answered the original investigation (0.0-1.0)
5. DO NOT repeat previous content - synthesize and elevate

Focus on telling the complete story with data-backed evidence and citations."""
    
    try:
        output = llm.with_structured_output(InsightsOverviewOutput).invoke([
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"CONVERSATION HISTORY: {messages}"}
        ])
        
        print(f"✅ Generated executive overview")
        print(f"   Critical insights: {len(output.critical_insights)}")
        print(f"   Investigation completeness: {output.investigation_completeness:.0%}")
        
    except Exception as e:
        print(f"❌ Error generating overview: {e}")
        output = InsightsOverviewOutput(
            executive_summary="Error generating executive summary",
            critical_insights=["Investigation complete"],
            investigation_completeness=0.5
        )
    
    return Command(
        update={
            "insights_overview": output.executive_summary,
            "messages": [AIMessage(content="Generated executive insights overview with citations")]
        },
        goto="generate_recommendations"
    )

# ========== Enhanced Node Functions ==========

def generate_recommendations(state: OverallState, llm) -> Command[Literal["generate_intro"]]:
    """
    Generate prioritized recommendations based on investigation findings.
    Now enhanced to leverage all previous insight nodes with citations.
    """
    
    # Extract investigation context
    user_query = state.get('user_query', 'Investigation query not specified')
    investigation_objective = state.get('investigation_objective', '')
    investigation_tasks = state.get('investigation_tasks', [])
    messages = state.get('messages', [])
    selected_agents = state.get('selected_agents', [])
    
    # Access ALL previous insight nodes' outputs for context awareness
    # task_mappings = state.get('task_to_insight_mapping', {})
    insights_by_agent = state.get('insights_by_agent', {})
    cross_patterns = state.get('cross_platform_patterns', [])
    insights_overview = state.get('insights_overview', '')
    # tool_call_appendix = state.get('tool_call_appendix', [])
    task_progress_content = state.get('task_progress_content')
    date = state.get('date', '')
    
    # Create enhanced prompt with all context
    prompt_content = f"""Generate recommendations based on comprehensive investigation with citations.

## USER QUERY: {user_query}
## DATE: {date}
## OBJECTIVE: {investigation_objective}
## INVESTIGATION TASK PROGRESS: {task_progress_content}

## COMPLETE INSIGHT CHAIN (DO NOT REPEAT - BUILD UPON):
### Executive Overview:
{insights_overview}

### Agent Discoveries:
{insights_by_agent}

### Cross-Platform Patterns:
{cross_patterns}

## REQUIREMENTS:
1. Address specific findings.
2. DON'T repeat insights - transform them into actions
3. Include quick wins and strategic initiatives
4. Reference specific data points from tool calls
5. Base all recommendations on the insights discovered above as well as the conversation history.

## INVESTIGATION SCOPE:
Analyzed data from {', '.join(selected_agents)} to investigate: {investigation_objective}

Remember: You have access to all previous analyses - use them to create targeted, non-repetitive recommendations.


You must enforce the following strucuted output for your answer:

       # Core content
    recommendations_content: str = Field(
        description="Main recommendations content in professional markdown format"
    ) 
    # Structured recommendations
    recommendations: List[Dict[str, Any]] = Field(
        default=[],
        description="List of recommendations with priority, effort, and impact scores"
    )
    
    # Categorized by effort/impact
    quick_wins: List[str] = Field(
        default=[],
        description="Low effort, high impact recommendations that can be implemented immediately"
    )
    
    strategic_initiatives: List[str] = Field(
        default=[],
        description="High effort, high impact recommendations requiring planning and resources"
    )
    
    operational_improvements: List[str] = Field(
        default=[],
        description="Process and workflow optimizations"
    )
    
    # Gap analysis
    investigation_gaps: List[str] = Field(
        default=[],
        description="Areas requiring further investigation or data gathering"
    )
    
    follow_up_questions: List[str] = Field(
        default=[],
        description="Suggested questions for the Product Oracle to investigate next"
    )
    
    # Risk assessment
    risks_identified: List[str] = Field(
        default=[],
        description="Potential risks or concerns discovered during investigation"
    )
"""
    
    # Generate recommendations using structured output
    try:
        recommendations_output = llm.with_structured_output(RecommendationsOutput).invoke([
            {"role": "system", "content": prompt_content},
            {"role": "user", "content": f"## CONVERSATION HISTORY: {messages}"}
        ])
        
        print(f"✅ Generated {len(recommendations_output.recommendations)} recommendations")
        print(f"   Quick wins: {len(recommendations_output.quick_wins)}")
        print(f"   Strategic initiatives: {len(recommendations_output.strategic_initiatives)}")
        print(f"   Investigation gaps: {len(recommendations_output.investigation_gaps)}")
        
    except Exception as e:
        print(f"❌ Error generating recommendations: {e}")
        # Fallback to simpler recommendations
        recommendations_output = RecommendationsOutput(
            recommendations_content="Error generating detailed recommendations. Please review investigation findings."
        )
    
    return Command(
        update={
            "messages": [AIMessage(content="Recommendations generated successfully with citations.")],
            "recommendations": recommendations_output.recommendations_content,
        },
        goto="generate_intro",
    )


def generate_intro(state: OverallState, llm) -> Command[Literal["finalize_report"]]:
    """
    Generate executive summary and introduction.
    Now enhanced with complete context from all previous nodes.
    """
    
    # Extract investigation context  
    user_query = state.get('user_query', 'Investigation query not specified')
    investigation_objective = state.get('investigation_objective', '')
    investigation_tasks = state.get('investigation_tasks', [])
    messages = state.get('messages', [])
    selected_agents = state.get('selected_agents', [])
    
    # Access ALL generated content for comprehensive introduction
    task_mappings = state.get('task_to_insight_mapping', {})
    insights_by_agent = state.get('insights_by_agent', {})
    cross_patterns = state.get('cross_platform_patterns', [])
    insights_overview = state.get('insights_overview', '')
    recommendations_content = state.get('recommendations', '')
    # tool_call_appendix = state.get('tool_call_appendix', [])
    task_progress_content = state.get('task_progress_content')
    date = state.get('date', '')
    
    # Calculate metrics
    metrics = calculate_investigation_metrics(state)
    data_sources = ', '.join([agent.upper() for agent in selected_agents])
    
    # Build comprehensive prompt with full context
    prompt_content = f"""Create executive introduction with complete investigation context.

## USER QUERY: {user_query}
## DATE: {date}
## OBJECTIVE: {investigation_objective}
## INVESTIGATION TASK PROGRESS: {task_progress_content}
### Data Sources: {data_sources}

## COMPLETE INVESTIGATION RESULTS:
### Executive Synthesis:
{insights_overview}

### Agent Discoveries:
{insights_by_agent}

### Cross-Platform Patterns:
{cross_patterns}

### Data Sources: {data_sources}


## TOP RECOMMENDATIONS (for context):
{recommendations_content}

## REQUIREMENTS:
1. Create and objective title that captures investigation hook
2. Write 2-3 sentence executive summary
3. Extract 3-5 objective takeaways
4. Reference specific data points from investigation
5. DON'T repeat content - synthesize and elevate

Remember: Be objective, you aren't here to make a stance because although you have a lot of context to work with, you don't know everything about crossnokaye and its operations and customers. You are doing your best but don't do too much"""
    
    # Generate introduction using structured output
    try:
        intro_output = llm.with_structured_output(IntroductionOutput).invoke([
            {"role": "system", "content": prompt_content},
            {"role": "user", "content": f"## CONVERSATION HISTORY: {messages}"}
        ])
        
        print(f"✅ Generated introduction: '{intro_output.investigation_title}'")
        print(f"   Executive bullets: {len(intro_output.executive_bullets)}")
        print(f"   Key metrics: {len(intro_output.key_metrics)}")
        
    except Exception as e:
        print(f"❌ Error generating introduction: {e}")
        # Fallback to simpler introduction
        intro_output = IntroductionOutput(
            investigation_title="Product Investigation Report",
            executive_summary="Investigation completed. See findings below.",
            executive_bullets=["Investigation complete", "Data analyzed", "Recommendations provided"],
            investigation_scope="Multi-source investigation",
            confidence_statement="Results available below",
            intro_content="# Product Investigation Report\n\nInvestigation completed successfully."
        )
    
    return Command(
        update={
            "messages": [AIMessage(content="Introduction and executive summary generated successfully.")],
            "intro": intro_output.intro_content,
        },
        goto="finalize_report",
    )


def format_tool_appendix(appendix: List[Dict]) -> str:
    """Format tool calls as readable appendix with citations."""
    if not appendix:
        return "No tool calls recorded in appendix."
    
    lines = ["### Tool Call Reference"]
    lines.append("")
    lines.append("*Each citation below corresponds to a specific data retrieval from our investigation:*")
    lines.append("")
    
    for entry in appendix:
        lines.append(f"#### [{entry['citation_id']}]")
        lines.append(f"**Tool**: `{entry['tool_name']}`")
        lines.append(f"**Agent**: {entry['agent_name'].upper()}")
        lines.append(f"**Timestamp**: {entry.get('timestamp', 'N/A')}")
        lines.append("")
        
        # Show input parameters (complete)
        input_params = entry.get('input_params', {})
        if input_params:
            lines.append("**Query Parameters**:")
            lines.append("```json")
            input_json = json.dumps(input_params, indent=2)
            lines.append(input_json)
            lines.append("```")
            lines.append("")
        
        # Show output data (complete)
        output_data = entry.get('output_data', 'No output data')
        if isinstance(output_data, str):
            output_content = output_data
        else:
            output_content = json.dumps(output_data, indent=2) if output_data else "No data"
            
        lines.append("**Retrieved Data**:")
        lines.append("```")
        lines.append(output_content)
        lines.append("```")
        lines.append("")
        lines.append("---")
        lines.append("")
    
    return "\n".join(lines)


def format_decomposed_insights(state: OverallState) -> str:
    """Format the new decomposed insights sections."""
    sections = []
    
    # Executive Overview
    insights_overview = state.get('insights_overview', '')
    if insights_overview:
        sections.append("### Executive Overview")
        sections.append("")
        sections.append(insights_overview)
        sections.append("")
    
    # Insights by Data Source
    insights_by_agent = state.get('insights_by_agent', {})
    if insights_by_agent:
        sections.append("### Insights by Data Source")
        sections.append("")
        for agent, insights_list in insights_by_agent.items():
            sections.append(f"#### {agent.upper()}")
            for insight in insights_list:
                sections.append(f"- {insight}")
            sections.append("")
    
    # Cross-Platform Patterns
    cross_patterns = state.get('cross_platform_patterns', [])
    if cross_patterns:
        sections.append("### Cross-Platform Patterns")
        sections.append("")
        sections.append("*Insights that span multiple data sources:*")
        sections.append("")
        for i, pattern in enumerate(cross_patterns, 1):
            sections.append(f"{i}. {pattern}")
        sections.append("")
    
    return "\n".join(sections) if sections else "No detailed insights available."


def finalize_report(state: OverallState) -> dict:
    """
    Compile all report sections including new decomposed insights and tool call appendix.
    Enhanced for the sequential report generation with citations.
    """
    
    print("\n" + "="*60)
    print("FINALIZING INVESTIGATION REPORT WITH APPENDIX")
    print("="*60)
    
    # Extract all generated sections
    intro = state.get("intro", "")
    recommendations = state.get("recommendations", "")
    
    # Get new decomposed insights
    decomposed_insights = format_decomposed_insights(state)
    
    # Extract investigation metadata
    investigation_tasks = state.get('investigation_tasks', [])
    selected_agents = state.get('selected_agents', [])
    user_query = state.get('user_query', '')
    investigation_objective = state.get('investigation_objective', '')
    tool_call_appendix = state.get('tool_call_appendix', [])
    date = state.get('date', '')
    task_progress_tracker = state.get('task_progress_content', [])
    
    # Generate investigation journey visualization
    # task_journey_lines = ["## Investigation Journey", ""]
    
    # # if investigation_tasks:
    # #     task_journey_lines.append(f"**Objective**: {investigation_objective}")
    # #     task_journey_lines.append(f"**User Query**: {user_query}")
    # #     task_journey_lines.append("")
    # #     task_journey_lines.append("### Tasks Completed:")
        
    # #     for task in sorted(investigation_tasks, key=lambda x: x.get('priority', 99)):
    # #         status_icon = "✅" if task.get('completed', False) else "⬜"
    # #         agent = task['agent'].upper()
    # #         task_line = f"{status_icon} **Task {task['id']}** ({agent}): {task['description']}"
            
    # #         if task.get('findings'):
    # #             # Add truncated findings for transparency
    # #             finding_preview = task['findings'][:150] + "..." if len(task['findings']) > 150 else task['findings']
    # #             task_line += f"\n   - *Finding*: {finding_preview}"
            
    # #         task_journey_lines.append(task_line)
    
    # # task_journey = "\n".join(task_journey_lines)
    # task_journey = "\n".join(task_progress_tracker)
    
    # Calculate completion metrics
    metrics = calculate_investigation_metrics(state) #may be redundant
    
    # Calculate total token count for all messages
    messages = state.get('messages', [])
    write_messages_debug(messages)
    total_tokens = 0
    for msg in messages:
        if hasattr(msg, 'content'):
            total_tokens += count_tokens_approximately(str(msg.content))
    
    # Format the tool call appendix
    appendix_section = format_tool_appendix(tool_call_appendix)
    
    # Create structured report with professional formatting
    report_sections = [
        # Introduction section
        intro,
        "",
        "---",
        "",
        # Investigation journey for transparency
        # task_journey,
        "",
        "---",
        "",
        # Main insights section with new decomposed structure
        "## Investigation Insights & Findings",
        "",
        decomposed_insights,
        "",
        "---",
        "",
        # Recommendations section
        "## Strategic Recommendations & Next Steps",
        "",
        recommendations,
        "",
        "---",
        "",
        # Data Appendix
        "## Data Appendix",
        "",
        "*All citations in this report reference the following tool calls:*",
        "",
        appendix_section,
        "",
        "---",
        "",
        # Metadata footer
        "## Report Metadata",
        "",
        f"- **Generated**: {datetime.datetime.now().strftime('%Y-%m-%d at %H:%M:%S')}",
        f"- **Investigation Query**: {user_query}",
        f"- **Data Sources**: {', '.join([a.upper() for a in selected_agents])}",
        f"- **Tasks Completed**: {metrics['completed_tasks']}/{metrics['total_tasks']} ({metrics['completion_rate']})",
        f"- **Messages Analyzed**: {metrics['message_count']}",
        f"- **Tool Calls Made**: {len(tool_call_appendix)}",
        f"- **Total Token Count**: {total_tokens:,}",
        f"- **Report Version**: 3.0 (Sequential Generation with Citations)",
        "",
        "---",
        "",
        "*This report was generated by Product Oracle v2 using sequential analysis with full data transparency.*",
        "*Each insight is backed by verifiable data sources listed in the appendix above.*"
    ]
    
    # Join sections with proper spacing
    compiled_report = "\n".join(report_sections)
    
    print(f"Report sections compiled:")
    print(f"  - Introduction: {'✅' if intro else '❌'}")
    print(f"  - Decomposed Insights: {'✅' if decomposed_insights else '❌'}")
    print(f"  - Recommendations: {'✅' if recommendations else '❌'}")
    print(f"  - Task Journey: {'✅' if investigation_tasks else '❌'}")
    print(f"  - Data Appendix: {'✅' if tool_call_appendix else '❌'}")
    print(f"  - Citations Available: {len(tool_call_appendix)}")
    print(f"Total report length: {len(compiled_report)} characters")
    print("="*60 + "\n")
    
    # Return final report
    return {
        "messages": [
            AIMessage(content="Final report compiled with decomposed insights and full data appendix.")
        ],
        "final_report": [compiled_report],
    }


# ========== Graph Construction ==========


def build_report_subgraph(llm=None, checkpointer=None):
    """
    Build the report subgraph with SEQUENTIAL processing for context-aware generation.
    
    This implementation uses sequential execution where each node builds on previous outputs:
    - task_to_insight_mapping: Maps tasks to discoveries with citations
    - insights_by_agent: Organizes insights by data source
    - cross_platform_patterns: Identifies multi-source patterns
    - insights_overview: Synthesizes executive summary
    - recommendations: Creates actionable next steps
    - intro: Generates executive introduction
    - finalize: Compiles report with appendix
    
    Args:
        llm: Language model instance (optional, for testing)
        checkpointer: Checkpointer instance (optional, for persistence)
        
    Returns:
        StateGraph: Compiled report subgraph with sequential execution
    """
    
    # Initialize graph with OverallState schema (unified state)
    builder = StateGraph(OverallState)
    
    # Create wrapper functions that include llm parameter for new sequential nodes
    # def generate_task_to_insight_mapping_wrapper(state: OverallState) -> Command[Literal["generate_insights_by_agent"]]:
    #     return generate_task_to_insight_mapping(state, llm)
    
    def generate_insights_by_agent_wrapper(state: OverallState) -> Command[Literal["generate_cross_platform_patterns"]]:
        return generate_insights_by_agent(state, llm)
    
    def generate_cross_platform_patterns_wrapper(state: OverallState) -> Command[Literal["generate_insights_overview"]]:
        return generate_cross_platform_patterns(state, llm)
    
    def generate_insights_overview_wrapper(state: OverallState) -> Command[Literal["generate_recommendations"]]:
        return generate_insights_overview(state, llm)
    
    def generate_recommendations_wrapper(state: OverallState) -> Command[Literal["generate_intro"]]:
        return generate_recommendations(state, llm)
    
    def generate_intro_wrapper(state: OverallState) -> Command[Literal["finalize_report"]]:
        return generate_intro(state, llm)
    
    # Add nodes in sequential order
    # builder.add_node("generate_task_to_insight_mapping", generate_task_to_insight_mapping_wrapper) #disabled
    builder.add_node("generate_insights_by_agent", generate_insights_by_agent_wrapper)
    builder.add_node("generate_cross_platform_patterns", generate_cross_platform_patterns_wrapper)
    builder.add_node("generate_insights_overview", generate_insights_overview_wrapper)
    builder.add_node("generate_recommendations", generate_recommendations_wrapper)
    builder.add_node("generate_intro", generate_intro_wrapper)
    builder.add_node("finalize_report", finalize_report)
    
    # Define sequential flow - start with task mapping
    # builder.add_edge(START, "generate_task_to_insight_mapping") # Disabled
    builder.add_edge(START, "generate_insights_by_agent")
    # Command routing handles the flow between nodes (defined in each node's return)
    # Final edge from finalize to end
    builder.add_edge("finalize_report", END)
    
    print("✅ Report subgraph configured for SEQUENTIAL execution")
    print("   Flow: task_mapping → agent_insights → patterns → overview → recommendations → intro → finalize")
    
    # Compile with checkpointer if provided
    if checkpointer:
        return builder.compile(checkpointer=checkpointer)
    else:
        return builder.compile()
