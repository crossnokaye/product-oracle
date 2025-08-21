"""
Report Subgraph for Product Oracle v2
Generates comprehensive final reports using parallel execution with Send() API.
Optimized for detailed, consistent, and professionally formatted investigation reports.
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
    AgentInsightsOutput,
    RecommendationsOutput,
    IntroductionOutput,
)

# ========== Prompt Templates ==========

INSIGHTS_PROMPT_TEMPLATE = """You are an expert data analyst specializing in product investigation reports. 
Your task is to analyze the complete investigation data and generate comprehensive, categorized insights that directly answer the user's original query.

## INVESTIGATION CONTEXT:
**User Query**: {user_query}
**Objective**: {investigation_objective}
**Tasks Completed**: {completed_task_count}/{total_task_count}
**Agents Used**: {agents_used}

## INVESTIGATION TASKS AND FINDINGS:
{task_details}

## FULL INVESTIGATION CONVERSATION:
Review the complete message history below to extract ALL relevant findings, patterns, and insights.
Pay special attention to:
- Data points and metrics mentioned by agents
- Cross-references between different data sources
- Patterns, trends, and anomalies discovered
- Specific examples and evidence provided

{messages_context}

## CRITICAL: EXACT JSON SCHEMA REQUIREMENTS

Your response MUST be structured as a JSON object that exactly matches this AgentInsightsOutput schema:

```json
{{
  "insights_content": "string - Main insights in markdown format",
  "insights_by_category": {{"Category Name": ["insight1", "insight2"]}},
  "task_to_insight_mapping": {{1: "insight for task 1", 2: "insight for task 2"}},
  "cross_platform_patterns": ["pattern1", "pattern2", "pattern3"],
  "insights_by_agent": {{"hubspot": ["insight1", "insight2"], "slack": ["insight1"]}},
  "data_quality_score": 0.85,
  "total_findings_analyzed": 12,
  "insights_complete": true
}}
```

## FIELD-BY-FIELD INSTRUCTIONS:

### 1. insights_content (string - REQUIRED)
Create a comprehensive markdown report with sections:
- Executive Summary (2-3 sentences)
- Key Findings by Data Source
- Cross-Platform Analysis
- Investigation Journey Summary

**Format Example:**
```
# Investigation Insights Report

## Executive Summary
Investigation reveals critical dashboard performance issues affecting 73% of enterprise customers...

## Key Findings by Data Source

### HubSpot Analysis
- **Customer Impact**: 73% of support tickets cite performance issues
- **Segment Analysis**: Enterprise customers disproportionately affected...

### Slack Intelligence  
- **Internal Awareness**: 14 threads discussing performance
- **Root Cause**: Memory leak identified by engineering team...
```

### 2. insights_by_category (object - REQUIRED)
Group insights into meaningful themes. Each category should have 2-4 specific insights.

**Categories to consider**: "Customer Impact", "Technical Issues", "Process Gaps", "Usage Patterns", "Financial Impact", "Team Communication"

**Example:**
```json
{{
  "Customer Impact": [
    "73% of enterprise customers report dashboard slowness",
    "Average resolution time increased from 2.3 to 4.7 hours"
  ],
  "Technical Issues": [
    "Memory leak identified in dashboard component",
    "Performance degraded by 300% over past 2 weeks"
  ]
}}
```

### 3. task_to_insight_mapping (object - REQUIRED)
Map each task ID to its primary insight. Use integer keys.

**Example:**
```json
{{
  "1": "HubSpot analysis revealed 73% of tickets mention performance issues",
  "2": "Slack investigation found engineering team aware of memory leak",
  "3": "Pendo data confirms 23% decrease in dashboard engagement"
}}
```

### 4. cross_platform_patterns (array - REQUIRED)
Identify 3-5 patterns that span multiple data sources.

**Example:**
```json
[
  "Customer complaints (HubSpot) align with internal discussions (Slack)",
  "Usage metrics (Pendo) confirm customer-reported issues (HubSpot)",
  "Engineering timeline (Slack) not communicated to support (HubSpot gap)"
]
```

### 5. insights_by_agent (object - REQUIRED)
Organize key insights by data source. Use lowercase agent names.

**Example:**
```json
{{
  "hubspot": [
    "73% of tickets mention dashboard performance",
    "Enterprise customers most affected (82% of complaints)"
  ],
  "slack": [
    "14 threads discuss performance issues",
    "Engineering identified memory leak as root cause"
  ],
  "pendo": [
    "23% decrease in dashboard engagement",
    "Drop-off rate increased during peak performance issue period"
  ]
}}
```

