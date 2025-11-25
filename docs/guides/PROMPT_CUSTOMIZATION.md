# Prompt Customization Guide

This guide explains how to customize Product Oracle's LLM prompts to match your organization's data structure, terminology, and priorities.

## Overview

Product Oracle uses three main prompt files that control how the system plans, executes, and reports investigations. Customizing these prompts allows you to:

- Match your organization's specific data structures (HubSpot pipelines, Jira projects, etc.)
- Use your company's terminology and naming conventions
- Adjust investigation priorities and strategies
- Tailor report format and tone to your audience

## Key Prompt Locations

| File | Purpose | Primary Customization Areas |
|------|---------|----------------------------|
| `src/subgraphs/brainstorm.py` | Investigation planning | Agent capability descriptions, data source expertise |
| `src/subgraphs/supervisor.py` | Agent orchestration | Agent selection strategy, decision-making guidelines |
| `src/subgraphs/report.py` | Report generation | Report structure, formatting, tone |

## Brainstorm.py Customizations

**Location:** `src/subgraphs/brainstorm.py` → `context_checker()` function → `system_prompt` variable

### What to Customize

**1. Agent Capability Descriptions**

The brainstorm phase teaches the LLM about each agent's capabilities. You can customize the descriptions to match your actual data structure.

**Example: HubSpot Agent - Add Specific Pipeline Information**

```python
### HubSpot Agent (CRM & Customer Intelligence)

**Data Organization**: HubSpot organizes data into standard and custom objects that vary by organization:
- **Standard Objects**: Tickets, Contacts, Companies, Deals
- **Custom Objects**: May include product-specific entities (varies by organization)
- **Ticket Pipelines**: Organizations typically have multiple pipelines for different workflows (support, product requests, technical issues, etc.)

# CUSTOMIZE THIS SECTION WITH YOUR ACTUAL PIPELINES:
**Your Organization's Pipelines:**
- **Support Pipeline** - Customer support tickets and troubleshooting
- **Feature Requests Pipeline** - Product enhancement requests from customers
- **Bug Reports Pipeline** - Technical issues and software defects
- **Onboarding Pipeline** - New customer setup and training tickets
```

**Example: Jira Agent - Add Your Project Structure**

```python
### Jira Agent (Development & Project Intelligence)

**Data Organization**: Jira organizes work into projects with various types and configurations:

# CUSTOMIZE THIS SECTION WITH YOUR ACTUAL PROJECTS:
**Your Key Projects:**
- **PROD (Product)** - Product team work and feature development
- **ENG (Engineering)** - Core engineering tasks and technical debt
- **BUG (Bug Tracking)** - Bug reports and fixes
- **OPS (Operations)** - Operational tasks and maintenance
```

**2. Example Queries**

Update the example queries to match common questions in your organization:

```python
**Best Use Cases**:
- "What are customers saying about [your-product-name]?" → Search tickets and notes for feedback
- "Show me support trends for [your-timeframe]" → Analyze ticket patterns with filters
- "Feature requests from [your-customer-segment]" → Search and categorize product-related tickets
```

### What NOT to Change

❌ **DO NOT modify:**
- The `ContextEvaluation` structured output schema
- The `InvestigationPlan` structured output schema  
- The routing logic (goto commands)
- The function signatures

## Supervisor.py Customizations

**Location:** `src/subgraphs/supervisor.py` → `get_supervisor_prompt()` function → `base_prompt` variable

### What to Customize

**1. Agent Selection Strategy**

Adjust how the supervisor prioritizes agents based on your org's needs:

```python
## AGENT SELECTION STRATEGY:
When selecting the next agent, consider:
- **hubspot**: Best for [customize based on your HubSpot usage]
- **slack**: Best for [customize based on your Slack usage patterns]
- **jira**: Best for [customize based on your Jira structure]
- **gdrive**: Best for [customize based on your Drive organization]

# Example customization:
- **hubspot**: Best for customer support metrics, product feedback, account health
- **slack**: Best for team alignment, decision context, project updates
- **jira**: Best for sprint progress, bug tracking, feature status
- **gdrive**: Best for strategic documents, user research, meeting notes
```

