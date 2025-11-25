# Context Files Configuration

## Overview

Context files provide Product Oracle with knowledge about your product and organization. The system references these files during investigations to deliver more relevant, contextualized insights.

**Files:**
- `resources/product_context_summary.txt` - Product knowledge
- `resources/organizational_context_summary.csv` - Team structure and ownership

## When to Configure

Configure context files **after initial setup** when you want to:
- Enhance investigation quality with domain knowledge
- Help Product Oracle understand your product ecosystem
- Provide team structure and project ownership information

These files are **optional** - Product Oracle works without them, but provides better insights with them.

## Product Context (`product_context_summary.txt`)

### What to Include

Add information about your product that helps investigations:

- **Features & Capabilities**: Core functionality, key modules, feature sets
- **Roadmap**: Planned features, current initiatives, priorities
- **Domain Knowledge**: Industry-specific terminology, business concepts
- **User Personas**: Who uses your product and how
- **Integration Points**: External systems, APIs, dependencies
- **Known Issues**: Common problems, limitations, workarounds

### Format

Any text format works (txt, md, json). The file is read as-is during investigations.

### Example Structure

```
# Product Context - [Your Product Name]

## Core Features
- Feature X: [Brief description]
- Feature Y: [Brief description]

## Current Initiatives
- Initiative A: [Status and goals]
- Initiative B: [Status and goals]

## Key Terminology
- Term 1: [Definition in your context]
- Term 2: [Definition in your context]

## Known Issues
- Issue A: [Description and impact]
```

## Organizational Context (`organizational_context_summary.csv`)

### What to Include

Add information about your team structure:

- **Team Members**: Names, roles, responsibilities
- **Project Ownership**: Who owns what features/systems
- **Areas of Expertise**: Technical specializations
- **Contact Information**: Slack handles, email (optional)
- **Team Structure**: Reporting relationships, squads/pods

### Format

CSV works well for tabular data, but txt, json, or md are also supported.

### Example Structure (CSV)

```csv
Name,Role,Area,Projects,Slack Handle
Jane Smith,Senior PM,Core Product,Dashboard Feature,@jane
John Doe,PM,Integrations,API Platform,@john
Sarah Johnson,Engineering Lead,Backend,Payment System,@sarah
```

### Example Structure (Markdown)

```
# Team Structure

## Product Team
- Jane Smith (Senior PM) - Core Product, Dashboard Feature - @jane
- John Doe (PM) - Integrations, API Platform - @john

## Engineering
- Sarah Johnson (Engineering Lead) - Backend, Payment System - @sarah
```

## Best Practices

### Keep It Current

- Update context files when team structure changes
- Refresh product context as features launch
- Remove outdated information regularly

### Balance Detail with Brevity

- Include enough context to be useful
- Avoid overwhelming detail that clutters investigations
- Focus on information that helps answer common questions

### Use Clear Language

- Write for both humans and LLMs
- Define acronyms and jargon
- Use consistent terminology

### Start Simple

Begin with basic information and expand based on investigation needs:

1. **Minimal**: Team roster and core features
2. **Standard**: Add project ownership and key initiatives  
3. **Comprehensive**: Include roadmap, domain knowledge, known issues

## How Product Oracle Uses Context

During investigations, Product Oracle:

1. **Reads context files** at the start of each investigation
2. **References context** when analyzing data from external sources
3. **Incorporates knowledge** into recommendations and insights
4. **Correlates information** between context and live data sources

Context helps Product Oracle:
- Ask more relevant questions to data sources
- Interpret findings with domain knowledge
- Provide recommendations aligned with your organization
- Reference team members and ownership appropriately

## File Maintenance

### Updating Context

Edit files directly in the `resources/` directory:

```bash
# Edit product context
vim resources/product_context_summary.txt

# Edit organizational context
vim resources/organizational_context_summary.csv
```

No restart required - changes take effect on the next investigation.

### Version Control

Context files are tracked in git. Consider:
- Committing updates when team structure changes
- Documenting major product context updates in commit messages
- Reviewing context accuracy during sprint retrospectives

## Security Considerations

Context files are:
- **Not encrypted at rest** - stored as plain text
- **Accessible to Product Oracle** - read during every investigation
- **Visible in git history** - tracked in version control

**Do not include:**
- API keys or credentials
- Customer PII or sensitive data
- Proprietary information not appropriate for AI context
- Confidential strategic information

For sensitive team information, use generic descriptions or omit entirely.

## Examples by Use Case

### Product Management Team

Focus on features, roadmap, and user insights:
```
Product: Customer Portal v2
Features: SSO, Analytics Dashboard, Notification Center
Roadmap: Mobile app (Q2), Advanced Reporting (Q3)
Users: B2B customers, enterprise accounts
```

### Sales Enablement

Focus on product positioning and competitive intel:
```
Product: Sales Automation Platform
Value Props: 40% faster deal cycles, CRM integration, AI forecasting
Competitors: Salesforce, HubSpot
Differentiators: Vertical-specific workflows, custom reporting
```

### Engineering Team

Focus on technical architecture and systems:
```
Systems: API Gateway, Data Pipeline, ML Service
Tech Stack: Python, PostgreSQL, Redis, Kafka
Ownership: Payment (Team A), Analytics (Team B)
Dependencies: Stripe API, Google Cloud, Auth0
```

## Troubleshooting

### Context Not Being Used

If investigations don't reference your context:

1. **Check file location**: Must be in `resources/` directory
2. **Verify file names**: Must match exact names specified above
3. **Check file format**: Ensure valid text/CSV syntax
4. **Review content**: Make sure information is relevant to investigations

### Too Much Context

If investigations reference too much irrelevant context:

1. **Reduce detail**: Remove verbose descriptions
2. **Focus scope**: Keep only information relevant to common questions
3. **Organize clearly**: Use clear headings and structure
4. **Update regularly**: Remove outdated information

### Context Quality Issues

If context leads to poor recommendations:

1. **Review accuracy**: Ensure information is current
2. **Clarify terminology**: Define domain-specific terms
3. **Add examples**: Provide concrete examples where helpful
4. **Test investigations**: Run test queries to validate context usage

## Next Steps

1. **Start with basics**: Add team roster and core product features
2. **Run test investigation**: Query Product Oracle to see context in action
3. **Iterate based on results**: Add more detail where investigations benefit
4. **Establish maintenance routine**: Update context during regular team syncs

---

**Related Documentation:**
- [Environment Variables](./environment-variables/OVERVIEW.md) - Configure system settings
- [MCP Servers](./mcp-servers/OVERVIEW.md) - Connect external data sources
- [Architecture](../getting-started/ARCHITECTURE.md) - Understand how context flows through the system