### 6. data_quality_score (float - REQUIRED)
Rate data completeness and reliability from 0.0 to 1.0.
- 0.9-1.0: Excellent data, high confidence
- 0.7-0.89: Good data, minor gaps
- 0.5-0.69: Fair data, some limitations
- Below 0.5: Poor data, significant gaps

### 7. total_findings_analyzed (integer - REQUIRED)
Count distinct findings/insights across all data sources.

### 8. insights_complete (boolean - REQUIRED)
Set to true if analysis completed successfully, false if errors occurred.

## VALIDATION CHECKLIST:
- [ ] insights_content is comprehensive markdown (minimum 500 characters)
- [ ] insights_by_category has 3-6 categories with 2-4 insights each
- [ ] task_to_insight_mapping covers all completed tasks
- [ ] cross_platform_patterns has 3-5 meaningful correlations
- [ ] insights_by_agent covers all agents that provided data
- [ ] data_quality_score is between 0.0 and 1.0
- [ ] total_findings_analyzed matches actual findings count
- [ ] All required fields are present and correctly typed

## ERROR HANDLING:
If you cannot extract sufficient insights:
- Set insights_complete to false
- Set data_quality_score to 0.3 or lower
- Include explanation in insights_content
- Still populate all required fields with available data

Remember: Your output must be valid JSON that exactly matches the schema. Be specific with numbers, dates, and evidence from the investigation."""

RECOMMENDATIONS_PROMPT_TEMPLATE = """You are a strategic product advisor specializing in actionable recommendations based on investigation findings.
Your task is to synthesize all investigation insights into prioritized, actionable recommendations with clear next steps.

## INVESTIGATION CONTEXT:
**User Query**: {user_query}
**Objective**: {investigation_objective}
**Investigation Scope**: {investigation_scope}

## INVESTIGATION TASKS COMPLETED:
{task_summary}

## FULL INVESTIGATION FINDINGS:
Carefully review the complete investigation conversation to understand all discoveries, data points, and context.

{messages_context}

## REQUIRED OUTPUT STRUCTURE:

### 1. PRIORITIZED RECOMMENDATIONS
Create 5-7 specific, actionable recommendations based on the investigation findings.
For each recommendation provide:
- **Title**: Clear, action-oriented title
- **Priority**: High/Medium/Low based on impact and urgency
- **Effort**: Low/Medium/High implementation effort
- **Justification**: Which specific findings support this recommendation
- **Expected Impact**: Measurable outcome expected
- **Implementation Steps**: 2-3 concrete next steps

### 2. QUICK WINS
Identify 2-3 recommendations that can be implemented immediately with minimal effort but meaningful impact.
These should be:
- Implementable within 1-2 sprints
- Require minimal cross-team coordination
- Address immediate pain points discovered

### 3. STRATEGIC INITIATIVES
Identify 2-3 larger recommendations that require planning but offer transformational impact.
These should:
- Address root causes, not just symptoms
- Align with product strategy
- Require executive buy-in or resources

### 4. INVESTIGATION GAPS & FOLLOW-UP
- List any areas where data was insufficient or unavailable
- Suggest 3-5 follow-up questions for the Product Oracle to investigate
- Identify any risks or concerns that need monitoring

## EXAMPLE OUTPUT FORMAT:

## Strategic Recommendations

### Priority Recommendations

#### 1. Implement Dashboard Performance Hotfix (HIGH PRIORITY)
**Effort**: Low | **Timeline**: Immediate
**Justification**: 73% of support tickets cite performance issues; engineering has fix ready
**Expected Impact**: Reduce support tickets by 60%, improve enterprise customer satisfaction
**Next Steps**:
- Deploy engineering's memory leak fix by [date]
- Monitor performance metrics post-deployment
- Communicate fix to Customer Success team

#### 2. Establish Performance Monitoring Dashboard (MEDIUM PRIORITY)
**Effort**: Medium | **Timeline**: 2-3 weeks
**Justification**: Gap identified in proactive performance monitoring; issues discovered through customer complaints
**Expected Impact**: Reduce mean time to detection from days to minutes
**Next Steps**:
- Define key performance indicators with engineering
- Implement monitoring in Datadog/New Relic
- Set up alerts for threshold breaches