**2. Investigation Guidelines**

Add custom instructions for your organization:

```python
## CUSTOM INSTRUCTIONS: 
- [Add your organization-specific investigation priorities]
- [Add any domain-specific considerations]
- [Add constraints or focus areas]

# Example:
- Prioritize customer-impacting issues over internal improvements
- Always check for related security implications in Jira
- Include competitive analysis when available from Drive documents
```

**3. Objectivity Reminders**

Customize the tone and disclaimer to match your organizational culture:

```python
Remember: Be objective, you aren't here to make a stance because although you have a lot of context to work with, you don't know everything about the organization and its operations and customers.

# Could become:
Remember: Provide data-driven insights. While you have access to significant context, defer to domain experts for final decisions on complex matters.
```

### What NOT to Change

❌ **DO NOT modify:**
- The `SupervisorDecision` structured output requirements
- The task progress tracking logic
- The pre_model_hook or post_model_hook functions
- The routing structure

## Report.py Customizations

**Location:** `src/subgraphs/report.py` → `generate_report()` function → `system_instructions` variable

### What to Customize

**1. Report Structure Requirements**

Adjust what sections are mandatory vs optional:

```python
### MANDATORY SECTIONS:
1. **Title**
2. **Executive Summary** - [customize length/focus]
3. **Investigation Report (main content)** - [customize depth/style]
4. **Recommendations** - [customize format]

# Example customization for executive leadership:
2. **Executive Summary**
   - 3-sentence TLDR for C-suite consumption
   - Focus on business impact and recommended actions
   - Avoid technical jargon
```

**2. Markdown Style Guide**

Customize formatting to match your organization's documentation standards:

```python
**Headers:**
- Use `#` for main title
- Use `##` for major sections
- Use `###` for subsections

# Could add custom styles:
**Headers:**
- Use `#` for main title
- Use `##` for major sections (capitalize all words)
- Use `###` for subsections (sentence case)
- Always include emoji indicators: 🎯 for key findings, 💡 for insights
```

**3. Tone and Voice**

Adjust the writing style:

```python
CUSTOM INSTRUCTIONS: 
- Treat this report as if this is an academic report. Use complete body paragraphs and use as much direct and quotational evidence as possible to suppport your claims.

# Example alternatives:
# For executive audience:
- Use business-focused language. Lead with impact, support with data. Keep paragraphs under 4 sentences.

# For technical audience:
- Use precise technical terminology. Include data tables and metrics. Emphasize methodology and limitations.
```

**4. Length Constraints**

Adjust based on your audience's preferences:

```python
# Current default:
In general, please don't create a report that is more than 20000 characters (chars) long. This should roughly equate to 4000 words.

# Example customizations:
# For busy executives:
Keep reports under 2000 words (10,000 chars). Focus on key findings and recommendations only.

# For detailed analysis:
Reports can be up to 6000 words (30,000 chars) for complex investigations requiring deep analysis.
```

### What NOT to Change

❌ **DO NOT modify:**
- The `SimplifiedReportOutput` schema fields
- The JSON output structure requirements
- The async function signatures
- The error handling logic

## Common Customization Examples

### Example 1: Add Company-Specific Context

**Goal:** Include information about your organization's structure in the brainstorm phase.

**File:** `src/subgraphs/brainstorm.py`

**Add to system_prompt:**
```python
## YOUR ORGANIZATION CONTEXT

**Company Structure:**
- Product teams: [List your product teams]
- Key stakeholders: [List roles who typically need investigations]
- Data sources priority: [Rank by reliability/importance]

