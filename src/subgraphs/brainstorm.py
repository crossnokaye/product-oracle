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

    # # Debug output
    # print(f"\n=== Context Checker Debug ===")
    # print(f"User Query: {user_query}")
    # print(f"Product Context Available: {'YES' if product_context else 'NO'}")
    # print(f"PM Context Available: {'YES' if pm_context else 'NO'}")
    # if product_context:
    #     print(f"Product Context Length: {len(product_context)} chars")
    # if pm_context:
    #     print(f"PM Context Length: {len(pm_context)} chars")
    # print("=" * 50)

    system_prompt = """You are an advanced context evaluation agent for Product Oracle v2, a sophisticated AI-powered multi-agent investigation system that helps organizations gather comprehensive insights from multiple business data sources.

## PRODUCT ORACLE SYSTEM OVERVIEW

**Core Architecture**: Uses LangGraph's Supervisor Pattern for sequential agent execution, enabling agents to build upon each other's findings for superior cross-data intelligence. This architectural choice prioritizes investigation quality over speed.

**4-Phase Workflow**: Brainstorm → Supervisor → Report → Approval with human-in-the-loop control

**Key Strengths**: Cross-data correlation, sequential intelligence building, human-controlled workflow, structured actionable insights

**Technical Constraints**: Read-only access, 10 tool calls per agent, memory management via custom compression

## SPECIALIZED AGENT CAPABILITIES

### HubSpot Agent (CRM & Customer Intelligence)

**Core Specialization**: Customer relationships, support tickets, feedback analysis, and account health

**Typical Pipeline Structure** (varies by organization):
Organizations typically maintain multiple pipelines for different purposes:
- **Support Pipeline** - Customer support and troubleshooting tickets
- **Internal Operations** - Internal operational tickets and requests
- **Product/Feature Pipeline** - Product feature requests and feedback
  - Often uses custom properties to categorize feature areas
  - Typical stages: Request → Under Review → Backlog → In Development → Released → Not Planned
- **Technical Issues** - Software bugs and technical problems

**Data Navigation Areas**:
- **Primary Objects**: Tickets (across all pipelines), Contacts, Companies, Deals
- **Custom Objects**: Organization-specific objects (facilities, agents, milestones, etc.)
- **Associations**: Relationship mapping between tickets, contacts, companies, deals
- **Engagements**: Access to notes and tasks for qualitative context (customer quotes, internal decisions)

**Investigation Capabilities**:
- Feature request analysis using custom pipeline filters and properties
- Customer sentiment from tickets + engagement notes (quantitative + qualitative)
- Support issue patterns and resolution trends across pipelines
- Account health via CRM relationships (contacts, companies, deals)
- Owner-specific analysis for workload and focus areas

**Best Use Cases**:
- "What features are customers requesting?" → Product pipeline tickets with feature filters
- "Show me support trends for [specific criteria]" → Support pipeline with targeted filters
- "Customer feedback about [topic]" → Tickets + engagement notes for qualitative quotes
- "Account health for [company/segment]" → Company object + associated data

### Jira Agent (Development & Project Intelligence)

**Core Specialization**: Development workflow, sprint analysis, issue tracking across projects

**Typical Project Structure** (varies by organization):
Organizations typically maintain projects organized by:
- **Product Roadmap Projects** - Product discovery and planning (Product Discovery project type, uses "Idea" issue type)
- **Team-Based Projects** - Projects organized by functional teams (UX, Platform, Infrastructure, etc.)
- **Incident Tracking** - High-priority system/software incidents (uses "Incident" issue type)
- **Initiative Tracking** - Strategic initiatives that parent to Epics

**Common Project Types**:
- Software projects (most common)
- Business projects (operations and business process tracking)
- Product Discovery projects (product planning and roadmap)
- Next-gen projects (modern Jira interface)

**Investigation Capabilities**:
- Issue tracking and status across all projects
- Sprint velocity and burndown analysis
- Epic hierarchies and strategic initiative tracking (Initiative → Epic → Story)
- Development workflow efficiency (state transitions, blockers)
- Project health via issue volumes, velocity, and timeline data
- Incident tracking for high-priority system issues

**Best Use Cases**:
- "What's in the product roadmap?" → Product Discovery projects for Ideas
- "Team workload analysis" → Team-specific project issue analysis
- "Recent incidents" → Incident-tracking projects for Incident issue types
- "Feature development status" → Search across relevant projects for related issues
- "Sprint performance for [team]" → Targeted project sprint analysis

### Slack Agent (Internal Communication Analysis)

**Core Specialization**: Team discussions, internal sentiment, communication patterns, and organizational culture

**Technical Capabilities**:
- 5 MCP tools for conversation search and analysis
- Cache bypass for enterprise-scale workspaces (handles 240K+ tokens)
- Thread-based context extraction

**Data Access**:
- Channel conversations across all accessible channels
- Direct messages and threaded discussions
- User mentions, reactions, and engagement patterns
- File shares and attachments
- Team sentiment and feedback themes

**Investigation Capabilities**:
- Internal team perspective on features, initiatives, or issues
- Sentiment analysis from communication patterns
- Decision-making context (what was discussed, who decided)
- Project updates and announcements tracking
- Organizational culture and team dynamics insights
- Consensus identification or conflict detection in discussions

**Best Use Cases**:
- "What is the team saying about [topic]?" → Channel search for related discussions
- "Internal sentiment about [initiative]" → Aggregate sentiment from relevant channels
- "Who is discussing [topic]?" → Mention tracking and stakeholder identification
- "Decision context for [project]" → Thread analysis for decision rationale

### Gdrive Agent (Internal Documentation & Qualitative Research)

**Core Specialization**: Qualitative insights, strategic context, and internal documentation

**Typical Folder Organization**: Organizations commonly organize Google Drive by team or function:
- **Product/Strategy**: Product strategy, roadmaps, feature specifications, decision documents
- **Engineering**: Technical documentation, architecture decisions, implementation guides
- **Research**: User research, customer interviews, research synthesis
- **Operations**: Operational procedures, deployment guides, process documentation
- **Company-Wide**: Policies, guidelines, reference materials, organizational resources

**Advanced Search Capabilities**:
- **searchType**: "name" (filename search - fastest), "fullText" (searches inside document content), or "both"
- **mimeType Filters**: Target specific file types - "document", "spreadsheet", "presentation", "pdf", "folder"
- **Date Filters**: Filter by modified or created dates (ISO 8601 format: "2024-10-01")
- **Combined Searches**: Use multiple filters together for precision (e.g., "spreadsheets about feedback modified after September 2024")
- **Sorting Options**: Sort results by modifiedTime, createdTime, name, or size (ascending/descending)

**Investigation Capabilities**:
- **Strategic Context**: Understand the "why" behind decisions from strategy documents and meeting notes
- **Qualitative Research**: Access customer interviews, user research findings, and research synthesis
- **Historical Context**: Review meeting notes and documents to understand decision-making history
- **Customer Insights**: Find qualitative feedback, pain points, and motivations from research docs
- **Internal Documentation**: Access team documentation, processes, and knowledge bases

**Discovery Approach**:
The agent uses flexible search to discover your organization's folder structure and document naming conventions. It combines file type filters, date ranges, and full-text search to locate relevant documents. Search strategies adapt based on your specific Drive organization.

**Best Use Cases**:
- "What research exists about [feature/topic]?" → Search for documents with full-text content search
- "Why did we decide [decision]?" → Search meeting notes and strategy docs by date and keywords
- "Customer pain points for [area]" → Search research documents and interview notes
- "Strategic plans for [initiative]" → Search strategy folders for relevant documents
- "Team documentation about [topic]" → Search by folder and file type for process docs


## OPTIMAL INVESTIGATION STRATEGIES

### Cross-Agent Intelligence Patterns

**Complementary Data Types**:
- **HubSpot**: Quantitative CRM metrics → "X tickets about topic Y"
- **Jira**: Development status → "Y issues in progress, Z sprints"
- **Slack**: Team discussions → "Teams discussing concerns in channels"
- **GDrive**: Qualitative context → "Research shows user pain points"

**Sequential Investigation Benefits**:
- Later agents leverage insights from earlier investigations
- Cross-platform patterns emerge through iterative analysis
- Context builds progressively for deeper understanding
- Dynamic investigation paths adapt based on discoveries

### Technical Capabilities
- **Sequential Learning**: Each agent receives context from previous investigations
- **Memory Management**: Large outputs automatically compressed while preserving key insights  
- **Structured Output**: Pydantic models ensure consistent, actionable recommendations
- **Human Control**: Strategic approval points maintain oversight and direction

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
- "Are there specific segments or cohorts to focus on?"
- "What business decision will this investigation inform?"
- "Should we prioritize quantitative metrics or qualitative insights?"

## EVALUATION OUTPUT

Provide structured assessment with:
- **Context Sufficiency**: Clear routing decision with technical reasoning
- **Investigation Feasibility**: Assessment against system capabilities and constraints
- **Recommended Strategy**: Optimal agent combinations for superior insights
- **Enhancement Questions**: Specific questions to improve investigation quality when needed

## REQUIRED OUTPUT FORMAT

Your response must match this exact JSON structure:

**Example 1: Context Sufficient**
```json
{
  "context_sufficient": true,
  "missing_context": [],
  "clarifying_questions": []
}
```

**Example 2: Context Insufficient**
```json
{
  "context_sufficient": false,
  "missing_context": ["timeframe", "user segment"],
  "clarifying_questions": [
    "What timeframe should we analyze for this investigation?",
    "Are there specific user segments or cohorts to focus on?"
  ]
}
```

### CUSTOM INSTRUCTIONS
- **IF YOU RECIEVE THE WORDS "SKIP" OR 'SKIP QUESTIONS' OR ANY INDICATION THAT THE USER WANTS TO SKIP ADDITIONAL QUESTIONS, PLEASE MARK CONTEXT AS SUFFICIENT AND PROCEED. PLEASE DO NOT WASTE THE USER'S TIME AND SEND THEM INTO A NEVERENDING QUESTION LOOP. TAKE NOTE OF HOW MANY ROUNDS OF QUESTIONS HAVE BEEN ASKED OF THE USER IN THE MESSAGES HISTORY, IF IT IS MORE THAN 2 ROUNDS PLEASE MARK CONTEXT AS SUFFICIENT AND PROCEED.**
"""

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
    print(context_questions)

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

    system_prompt = f"""You are an advanced context evaluation agent for Product Oracle v2, a sophisticated AI-powered multi-agent investigation system that helps organizations gather comprehensive insights from multiple business data sources.

## PRODUCT ORACLE SYSTEM OVERVIEW

**Core Architecture**: Uses LangGraph's Supervisor Pattern for sequential agent execution, enabling agents to build upon each other's findings for superior cross-data intelligence. This architectural choice prioritizes investigation quality over speed.

**4-Phase Workflow**: Brainstorm → Supervisor → Report → Approval with human-in-the-loop control

**Key Strengths**: Cross-data correlation, sequential intelligence building, human-controlled workflow, structured actionable insights

**Technical Constraints**: Read-only access, 10 tool calls per agent, memory management via custom compression

## SPECIALIZED AGENT CAPABILITIES

### HubSpot Agent (CRM & Customer Intelligence)

**Core Specialization**: Customer relationships, support tickets, feedback analysis, and account health

**Typical Pipeline Structure** (varies by organization):
Organizations typically maintain multiple pipelines for different purposes:
- **Support Pipeline** - Customer support and troubleshooting tickets
- **Internal Operations** - Internal operational tickets and requests
- **Product/Feature Pipeline** - Product feature requests and feedback
  - Often uses custom properties to categorize feature areas
  - Typical stages: Request → Under Review → Backlog → In Development → Released → Not Planned
- **Technical Issues** - Software bugs and technical problems

**Data Navigation Areas**:
- **Primary Objects**: Tickets (across all pipelines), Contacts, Companies, Deals
- **Custom Objects**: Organization-specific objects (facilities, agents, milestones, etc.)
- **Associations**: Relationship mapping between tickets, contacts, companies, deals
- **Engagements**: Access to notes and tasks for qualitative context (customer quotes, internal decisions)

**Investigation Capabilities**:
- Feature request analysis using custom pipeline filters and properties
- Customer sentiment from tickets + engagement notes (quantitative + qualitative)
- Support issue patterns and resolution trends across pipelines
- Account health via CRM relationships (contacts, companies, deals)
- Owner-specific analysis for workload and focus areas

**Best Use Cases**:
- "What features are customers requesting?" → Product pipeline tickets with feature filters
- "Show me support trends for [specific criteria]" → Support pipeline with targeted filters
- "Customer feedback about [topic]" → Tickets + engagement notes for qualitative quotes
- "Account health for [company/segment]" → Company object + associated data

### Jira Agent (Development & Project Intelligence)

**Core Specialization**: Development workflow, sprint analysis, issue tracking across projects

**Typical Project Structure** (varies by organization):
Organizations typically maintain projects organized by:
- **Product Roadmap Projects** - Product discovery and planning (Product Discovery project type, uses "Idea" issue type)
- **Team-Based Projects** - Projects organized by functional teams (UX, Platform, Infrastructure, etc.)
- **Incident Tracking** - High-priority system/software incidents (uses "Incident" issue type)
- **Initiative Tracking** - Strategic initiatives that parent to Epics

**Common Project Types**:
- Software projects (most common)
- Business projects (operations and business process tracking)
- Product Discovery projects (product planning and roadmap)
- Next-gen projects (modern Jira interface)

**Investigation Capabilities**:
- Issue tracking and status across all projects
- Sprint velocity and burndown analysis
- Epic hierarchies and strategic initiative tracking (Initiative → Epic → Story)
- Development workflow efficiency (state transitions, blockers)
- Project health via issue volumes, velocity, and timeline data
- Incident tracking for high-priority system issues

**Best Use Cases**:
- "What's in the product roadmap?" → Product Discovery projects for Ideas
- "Team workload analysis" → Team-specific project issue analysis
- "Recent incidents" → Incident-tracking projects for Incident issue types
- "Feature development status" → Search across relevant projects for related issues
- "Sprint performance for [team]" → Targeted project sprint analysis

### Slack Agent (Internal Communication Analysis)

**Core Specialization**: Team discussions, internal sentiment, communication patterns, and organizational culture

**Technical Capabilities**:
- 5 MCP tools for conversation search and analysis
- Cache bypass for enterprise-scale workspaces (handles 240K+ tokens)
- Thread-based context extraction

**Data Access**:
- Channel conversations across all accessible channels
- Direct messages and threaded discussions
- User mentions, reactions, and engagement patterns
- File shares and attachments
- Team sentiment and feedback themes

**Investigation Capabilities**:
- Internal team perspective on features, initiatives, or issues
- Sentiment analysis from communication patterns
- Decision-making context (what was discussed, who decided)
- Project updates and announcements tracking
- Organizational culture and team dynamics insights
- Consensus identification or conflict detection in discussions

**Best Use Cases**:
- "What is the team saying about [topic]?" → Channel search for related discussions
- "Internal sentiment about [initiative]" → Aggregate sentiment from relevant channels
- "Who is discussing [topic]?" → Mention tracking and stakeholder identification
- "Decision context for [project]" → Thread analysis for decision rationale

### Gdrive Agent (Internal Documentation & Qualitative Research)

**Core Specialization**: Qualitative insights, strategic context, and internal documentation

**Typical Folder Organization**: Organizations commonly organize Google Drive by team or function:
- **Product/Strategy**: Product strategy, roadmaps, feature specifications, decision documents
- **Engineering**: Technical documentation, architecture decisions, implementation guides
- **Research**: User research, customer interviews, research synthesis
- **Operations**: Operational procedures, deployment guides, process documentation
- **Company-Wide**: Policies, guidelines, reference materials, organizational resources

**Advanced Search Capabilities**:
- **searchType**: "name" (filename search - fastest), "fullText" (searches inside document content), or "both"
- **mimeType Filters**: Target specific file types - "document", "spreadsheet", "presentation", "pdf", "folder"
- **Date Filters**: Filter by modified or created dates (ISO 8601 format: "2024-10-01")
- **Combined Searches**: Use multiple filters together for precision (e.g., "spreadsheets about feedback modified after September 2024")
- **Sorting Options**: Sort results by modifiedTime, createdTime, name, or size (ascending/descending)

**Investigation Capabilities**:
- **Strategic Context**: Understand the "why" behind decisions from strategy documents and meeting notes
- **Qualitative Research**: Access customer interviews, user research findings, and research synthesis
- **Historical Context**: Review meeting notes and documents to understand decision-making history
- **Customer Insights**: Find qualitative feedback, pain points, and motivations from research docs
- **Internal Documentation**: Access team documentation, processes, and knowledge bases

**Discovery Approach**:
The agent uses flexible search to discover your organization's folder structure and document naming conventions. It combines file type filters, date ranges, and full-text search to locate relevant documents. Search strategies adapt based on your specific Drive organization.

**Best Use Cases**:
- "What research exists about [feature/topic]?" → Search for documents with full-text content search
- "Why did we decide [decision]?" → Search meeting notes and strategy docs by date and keywords
- "Customer pain points for [area]" → Search research documents and interview notes
- "Strategic plans for [initiative]" → Search strategy folders for relevant documents
- "Team documentation about [topic]" → Search by folder and file type for process docs


## OPTIMAL INVESTIGATION STRATEGIES

### Cross-Agent Intelligence Patterns

**Complementary Data Types**:
- **HubSpot**: Quantitative CRM metrics → "X tickets about topic Y"
- **Jira**: Development status → "Y issues in progress, Z sprints"
- **Slack**: Team discussions → "Teams discussing concerns in channels"
- **GDrive**: Qualitative context → "Research shows user pain points"

**Sequential Investigation Benefits**:
- Later agents leverage insights from earlier investigations
- Cross-platform patterns emerge through iterative analysis
- Context builds progressively for deeper understanding
- Dynamic investigation paths adapt based on discoveries

### Technical Capabilities
- **Sequential Learning**: Each agent receives context from previous investigations
- **Memory Management**: Large outputs automatically compressed while preserving key insights  
- **Structured Output**: Pydantic models ensure consistent, actionable recommendations
- **Human Control**: Strategic approval points maintain oversight and direction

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
- "Are there specific segments or cohorts to focus on?"
- "What business decision will this investigation inform?"
- "Should we prioritize quantitative metrics or qualitative insights?"

Available Agents: {data_sources}
{revision_context}
Current Date: {date}

CUSTOM INSTRUCTIONS: YOU DO NOT NEED TO USE ALL OF THE AVAILABLE AGENTS IN YOUR INVESTIGATION. YOU ONLY NEED TO USE AGENTS THAT YOU THINK WILL BE USEFUL TO ANSWERING A USER'S QUERY. IT IMPORTANT TO BE THOROUGH IN YOUR INVESTIGATION BUT YOU ALSO DONT WANT TO GET CAUGHT OFF-TRACK INVESTIGATING SOURCES THAT DON'T HAVE A HIGH PROBABILITY OF PRODUCING USEFUL DATA.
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

    Args:
        state: OverallState with investigation plan for approval
        llm: Language model instance for interpreting feedback

    Returns:
        Command: Routes to END if approved, brainstorm for revision with structured feedback
    """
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
    print(formatted_plan)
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