### Quick Wins
1. **Improve Internal Communication**: Create dedicated Slack channel for customer-impacting issues (1 day effort)
2. **Update Status Page**: Add dashboard performance metrics to public status page (2 days effort)

### Strategic Initiatives
1. **Dashboard Architecture Redesign**: Address fundamental scalability issues for long-term stability
2. **Customer Health Score System**: Implement predictive analytics to identify at-risk accounts

### Investigation Gaps & Next Steps

**Data Gaps Identified**:
- Limited visibility into individual user session performance
- No correlation data between performance and user churn

**Recommended Follow-up Questions**:
1. "What is the correlation between dashboard performance and user retention rates?"
2. "Which specific dashboard features are most impacted by performance issues?"
3. "How do our dashboard performance metrics compare to key competitors?"

Remember to:
- Base all recommendations on specific investigation findings
- Ensure recommendations are actionable and measurable
- Consider both immediate fixes and long-term solutions
- Include risk mitigation strategies where applicable"""

INTRODUCTION_PROMPT_TEMPLATE = """You are an executive communications specialist creating a compelling introduction and executive summary for a product investigation report.
Your audience is busy product managers and executives who need to quickly understand the key findings and their implications.

## INVESTIGATION CONTEXT:
**User Query**: {user_query}
**Investigation Objective**: {investigation_objective}
**Data Sources Analyzed**: {data_sources}
**Investigation Timeline**: {investigation_time}

## INVESTIGATION COMPLETION STATUS:
{task_completion_summary}

## KEY FINDINGS FROM INVESTIGATION:
Review the complete investigation to identify the most critical discoveries and their business impact.

{messages_context}

## REQUIRED OUTPUT STRUCTURE:

### 1. INVESTIGATION TITLE
Create a clear, descriptive title that:
- Captures the essence of the investigation
- Indicates the scope and focus area
- Is suitable for executive presentation
- Maximum 10-12 words

### 2. EXECUTIVE SUMMARY
Write a 2-3 sentence overview that:
- Directly answers the user's original question
- Highlights the most critical finding
- Indicates the business impact
- Can be understood without reading the full report

### 3. KEY TAKEAWAYS (3-5 BULLETS)
Provide 3-5 executive-level bullets that:
- Start with action verbs or impact statements
- Include specific metrics or data points
- Focus on business outcomes, not technical details
- Can stand alone as talking points

### 4. INVESTIGATION SCOPE STATEMENT
Briefly describe:
- What was investigated and why
- Which data sources provided insights
- Any limitations or caveats
- Overall confidence level in findings

### 5. KEY METRICS SNAPSHOT
Extract 3-5 most important metrics that executives should know:
- Use specific numbers, percentages, or trends
- Focus on business impact metrics
- Include comparison points where relevant

## EXAMPLE OUTPUT FORMAT:

# Dashboard Performance Investigation: Critical Issues Impacting Enterprise Customers

## Executive Summary
Investigation reveals that 73% of recent support tickets cite dashboard performance issues, primarily affecting enterprise customers who generate 65% of revenue. Engineering has identified a memory leak as the root cause with a fix ready for immediate deployment, which should reduce support volume by an estimated 60% within one week.

## Key Takeaways
• **Revenue at Risk**: 82% of performance complaints from enterprise tier, threatening $2.4M ARR
• **Root Cause Identified**: Memory leak in dashboard component causing 4x slower load times
• **Fix Ready**: Engineering hotfix available for immediate deployment
• **Support Impact**: 15% week-over-week increase in tickets, overwhelming support team
• **User Engagement Down**: 23% decrease in dashboard usage over past 2 weeks

## Investigation Overview
This investigation analyzed dashboard performance issues reported across multiple channels. Data was gathered from HubSpot (support tickets), Slack (internal discussions), Pendo (usage analytics), and Jira (bug tracking) to understand the scope, impact, and resolution path. All data represents the past 14 days unless otherwise noted. High confidence in findings due to consistent patterns across all data sources.

## Key Metrics
- **Support Ticket Volume**: +73% citing performance
- **Enterprise Customer Impact**: 82% of complaints
- **Revenue Exposure**: $2.4M ARR at risk
- **Time to Resolution**: 4.7 hours average (up from 2.3)
- **Fix Timeline**: Deployment ready within 24 hours

