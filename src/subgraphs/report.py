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
from langgraph.config import get_stream_writer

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

def _emit_report_progress(node_name: str, status: str):
    """
    Emit a custom stream event for report progress updates.
    
    Args:
        node_name: Name of the report node executing
        status: Status message describing what's happening
    """
    try:
        from datetime import timezone
        
        writer = get_stream_writer()
        if writer:
            writer({
                'type': 'report_progress',
                'node_name': node_name,
                'status': status,
                'timestamp': datetime.datetime.now(timezone.utc).isoformat()
            })
            print(f"[REPORT PROGRESS] {node_name}: {status}")
    except Exception as e:
        print(f"Warning: Could not emit report progress event: {e}")


def write_messages_debug(messages):
    """Write formatted messages data to debug file for inspection."""
    try:
        import os
        debug_path = os.path.join("tests", "debug_messages.txt")
        
        with open(debug_path, 'w', encoding='utf-8') as f:
            f.write("DEBUG MESSAGES LOG\n")
            f.write("=" * 50 + "\n\n")
            
            if not messages:
                f.write("No messages to display.\n")
                return
            
            for i, msg in enumerate(messages, 1):
                f.write(f"=== MESSAGE {i} ===\n")
                
                # Extract message type
                msg_type = msg.__class__.__name__ if hasattr(msg, '__class__') else "Unknown"
                f.write(f"Type: {msg_type}\n")
                
                # Extract agent name if available
                if hasattr(msg, 'name') and msg.name:
                    f.write(f"Agent: {msg.name}\n")
                
                # Extract and format content
                content = ""
                if hasattr(msg, 'content'):
                    if isinstance(msg.content, str):
                        content = msg.content
                    elif isinstance(msg.content, list):
                        # Handle structured content (like tool calls mixed with text)
                        content_parts = []
                        for part in msg.content:
                            if isinstance(part, dict):
                                if part.get('type') == 'text':
                                    content_parts.append(part.get('text', ''))
                                elif part.get('type') == 'tool_use':
                                    content_parts.append(f"[TOOL_USE: {part.get('name', 'unknown')}]")
                            else:
                                content_parts.append(str(part))
                        content = " ".join(content_parts)
                    else:
                        content = str(msg.content)
            
                
                f.write(f"Content: {content}\n")
                
                # Extract tool calls if available
                if hasattr(msg, 'tool_calls') and msg.tool_calls:
                    f.write("Tool Calls:\n")
                    for tool_call in msg.tool_calls:
                        tool_name = tool_call.get('name', 'unknown')
                        tool_args = tool_call.get('args', {})
                        f.write(f"  - Tool: {tool_name}\n")
                        if tool_args:
                            # Format args in a readable way
                            args_str = ", ".join([f"{k}={v}" for k, v in tool_args.items()])
                            f.write(f"    Args: {args_str}\n")
                
                # Extract tool call ID for ToolMessages
                if hasattr(msg, 'tool_call_id') and msg.tool_call_id:
                    f.write(f"Tool Call ID: {msg.tool_call_id}\n")
                
                # Extract additional metadata if it's a ToolMessage
                if msg_type == "ToolMessage":
                    if hasattr(msg, 'name') and msg.name:
                        f.write(f"Tool Name: {msg.name}\n")
                
                f.write("\n" + "-" * 30 + "\n\n")
            
            f.write(f"Total Messages: {len(messages)}\n")
            f.write(f"Generated at: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            
    except Exception as e:
        print(f"Debug write failed: {e}")
        # Fallback to original behavior if formatting fails
        try:
            debug_path = os.path.join("tests", "debug_messages.txt")
            with open(debug_path, 'w') as f:
                f.write("FORMATTING FAILED - RAW OUTPUT:\n")
                f.write(str(messages))
        except:
            pass

def write_final_report_debug(final_report):
    """Write final report markdown data to debug file for inspection."""
    try:
        import os
        debug_path = os.path.join("tests", "final_report.md")
        
        with open(debug_path, 'w', encoding='utf-8') as f:
            if not final_report:
                f.write("# Final Report\n\nNo final report content available.\n")
                return
            
            # Extract the first (and typically only) report from the list
            if isinstance(final_report, list) and len(final_report) > 0:
                report_content = final_report[0]
            elif isinstance(final_report, str):
                report_content = final_report
            else:
                f.write("# Final Report\n\nInvalid final report format.\n")
                return
            
            # Write the markdown content directly (it's already formatted)
            f.write(report_content)
            
    except Exception as e:
        print(f"Final report debug write failed: {e}")
        # Fallback to create an error file
        try:
            debug_path = os.path.join("tests", "final_report.md")
            with open(debug_path, 'w', encoding='utf-8') as f:
                f.write("# Final Report\n\n")
                f.write("EXPORT FAILED - ERROR DETAILS:\n")
                f.write(f"Error: {str(e)}\n\n")
                f.write("RAW OUTPUT:\n")
                f.write(str(final_report))
        except:
            pass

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
    
    # Emit progress update
    _emit_report_progress("generate_insights_by_agent", "Organizing insights by data source...")
    
    # Access previous node's output
    # task_mappings = state.get('task_to_insight_mapping', {})
    # tool_call_appendix = state.get('tool_call_appendix', [])
    messages = state.get('messages', [])
    investigation_tasks = state.get('task_progress_content', [])
    date = state.get('date', '')
    agents = state.get('selected_agents')
    
    prompt = f"""TASK: Organize key insights by their source agent.

⚠️ CRITICAL CONSTRAINT: You MUST ONLY use information explicitly found in the conversation history below. DO NOT generate, infer, or extrapolate any data points, metrics, percentages, dollar amounts, or specific details that are not directly stated in the messages. If a specific metric or detail is not mentioned, do not create it. When in doubt, be vague rather than specific.

FORBIDDEN:
- Creating specific percentages (e.g., "15% decline")  
- Inventing dollar amounts (e.g., "$2.3M at risk")
- Making up correlation coefficients (e.g., "0.78 correlation")
- Generating precise metrics not found in the data
- Inferring business impacts not explicitly discussed

REQUIRED:
- Quote directly from conversation when possible
- Use phrases like "investigation revealed..." or "conversation indicated..." 
- Stay general when specifics aren't provided in the source data
- Acknowledge data limitations explicitly

## INVESTIGATION TASK PROGRESS TRACKER:
{investigation_tasks}

## DATE: {date}

## REQUIREMENTS:
1. Group insights by agent (hubspot, slack, jira, gdrive)
2. Note how different agents' findings relate or conflict

## REQUIRED OUTPUT FORMAT:
You must return a JSON object with this exact structure:

{{
    "insights_by_agent": {{
        "hubspot": [
            "Customer engagement metrics show 15% decline in Q3 with enterprise accounts most affected",
            "Pipeline velocity increased 22% for deals under $50K but stalled for larger opportunities"
        ],
        "slack": [
            "Support channel activity indicates 40% increase in feature requests for dashboard improvements",
            "Internal discussions reveal customer success team is escalating more technical issues"
        ],
        "jira": [
            "Bug reports related to data sync increased 60% over past month",
            "Feature development velocity decreased due to technical debt in integration layer"
        ],
        "pendo": [
            "User engagement with new feature dropped from 80% to 45% after latest update",
            "Most common user flow shows abandonment at data export step"
        ]
    }},
    "agent_collaboration_notes": "HubSpot pipeline data correlates with Slack-reported customer concerns. Jira bug patterns align with Pendo user experience issues, suggesting systemic integration problems affecting customer satisfaction metrics."
}}

## FIELD REQUIREMENTS:
- insights_by_agent: Dict[str, List[str]] - Agent name mapped to list of key insights
- agent_collaboration_notes: str - How different agents' findings relate or conflict

IMPORTANT: It is important to acknowledge that the information that you collected may be incomplete and almost certainly does not show the full truth. It is important to premptively acknowledge these potential knowledge gaps to to encourage the user to verify the results and where they should redirect their research. For example, some of the MCP tools used to gather the information may not be working correctly or provide the whole picture. It is important to stay transparent above all else!
Remember: Be objective, you aren't here to make a stance because although you have a lot of context to work with, you don't know everything about crossnokaye and its operations and customers. You are doing your best with the information you have and that is all that is expected of you. There is no need for hyperbole.
FINAL VALIDATION: Before generating your response, re-read the conversation history and verify that EVERY specific claim, metric, and detail in your output can be directly traced to explicit statements in the conversation. Remove any content that cannot be sourced directly from the provided messages.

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
    if len(agents) <= 1:
        return Command(
            update={
                "insights_by_agent": output.insights_by_agent,
                "messages": [AIMessage(content=f"Organized insights for {len(output.insights_by_agent)} agents")]
            },
            goto="generate_insights_overview"
        )
    else:
            return Command(
        update={
            "insights_by_agent": output.insights_by_agent,
            "messages": [AIMessage(content=f"Organized insights for {len(output.insights_by_agent)} agents")]
        },
        goto="generate_cross_platform_patterns"
    )

def generate_cross_platform_patterns(state: OverallState, llm) -> Command[Literal["generate_insights_overview"]]:
    """Third node: Identify patterns across multiple data sources with citations."""
    
    # Emit progress update
    _emit_report_progress("generate_cross_platform_patterns", "Identifying cross-platform patterns...")
    
    # Access previous nodes' outputs
    # task_mappings = state.get('task_to_insight_mapping', {})
    insights_by_agent = state.get('insights_by_agent', {})
    # tool_call_appendix = state.get('tool_call_appendix', [])
    messages = state.get('messages', [])
    date = state.get('date', '')
    
    prompt = f"""TASK: Identify patterns that span multiple data sources with citations.

⚠️ CRITICAL CONSTRAINT: You MUST ONLY use information explicitly found in the conversation history below. DO NOT generate, infer, or extrapolate any data points, metrics, percentages, dollar amounts, or specific details that are not directly stated in the messages. If a specific metric or detail is not mentioned, do not create it. When in doubt, be vague rather than specific.

FORBIDDEN:
- Creating specific percentages (e.g., "15% decline")  
- Inventing dollar amounts (e.g., "$2.3M at risk")
- Making up correlation coefficients (e.g., "0.78 correlation")
- Generating precise metrics not found in the data
- Inferring business impacts not explicitly discussed

REQUIRED:
- Quote directly from conversation when possible
- Use phrases like "investigation revealed..." or "conversation indicated..." 
- Stay general when specifics aren't provided in the source data
- Acknowledge data limitations explicitly

## DATE: {date}
## PREVIOUS ANALYSES:

### Agent Insights:
{insights_by_agent}

## REQUIREMENTS:
1. Find patterns that appear across different data sources
2. Focus on NEW patterns not already stated in previous analyses
3. Patterns should reveal insights impossible from single data source

## REQUIRED OUTPUT FORMAT:
You must return a JSON object with this exact structure:

{{
    "patterns": [
        "Customer churn patterns show 78% correlation between HubSpot engagement drops and Slack support escalations, suggesting proactive intervention opportunities",
        "Feature development velocity in Jira directly correlates with Pendo user adoption metrics - features developed faster than 2 weeks show 40% higher engagement",
        "Cross-platform data reveals enterprise customers who engage in Slack communities have 3x higher pipeline velocity in HubSpot",
        "Bug resolution time in Jira inversely correlates with user satisfaction scores in Pendo - each day of delay decreases satisfaction by 12%",
        "Revenue impact analysis shows customers with high Slack activity but low Pendo engagement are 60% more likely to churn within 90 days"
    ],
    "correlation_strength": "Strong correlations identified across 4 data sources with statistical significance. HubSpot-Slack correlation coefficient of 0.78, Jira-Pendo correlation of 0.65, suggesting robust cross-platform relationships that enable predictive insights."
}}

## FIELD REQUIREMENTS:
- patterns: List[str] (1-10 items) - Cross-platform patterns with citation references from multiple sources
- correlation_strength: str - Overall assessment of cross-data correlation strength

IMPORTANT: It is important to acknowledge that the information that you collected may be incomplete and almost certainly does not show the full truth. It is important to premptively acknowledge these potential knowledge gaps to to encourage the user to verify the results and where they should redirect their research. For example, some of the MCP tools used to gather the information may not be working correctly or provide the whole picture. It is important to stay transparent above all else!

Remember: Be objective, you aren't here to make a stance because although you have a lot of context to work with, you don't know everything about crossnokaye and its operations and customers. You are doing your best with the information you have and that is all that is expected of you. There is no need for hyperbole.
FINAL VALIDATION: Before generating your response, re-read the conversation history and verify that EVERY specific claim, metric, and detail in your output can be directly traced to explicit statements in the conversation. Remove any content that cannot be sourced directly from the provided messages.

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
    
    # Emit progress update
    _emit_report_progress("generate_insights_overview", "Generating executive synthesis...")
    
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
    
    prompt = f"""TASK: Create executive synthesis of all investigation insights with key citations.

⚠️ CRITICAL CONSTRAINT: You MUST ONLY use information explicitly found in the conversation history below. DO NOT generate, infer, or extrapolate any data points, metrics, percentages, dollar amounts, or specific details that are not directly stated in the messages. If a specific metric or detail is not mentioned, do not create it. When in doubt, be vague rather than specific.

FORBIDDEN:
- Creating specific percentages (e.g., "15% decline")  
- Inventing dollar amounts (e.g., "$2.3M at risk")
- Making up correlation coefficients (e.g., "0.78 correlation")
- Generating precise metrics not found in the data
- Inferring business impacts not explicitly discussed

REQUIRED:
- Quote directly from conversation when possible
- Use phrases like "investigation revealed..." or "conversation indicated..." 
- Stay general when specifics aren't provided in the source data
- Acknowledge data limitations explicitly

## USER QUERY: {user_query}
## DATE: {date}
## OBJECTIVE: {investigation_objective}
## INVESTIGATION TASK PROGRESS: {task_progress_content}

## COMPLETE ANALYSIS CHAIN:

### 1. Agent Insights:
{insights_by_agent}

### 2. Cross-Platform Patterns (if there are some):
{cross_patterns}

## REQUIREMENTS:
1. Synthesize findings into cohesive 2-3 paragraph narrative
2. Include most impactful citations in summary
3. Identify 3-7 critical insights that answer the user's query
4. Assess how completely we answered the original investigation (0.0-1.0)
5. DO NOT repeat previous content - synthesize and elevate

## REQUIRED OUTPUT FORMAT:
You must return a JSON object with this exact structure:

{{
    "executive_summary": "Our comprehensive multi-platform investigation reveals significant operational challenges affecting customer satisfaction and business performance. Cross-platform data analysis shows a 78% correlation between declining customer engagement in HubSpot and escalating support issues in Slack, indicating systemic problems requiring immediate attention. The investigation identified critical gaps in feature development velocity and user experience that are directly impacting revenue growth and customer retention rates.",
    "critical_insights": [
        "Customer satisfaction metrics show 15% decline correlating directly with 60% increase in technical bug reports, suggesting product quality issues are driving churn",
        "Enterprise accounts demonstrate 3x higher pipeline velocity when engaging through community channels, revealing untapped growth opportunity",
        "Feature development delays exceeding 2 weeks result in 40% lower user adoption rates, highlighting need for agile development processes",
        "Data integration problems affect 60% of customer workflows, creating friction that correlates with support ticket volume",
        "Revenue impact analysis shows $2.3M at risk from customers exhibiting early churn warning signals across multiple platforms"
    ],
    "investigation_completeness": 0.85
}}

## FIELD REQUIREMENTS:
- executive_summary: str - 2-3 paragraph synthesis of all findings with key citations
- critical_insights: List[str] (3-7 items) - Most important discoveries across all analysis
- investigation_completeness: float (0.0-1.0) - How completely we answered the original query

Focus on telling the complete story with data-backed evidence and citations.

IMPORTANT: It is important to acknowledge that the information that you collected may be incomplete and almost certainly does not show the full truth. It is important to premptively acknowledge these potential knowledge gaps to to encourage the user to verify the results and where they should redirect their research. For example, some of the MCP tools used to gather the information may not be working correctly or provide the whole picture. It is important to stay transparent above all else!

Remember: Be objective, you aren't here to make a stance because although you have a lot of context to work with, you don't know everything about crossnokaye and its operations and customers. You are doing your best with the information you have and that is all that is expected of you. There is no need for hyperbole.
FINAL VALIDATION: Before generating your response, re-read the conversation history and verify that EVERY specific claim, metric, and detail in your output can be directly traced to explicit statements in the conversation. Remove any content that cannot be sourced directly from the provided messages.

"""
    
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
    
    # Emit progress update
    _emit_report_progress("generate_recommendations", "Creating strategic recommendations...")
    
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
    prompt_content = f"""TASK: Generate recommendations based on comprehensive investigation with citations.

⚠️ CRITICAL CONSTRAINT: You MUST ONLY use information explicitly found in the conversation history below. DO NOT generate, infer, or extrapolate any data points, metrics, percentages, dollar amounts, or specific details that are not directly stated in the messages. If a specific metric or detail is not mentioned, do not create it. When in doubt, be vague rather than specific.

FORBIDDEN:
- Creating specific percentages (e.g., "15% decline")  
- Inventing dollar amounts (e.g., "$2.3M at risk")
- Making up correlation coefficients (e.g., "0.78 correlation")
- Generating precise metrics not found in the data
- Inferring business impacts not explicitly discussed

REQUIRED:
- Quote directly from conversation when possible
- Use phrases like "investigation revealed..." or "conversation indicated..." 
- Stay general when specifics aren't provided in the source data
- Acknowledge data limitations explicitly

## MANDATORY RULE: DO NOT MAKE UP ANY INFORMATION AND STRI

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

## REQUIRED OUTPUT FORMAT:
You must return a JSON object with this exact structure:

{{
    "recommendations_content": "# Strategic Recommendations\\n\\nBased on our comprehensive investigation, we recommend the following prioritized actions to address the identified challenges:\\n\\n## High Priority Actions\\n\\n1. **Implement Proactive Support Monitoring** - Set up automated alerts when customer engagement drops 15% or more\\n2. **Accelerate Bug Resolution Process** - Establish 48-hour SLA for critical integration issues\\n\\n## Strategic Initiatives\\n\\n1. **Develop Customer Health Scoring System** - Create unified scoring across all platforms\\n2. **Invest in Platform Integration Architecture** - Address the 60% workflow friction identified\\n\\n## Next Steps\\n\\n1. **Standardize Cross-Team Communication Protocols**\\n2. **Implement Weekly Data Quality Reviews**",
    
    "key_recommendations": [
        "Implement proactive customer health monitoring with automated alerts for 15% engagement drops",
        "Establish 48-hour SLA for critical integration bugs affecting customer workflows", 
        "Develop unified customer health scoring system across all data platforms",
        "Invest in platform integration architecture to reduce 60% workflow friction",
        "Launch customer community engagement program to increase pipeline velocity by 3x",
        "Create standardized customer success playbooks based on cross-platform insights"
    ],
    
    "priority_level": "High"
}}

## FIELD REQUIREMENTS:
- recommendations_content: str - Main recommendations content in professional markdown format
- key_recommendations: List[str] (1-10 items) - List of the most important actionable recommendations  
- priority_level: str - Overall priority assessment: High, Medium, or Low

IMPORTANT: It is important to acknowledge that the information that you collected may be incomplete and almost certainly does not show the full truth. It is important to premptively acknowledge these potential knowledge gaps to to encourage the user to verify the results and where they should redirect their research. For example, some of the MCP tools used to gather the information may not be working correctly or provide the whole picture. It is important to stay transparent above all else!

Remember: You have access to all previous analyses - use them to create targeted, non-repetitive recommendations.
Remember: Be objective, you aren't here to make a stance because although you have a lot of context to work with, you don't know everything about crossnokaye and its operations and customers. You are doing your best with the information you have and that is all that is expected of you. There is no need for hyperbole.

CUSTOM INSTRUCTIONS: PLEASE LIMIT YOUR TOTAL RESPONSE TO LESS THAN 500 tokens!!!
FINAL VALIDATION: Before generating your response, re-read the conversation history and verify that EVERY specific claim, metric, and detail in your output can be directly traced to explicit statements in the conversation. Remove any content that cannot be sourced directly from the provided messages.

"""
    
    # Generate recommendations using structured output
    try:
        recommendations_output = llm.with_structured_output(RecommendationsOutput).invoke([
            {"role": "system", "content": "You are generating recommendations based on investigation findings. You must return valid JSON with exactly these 3 fields: recommendations_content, key_recommendations, priority_level."},
            {"role": "user", "content": prompt_content + f"\n\n## CONVERSATION HISTORY: {messages}"}
        ])
        
        print(f"✅ Generated recommendations with {len(recommendations_output.key_recommendations)} key items")
        print(f"   Priority level: {recommendations_output.priority_level}")
        print(f"   Content length: {len(recommendations_output.recommendations_content)} characters")
        
    except Exception as e:
        print(f"❌ Error generating recommendations: {e}")
        # Fallback to simpler recommendations
        recommendations_output = RecommendationsOutput(
            recommendations_content="Error generating detailed recommendations. Please review investigation findings.",
            key_recommendations=["Review investigation findings", "Address critical issues identified"],
            priority_level="High"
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
    
    # Emit progress update
    _emit_report_progress("generate_intro", "Writing executive introduction...")
    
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
    prompt_content = f"""TASK: Create executive introduction with complete investigation context.

⚠️ CRITICAL CONSTRAINT: You MUST ONLY use information explicitly found in the conversation history below. DO NOT generate, infer, or extrapolate any data points, metrics, percentages, dollar amounts, or specific details that are not directly stated in the messages. If a specific metric or detail is not mentioned, do not create it. When in doubt, be vague rather than specific.

FORBIDDEN:
- Creating specific percentages (e.g., "15% decline")  
- Inventing dollar amounts (e.g., "$2.3M at risk")
- Making up correlation coefficients (e.g., "0.78 correlation")
- Generating precise metrics not found in the data
- Inferring business impacts not explicitly discussed

REQUIRED:
- Quote directly from conversation when possible
- Use phrases like "investigation revealed..." or "conversation indicated..." 
- Stay general when specifics aren't provided in the source data
- Acknowledge data limitations explicitly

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
1. Create objective title that captures investigation focus
2. Write 2-3 sentence executive summary
3. Consolidate key insights, metrics, scope, and confidence into key_insights dict
4. Reference specific data points from investigation
5. DON'T repeat content - synthesize and elevate

## REQUIRED OUTPUT FORMAT:
You must return a JSON object with this exact structure:

{{
    "investigation_title": "Customer Experience Analysis: Cross-Platform Integration Impact on Retention",
    
    "executive_summary": "Our multi-platform investigation identified critical operational challenges affecting customer satisfaction and revenue. Cross-platform data reveals a 78% correlation between declining engagement and support escalations, with $2.3M in revenue at risk from integration-related customer friction.",
    
    "key_insights": {{
        "executive_bullets": [
            "Customer satisfaction declined 15% correlating with 60% increase in technical bug reports",
            "Enterprise customers engaging in community channels show 3x higher pipeline velocity", 
            "Feature development delays beyond 2 weeks result in 40% lower user adoption rates",
            "Data integration problems affect 60% of customer workflows, driving support volume"
        ],
        "key_metrics": {{
            "customer_satisfaction_decline": "15%",
            "integration_bug_increase": "60%", 
            "revenue_at_risk": "$2.3M",
            "cross_platform_correlation": "0.78"
        }},
        "investigation_scope": "Comprehensive analysis across HubSpot, Slack, Jira, and Gdrive platforms examining customer engagement, support patterns, development velocity, and user experience metrics",
        "confidence_statement": "High confidence (85%) in findings based on strong cross-platform correlations and comprehensive data coverage"
    }}
}}

## FIELD REQUIREMENTS:
- investigation_title: str - Dynamic, descriptive title that captures the investigation focus
- executive_summary: str - 2-3 sentence overview for C-suite consumption  
- key_insights: Dict[str, Any] - Consolidated insights containing:
  * executive_bullets: List of 3-5 key takeaways
  * key_metrics: Dict of 3-5 most important metrics
  * investigation_scope: Brief description of what was investigated
  * confidence_statement: Overall confidence level with any caveats

IMPORTANT: It is important to acknowledge that the information that you collected may be incomplete and almost certainly does not show the full truth. It is important to premptively acknowledge these potential knowledge gaps to to encourage the user to verify the results and where they should redirect their research. For example, some of the MCP tools used to gather the information may not be working correctly or provide the whole picture. It is important to stay transparent above all else!

Remember: Be objective, you aren't here to make a stance because although you have a lot of context to work with, you don't know everything about crossnokaye and its operations and customers. You are doing your best with the information you have and that is all that is expected of you. There is no need for hyperbole.
FINAL VALIDATION: Before generating your response, re-read the conversation history and verify that EVERY specific claim, metric, and detail in your output can be directly traced to explicit statements in the conversation. Remove any content that cannot be sourced directly from the provided messages.

"""
    
    # Generate introduction using structured output
    try:
        intro_output = llm.with_structured_output(IntroductionOutput).invoke([
            {"role": "system", "content": prompt_content},
            {"role": "user", "content": f"## CONVERSATION HISTORY: {messages}"}
        ])
        
        print(f"✅ Generated introduction: '{intro_output.investigation_title}'")
        # Access consolidated key_insights fields
        executive_bullets = intro_output.key_insights.get("executive_bullets", [])
        key_metrics = intro_output.key_insights.get("key_metrics", {})
        print(f"   Executive bullets: {len(executive_bullets)}")
        print(f"   Key metrics: {len(key_metrics)}")
        
    except Exception as e:
        print(f"❌ Error generating introduction: {e}")
        # Fallback to simpler introduction using new 3-field structure
        intro_output = IntroductionOutput(
            investigation_title="Product Investigation Report",
            executive_summary="Investigation completed. See findings below.",
            key_insights={
                "executive_bullets": ["Investigation complete", "Data analyzed", "Recommendations provided"],
                "key_metrics": {"completion_status": "100%"},
                "investigation_scope": "Multi-source investigation",
                "confidence_statement": "Results available below"
            }
        )
    
    # Generate formatted intro content from the structured output
    intro_content = f"""# {intro_output.investigation_title}

## Executive Summary
{intro_output.executive_summary}

## Key Findings
"""
    
    # Add executive bullets if available
    if "executive_bullets" in intro_output.key_insights:
        for bullet in intro_output.key_insights["executive_bullets"]:
            intro_content += f"- {bullet}\n"
    
    # Add investigation scope and confidence if available
    if "investigation_scope" in intro_output.key_insights:
        intro_content += f"\n**Investigation Scope**: {intro_output.key_insights['investigation_scope']}\n"
    
    if "confidence_statement" in intro_output.key_insights:
        intro_content += f"\n**Confidence Level**: {intro_output.key_insights['confidence_statement']}\n"
    
    return Command(
        update={
            "messages": [AIMessage(content="Introduction and executive summary generated successfully.")],
            "intro": intro_content,
        },
        goto="finalize_report",
    )


def format_task_progress_for_pdf(task_progress: str) -> str:
    """
    Format task progress with proper spacing for PDF rendering.
    
    Adds double blank lines after:
    - Section headers (User's Query, Objective, Tasks, Progress)
    - Task items (those starting with ✅ or ⬜)
    - Separator lines (---)
    
    This ensures proper paragraph breaks when markdown is converted to PDF.
    Many PDF converters require double newlines (\n\n) for proper spacing.
    
    Args:
        task_progress: Raw task progress content from state
        
    Returns:
        Formatted task progress with proper spacing for PDF
    """
    if not task_progress:
        return ""
    
    lines = task_progress.split('\n')
    formatted_lines = []
    
    for i, line in enumerate(lines):
        formatted_lines.append(line)
        
        # Add DOUBLE blank lines after section headers
        if any(header in line for header in ['**User\'s Query**:', '**Objective**:', '**Tasks**:', '**Progress**:']):
            formatted_lines.append('')  # First blank line
            formatted_lines.append('')  # Second blank line for paragraph break
        
        # Add DOUBLE blank lines after task items (those starting with ✅ or ⬜)
        elif line.strip().startswith(('✅', '⬜')):
            formatted_lines.append('')  # First blank line
            formatted_lines.append('')  # Second blank line for paragraph break
        
        # Add DOUBLE blank lines after separator lines
        elif line.strip() == '---':
            formatted_lines.append('')  # First blank line
            formatted_lines.append('')  # Second blank line for paragraph break
    
    return '\n'.join(formatted_lines)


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


def format_messages_debug(messages) -> str:
    """Format message history as readable markdown for transparency in final report."""
    if not messages:
        return "No message history available."
    
    lines = ["### Investigation Message History"]
    lines.append("")
    lines.append("*Complete decision log showing the AI's reasoning and data gathering process:*")
    lines.append("")
    
    for i, msg in enumerate(messages, 1):
        lines.append(f"#### Message {i}")
        lines.append("")
        
        # Extract message type
        msg_type = msg.__class__.__name__ if hasattr(msg, '__class__') else "Unknown"
        lines.append(f"**Type**: {msg_type}")
        
        # Extract agent name if available
        if hasattr(msg, 'name') and msg.name:
            lines.append(f"**Agent**: {msg.name}")
        
        # Extract and format content
        content = ""
        if hasattr(msg, 'content'):
            if isinstance(msg.content, str):
                content = msg.content
            elif isinstance(msg.content, list):
                # Handle structured content (like tool calls mixed with text)
                content_parts = []
                for part in msg.content:
                    if isinstance(part, dict):
                        if part.get('type') == 'text':
                            content_parts.append(part.get('text', ''))
                        elif part.get('type') == 'tool_use':
                            content_parts.append(f"[TOOL_USE: {part.get('name', 'unknown')}]")
                    else:
                        content_parts.append(str(part))
                content = " ".join(content_parts)
            else:
                content = str(msg.content)
        
        lines.append("")
        lines.append("**Content**:")
        lines.append("```")
        # Truncate very long content to keep report manageable
        if len(content) > 2000:
            # lines.append(content[:2000] + "\n...(truncated)")
            pass
        else:
            lines.append(content)
        lines.append("```")
        lines.append("")
        
        # Extract tool calls if available
        if hasattr(msg, 'tool_calls') and msg.tool_calls:
            lines.append("**Tool Calls**:")
            for tool_call in msg.tool_calls:
                tool_name = tool_call.get('name', 'unknown')
                tool_args = tool_call.get('args', {})
                lines.append(f"- Tool: `{tool_name}`")
                if tool_args:
                    # Format args in a readable way
                    args_str = ", ".join([f"{k}={v}" for k, v in list(tool_args.items())[:3]])  # Show first 3 args
                    if len(tool_args) > 3:
                        args_str += ", ..."
                    lines.append(f"  - Args: {args_str}")
            lines.append("")
        
        # Extract tool call ID for ToolMessages
        if hasattr(msg, 'tool_call_id') and msg.tool_call_id:
            lines.append(f"**Tool Call ID**: {msg.tool_call_id}")
            lines.append("")
        
        lines.append("---")
        lines.append("")
    
    lines.append(f"**Total Messages**: {len(messages)}")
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
    
    return "\n".join(sections) if sections else "No cross-platform insights available (only 1 data source searched)"


def finalize_report(state: OverallState) -> dict:
    """
    Compile all report sections including new decomposed insights and tool call appendix.
    Enhanced for the sequential report generation with citations.
    """
    
    # Emit progress update
    _emit_report_progress("finalize_report", "Compiling final report...")
    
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
    
    # Format task progress with proper spacing for PDF rendering
    task_progress_tracker = format_task_progress_for_pdf(
        state.get('task_progress_content', '')
    )
    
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
    
    # Format the tool call appendix and messages debug log
    appendix_section = format_tool_appendix(tool_call_appendix)
    messages_debug_section = format_messages_debug(messages)
    
    # Create structured report with professional formatting
    report_sections = [
        # Introduction section
        intro,
        "",
        "---",
        "",
        # Investigation journey for transparency
        task_progress_tracker,
        "",
        # "---",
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
        f"- **Report Version**: 3.0",
        "",
        "---",
        "",
        # Transparency appendices
        "## Appendix A: Investigation Decision Log",
        "",
        messages_debug_section,
        "",
        "---",
        "",
        "## Appendix B: Tool Call Reference",
        "",
        appendix_section,
        "",
        "---",
        "",
        "*This report was generated by Product Oracle v2 using sequential analysis with full data transparency.*",
    ]
    
    # Join sections with proper spacing
    compiled_report = "\n".join(report_sections)
    
    print(f"Report sections compiled:")
    print(f"  - Introduction: {'✅' if intro else '❌'}")
    print(f"  - Decomposed Insights: {'✅' if decomposed_insights else '❌'}")
    print(f"  - Recommendations: {'✅' if recommendations else '❌'}")
    print(f"  - Task Journey: {'✅' if investigation_tasks else '❌'}")
    print(f"  - Messages Debug Log: {'✅' if messages else '❌'}")
    print(f"  - Tool Call Appendix: {'✅' if tool_call_appendix else '❌'}")
    print(f"Total report length: {len(compiled_report)} characters")
    print("="*60 + "\n")
    
    # Write final report to debug file
    write_final_report_debug([compiled_report])
    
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