**Common Investigation Types:**
1. Customer feedback analysis - Use HubSpot → Slack → Drive workflow
2. Feature development status - Use Jira → Slack workflow
3. Strategic planning research - Use Drive → HubSpot workflow
```

### Example 2: Customize Agent Selection Priority

**Goal:** Prioritize Slack over other sources for your team-focused culture.

**File:** `src/subgraphs/supervisor.py`

**Modify AGENT SELECTION STRATEGY:**
```python
## AGENT SELECTION STRATEGY:
When selecting the next agent, consider:
- **slack**: PRIORITIZE FIRST - Our team documents decisions in real-time here
- **hubspot**: Use for customer data and support metrics
- **jira**: Use for development status only
- **gdrive**: Use for historical context and formal documentation
```

### Example 3: Simplify Reports for Non-Technical Audience

**Goal:** Make reports more accessible to business stakeholders.

**File:** `src/subgraphs/report.py`

**Modify CUSTOM INSTRUCTIONS:**
```python
CUSTOM INSTRUCTIONS: 
- Write for a non-technical business audience
- Replace technical terms with plain language equivalents
- Lead each section with the "so what" - business impact first, details second
- Use bullet points over dense paragraphs
- Include visual indicators: ✅ for positive findings, ⚠️ for concerns, 💡 for recommendations
```

## Testing Your Changes

After customizing prompts, test with representative queries:

### 1. Test Brainstorm Phase
Run a simple investigation and verify:
- [ ] The investigation plan uses correct terminology
- [ ] Agent descriptions match your data sources
- [ ] Task assignments are logical for your org

### 2. Test Supervisor Phase
During investigation execution, check:
- [ ] Agents are selected in sensible order
- [ ] Agent selection reasoning makes sense
- [ ] No agents are skipped inappropriately

### 3. Test Report Generation
Review generated reports for:
- [ ] Correct structure and sections
- [ ] Appropriate tone and language
- [ ] Proper length (not too verbose or brief)
- [ ] Actionable recommendations

### Quick Test Command

```bash
# Run a simple test investigation via Slack or programmatically
# Example: "What support tickets were created this week?"
```

Monitor the output at each phase to ensure your customizations work as expected.

## Best Practices

### ✅ DO:

- **Start Small:** Make one customization at a time and test
- **Use Examples:** Provide concrete examples in your prompts (specific pipeline names, project keys)
- **Match Your Data:** Ensure descriptions accurately reflect your actual data structure
- **Keep It Updated:** Review and update prompts as your organization evolves
- **Document Changes:** Comment your customizations for future reference

### ❌ DON'T:

- **Break Structured Output:** Never modify the Pydantic model field names or types
- **Remove Safety Rails:** Keep objectivity reminders and constraint sections
- **Over-Constrain:** Don't make prompts so specific they can't handle edge cases
- **Ignore Errors:** If customizations cause failures, revert and debug incrementally
- **Change Routing Logic:** Leave the Command/goto structure intact

### Pro Tips:

1. **Version Control:** Commit working prompts before making changes so you can easily revert
2. **A/B Test:** Keep both versions and compare results before fully switching
3. **Team Feedback:** Share customized prompts with your team for review
4. **Iterate:** Prompt engineering is iterative - refine based on actual usage
5. **Monitor Performance:** Track if customizations improve investigation quality

## Getting Help

If you encounter issues after customization:

1. **Check Logs:** Look for structured output parsing errors
2. **Revert Changes:** Go back to default prompts to isolate the issue
3. **Review This Guide:** Ensure you didn't modify restricted sections
4. **Ask for Help:** Open an issue with your customization details

## Additional Resources

- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/) - Understanding graph structure
- [Anthropic Prompt Engineering Guide](https://docs.anthropic.com/claude/docs/prompt-engineering) - Writing effective prompts
- [Pydantic Documentation](https://docs.pydantic.dev/) - Understanding structured outputs

---

**Remember:** The goal is to make Product Oracle work better for YOUR organization. Don't be afraid to experiment, but always test thoroughly before deploying to your team.