Remember to:
- Write for executives who have 30 seconds to understand the situation
- Lead with impact and urgency
- Use clear, jargon-free language
- Ensure numbers tell a compelling story
- Maintain professional, confident tone"""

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

# ========== Node Functions ==========

def dispatch_report_generation(state: OverallState) -> List[Send]:
    """
    Dispatch node that sends state to all three report generation nodes in parallel.
    This enables concurrent processing for ~3x performance improvement.
    """
    print("\n" + "="*60)
    print("DISPATCHING PARALLEL REPORT GENERATION")
    print("="*60)
    print(f"User Query: {state.get('user_query', 'N/A')}")
    print(f"Investigation Objective: {state.get('investigation_objective', 'N/A')}")
    
    metrics = calculate_investigation_metrics(state)
    print(f"Tasks Completed: {metrics['completed_tasks']}/{metrics['total_tasks']} ({metrics['completion_rate']})")
    print(f"Agents Used: {metrics['agents_used']}")
    print("="*60 + "\n")
    
    # Send the same state to all three nodes for parallel processing
    return [
        Send("generate_agent_insights", state),
        Send("generate_recommendations", state),
        Send("generate_intro", state)
    ]


def generate_agent_insights(state: OverallState, llm) -> Command[Literal["finalize_report"]]:
    """
    Generate comprehensive insights from the complete investigation.
    Uses full message history and task findings for maximum detail retention.
    """
    
    # Extract investigation context
    user_query = state.get('user_query', 'Investigation query not specified')
    investigation_objective = state.get('investigation_objective', '')
    investigation_tasks = state.get('investigation_tasks', [])
    messages = state.get('messages', [])
    
    # Calculate metrics
    metrics = calculate_investigation_metrics(state)
    
    # Format task details with findings
    task_details = extract_task_details(investigation_tasks)
    
    # Extract message context (respecting token limits)
    messages_context = extract_messages_context(messages)
    
    # Build prompt with template
    prompt_content = INSIGHTS_PROMPT_TEMPLATE.format(
        user_query=user_query,
        investigation_objective=investigation_objective,
        completed_task_count=metrics['completed_tasks'],
        total_task_count=metrics['total_tasks'],
        agents_used=metrics['agents_used'],
        task_details=task_details,
        messages_context=messages_context
    )
    
    # Generate insights using structured output
    try:
        insights_output = llm.with_structured_output(AgentInsightsOutput).invoke([
            {"role": "system", "content": "You are an expert data analyst creating investigation insights."},
            {"role": "user", "content": prompt_content}
        ])
        
        print(f"✅ Generated insights with {len(insights_output.insights_by_category)} categories")
        print(f"   Found {len(insights_output.cross_platform_patterns)} cross-platform patterns")
        print(f"   Data quality score: {insights_output.data_quality_score:.2f}")
        
    except Exception as e:
        print(f"❌ Error generating insights: {e}")
        # Fallback to simpler insights
        insights_output = AgentInsightsOutput(
            insights_content="Error generating detailed insights. Please review investigation messages directly.",
            data_quality_score=0.0
        )
    
    return Command(
        update={
            "messages": [AIMessage(content="Agent insights generated successfully.")],
            "agent_insights": insights_output.insights_content,
        },
        goto="finalize_report",
    )


def generate_recommendations(state: OverallState, llm) -> Command[Literal["finalize_report"]]:
    """
    Generate prioritized recommendations based on investigation findings.
    Focuses on actionable next steps with clear implementation guidance.
    """
    
    # Extract investigation context
    user_query = state.get('user_query', 'Investigation query not specified')
    investigation_objective = state.get('investigation_objective', '')
    investigation_tasks = state.get('investigation_tasks', [])
    messages = state.get('messages', [])
    selected_agents = state.get('selected_agents', [])
    
    # Create investigation scope summary
    investigation_scope = f"Analyzed data from {', '.join(selected_agents)} to investigate: {investigation_objective}"
    
    # Create task summary
    task_summary = extract_task_details(investigation_tasks)
    
    # Extract message context
    messages_context = extract_messages_context(messages)
    
    # Build prompt with template
    prompt_content = RECOMMENDATIONS_PROMPT_TEMPLATE.format(
        user_query=user_query,
        investigation_objective=investigation_objective,
        investigation_scope=investigation_scope,
        task_summary=task_summary,
        messages_context=messages_context
    )
    
    # Generate recommendations using structured output
    try:
        recommendations_output = llm.with_structured_output(RecommendationsOutput).invoke([
            {"role": "system", "content": "You are a strategic product advisor creating actionable recommendations."},
            {"role": "user", "content": prompt_content}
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
            "messages": [AIMessage(content="Recommendations generated successfully.")],
            "recommendations": recommendations_output.recommendations_content,
        },
        goto="finalize_report",
    )


def generate_intro(state: OverallState, llm) -> Command[Literal["finalize_report"]]:
    """
    Generate executive summary and introduction.
    Creates a compelling overview for PM and executive consumption.
    """
    
    # Extract investigation context  
    user_query = state.get('user_query', 'Investigation query not specified')
    investigation_objective = state.get('investigation_objective', '')
    investigation_tasks = state.get('investigation_tasks', [])
    messages = state.get('messages', [])
    selected_agents = state.get('selected_agents', [])
    
    # Calculate investigation timeline (simplified for now)
    investigation_time = "Investigation completed in current session"
    
    # Create data sources summary
    data_sources = ', '.join([agent.upper() for agent in selected_agents])
    
    # Create task completion summary
    metrics = calculate_investigation_metrics(state)
    task_completion_summary = f"{metrics['completed_tasks']} of {metrics['total_tasks']} investigation tasks completed ({metrics['completion_rate']})"
    
    # Extract message context (limited for intro)
    messages_context = extract_messages_context(messages, max_tokens=20000)
    
    # Build prompt with template
    prompt_content = INTRODUCTION_PROMPT_TEMPLATE.format(
        user_query=user_query,
        investigation_objective=investigation_objective,
        data_sources=data_sources,
        investigation_time=investigation_time,
        task_completion_summary=task_completion_summary,
        messages_context=messages_context
    )
    
    # Generate introduction using structured output
    try:
        intro_output = llm.with_structured_output(IntroductionOutput).invoke([
            {"role": "system", "content": "You are an executive communications specialist creating report introductions."},
            {"role": "user", "content": prompt_content}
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


def finalize_report(state: OverallState) -> dict:
    """
    Aggregate outputs from parallel generation nodes into cohesive final report.
    Waits for all three parallel nodes to complete before aggregating.
    """
    
    print("\n" + "="*60)
    print("FINALIZING INVESTIGATION REPORT")
    print("="*60)
    
    # Extract generated sections (populated by parallel nodes)
    intro = state.get("intro", "")
    agent_insights = state.get("agent_insights", "")
    recommendations = state.get("recommendations", "")
    
    # Extract investigation metadata
    investigation_tasks = state.get('investigation_tasks', [])
    selected_agents = state.get('selected_agents', [])
    user_query = state.get('user_query', '')
    investigation_objective = state.get('investigation_objective', '')
    
    # Generate investigation journey visualization
    task_journey_lines = ["## Investigation Journey", ""]
    
    if investigation_tasks:
        task_journey_lines.append(f"**Objective**: {investigation_objective}")
        task_journey_lines.append(f"**User Query**: {user_query}")
        task_journey_lines.append("")
        task_journey_lines.append("### Tasks Completed:")
        
        for task in sorted(investigation_tasks, key=lambda x: x.get('priority', 99)):
            status_icon = "✅" if task.get('completed', False) else "⬜"
            agent = task['agent'].upper()
            task_line = f"{status_icon} **Task {task['id']}** ({agent}): {task['description']}"
            
            if task.get('findings'):
                # Add truncated findings for transparency
                finding_preview = task['findings'][:150] + "..." if len(task['findings']) > 150 else task['findings']
                task_line += f"\n   - *Finding*: {finding_preview}"
            
            task_journey_lines.append(task_line)
    
    task_journey = "\n".join(task_journey_lines)
    
    # Calculate completion metrics
    metrics = calculate_investigation_metrics(state)
    
    # Calculate total token count for all messages
    messages = state.get('messages', [])
    write_messages_debug(messages)
    total_tokens = 0
    for msg in messages:
        if hasattr(msg, 'content'):
            total_tokens += count_tokens_approximately(str(msg.content))
    
    # Create structured report with professional formatting
    report_sections = [
        # Introduction section
        intro,
        "",
        "---",
        "",
        # Investigation journey for transparency
        task_journey,
        "",
        "---",
        "",
        # Main insights section
        "## Investigation Insights & Findings",
        "",
        agent_insights,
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
        f"- **Total Token Count**: {total_tokens:,}",
        f"- **Report Version**: 2.0 (Parallel Generation)",
        "",
        "---",
        "",
        "*This report was generated by Product Oracle v2 using parallel analysis of multiple business data sources.*",
        "*For questions or additional investigation requests, please submit a new query.*"
    ]
    
    # Join sections with proper spacing
    compiled_report = "\n".join(report_sections)
    
    print(f"Report sections compiled:")
    print(f"  - Introduction: {'✅' if intro else '❌'}")
    print(f"  - Insights: {'✅' if agent_insights else '❌'}")
    print(f"  - Recommendations: {'✅' if recommendations else '❌'}")
    print(f"  - Task Journey: {'✅' if investigation_tasks else '❌'}")
    print(f"Total report length: {len(compiled_report)} characters")
    print("="*60 + "\n")
    
    # Return final report
    return {
        "messages": [
            AIMessage(content="Final report compilation completed successfully with parallel generation.")
        ],
        "final_report": [compiled_report],
    }


# ========== Graph Construction ==========


def build_report_subgraph(llm=None, checkpointer=None):
    """
    Build the report subgraph with parallel processing using Send() API.
    
    This implementation uses parallel execution for 3x performance improvement:
    - Dispatch node sends to 3 generation nodes simultaneously
    - All generation nodes process in parallel
    - Finalize node waits for all to complete before aggregating
    
    Args:
        llm: Language model instance (optional, for testing)
        checkpointer: Checkpointer instance (optional, for persistence)
        
    Returns:
        StateGraph: Compiled report subgraph with parallel execution
    """
    
    # Initialize graph with OverallState schema (unified state)
    builder = StateGraph(OverallState)
    
    # Create wrapper functions that include llm parameter
    def generate_agent_insights_wrapper(state: OverallState) -> Command[Literal["finalize_report"]]:
        return generate_agent_insights(state, llm)
    
    def generate_recommendations_wrapper(state: OverallState) -> Command[Literal["finalize_report"]]:
        return generate_recommendations(state, llm)
    
    def generate_intro_wrapper(state: OverallState) -> Command[Literal["finalize_report"]]:
        return generate_intro(state, llm)
    
    # Create a dispatcher node that just passes state through but triggers parallel execution
    def dispatch_node(state: OverallState) -> dict:
        """Simple pass-through node that triggers parallel execution via conditional edges."""
        print("\n" + "="*60)
        print("DISPATCHING PARALLEL REPORT GENERATION")
        print("="*60)
        print(f"User Query: {state.get('user_query', 'N/A')}")
        print(f"Investigation Objective: {state.get('investigation_objective', 'N/A')}")
        
        metrics = calculate_investigation_metrics(state)
        print(f"Tasks Completed: {metrics['completed_tasks']}/{metrics['total_tasks']} ({metrics['completion_rate']})")
        print(f"Agents Used: {metrics['agents_used']}")
        print("="*60 + "\n")
        
        # Just return empty update, routing is handled by conditional edges
        return {}
    
    # Add dispatcher node
    builder.add_node("dispatch", dispatch_node)
    
    # Add parallel generation nodes
    builder.add_node("generate_agent_insights", generate_agent_insights_wrapper)
    builder.add_node("generate_recommendations", generate_recommendations_wrapper)
    builder.add_node("generate_intro", generate_intro_wrapper)
    
    # Add aggregation node
    builder.add_node("finalize_report", finalize_report)
    
    # Define edges for parallel execution flow
    builder.add_edge(START, "dispatch")
    
    # Use conditional edges to route to all three nodes in parallel
    def parallel_routing(state: OverallState):
        """Route to all three generation nodes for parallel execution."""
        # Return Send objects for parallel execution
        return [
            Send("generate_agent_insights", state),
            Send("generate_recommendations", state),
            Send("generate_intro", state)
        ]
    
    # Dispatch sends to all three nodes in parallel using conditional edges
    builder.add_conditional_edges(
        "dispatch",
        parallel_routing,
        ["generate_agent_insights", "generate_recommendations", "generate_intro"]
    )
    
    # All three parallel nodes converge at finalize_report
    # (Command pattern in each node already handles routing to finalize_report)
    
    # Final edge to end
    builder.add_edge("finalize_report", END)
    
    # Compile with checkpointer if provided
    if checkpointer:
        return builder.compile(checkpointer=checkpointer)
    else:
        return builder.compile()
