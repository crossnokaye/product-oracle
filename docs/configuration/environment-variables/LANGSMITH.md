# LangSmith Configuration

LangSmith provides powerful tracing, debugging, and monitoring for Product Oracle's multi-agent LangGraph investigations. While optional, it's highly recommended for development and production to understand investigation execution, track performance, and debug issues.

**Setup Time**: 5-10 minutes  
**Cost**: Free tier available (sufficient for development and light production)  
**Value**: Debug multi-agent flows, track costs, optimize performance

## What is LangSmith?

LangSmith is an observability platform for LangChain and LangGraph applications. It automatically traces every step of your agent workflows, providing:

- **Visual trace viewer**: See complete investigation execution flow
- **Performance metrics**: Track token usage, latency, and cost per investigation
- **Debugging tools**: Inspect every LLM call with full input/output
- **Error analysis**: Quickly identify where investigations fail
- **Optimization insights**: Find bottlenecks and improve prompts

For Product Oracle specifically, LangSmith traces:
- The entire LangGraph orchestration (supervisor → agents → report)
- Each agent's tool calls (Slack, Jira, HubSpot, Google Drive searches)
- All LLM interactions (Claude Sonnet 4 planning and analysis)
- Multi-agent handoffs and state updates
- Investigation cost breakdown by component

## Quick Start

### Prerequisites

Product Oracle is already configured to use LangSmith - no code changes needed. Tracing activates automatically when environment variables are set.

### Step 1: Create LangSmith Account

1. Visit [smith.langchain.com](https://smith.langchain.com)
2. Sign up using Google, GitHub, or email (free)
3. Complete account setup

### Step 2: Generate API Key

1. Navigate to [Settings → API Keys](https://smith.langchain.com/settings)
2. Click **Create API Key**
3. Choose key type:
   - **Personal Access Token**: For individual development
   - **Service Key**: For production deployments (organization or workspace-scoped)
4. Set expiration (recommended: 90 days for development, never for production service keys)
5. Click **Create API Key**
6. **Copy immediately** - shown only once

**Security Note**: Treat API keys as sensitive credentials. Anyone with this key can access your LangSmith data.

### Step 3: Configure Environment Variables

Add to your `.env` file in project root:

```bash
# LangSmith tracing - enables automatic observability
LANGCHAIN_API_KEY=lsv2_pt_abc123...
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=product-oracle
```

**That's it!** Product Oracle will now send traces to LangSmith automatically.

## Environment Variables

### `LANGCHAIN_API_KEY`

**Purpose**: Authenticates Product Oracle with LangSmith  
**Required**: No - Optional but highly recommended  
**Format**: `lsv2_pt_...` (personal) or `lsv2_sk_...` (service key)

**How to Obtain**: See Quick Start above

**Example**:
```bash
LANGCHAIN_API_KEY=lsv2_pt_abc123def456...
```

---

### `LANGCHAIN_TRACING_V2`

**Purpose**: Enable/disable LangSmith tracing  
**Required**: No - Only relevant if using LangSmith  
**Format**: `true` or `false`

**Usage**:
- `true` - Enable tracing (sends data to LangSmith)
- `false` - Disable tracing (no data sent)

**Recommendation**: 
- Development: `true` (debugging visibility)
- Production: `true` (monitoring and error tracking)
- CI/CD: `false` (avoid cluttering traces with test runs)

**Example**:
```bash
LANGCHAIN_TRACING_V2=true
```

---

### `LANGCHAIN_PROJECT`

**Purpose**: Organize traces into named projects  
**Required**: No - Defaults to "default" if not specified  
**Format**: String (any project name)

**Usage**: Group investigations by environment, version, or team.

**Examples**:
```bash
# Development environment
LANGCHAIN_PROJECT=product-oracle-dev

# Production environment  
LANGCHAIN_PROJECT=product-oracle-prod

# Team-specific
LANGCHAIN_PROJECT=product-oracle-pm-team

# Feature branch
LANGCHAIN_PROJECT=product-oracle-feature-x
```

**Benefits**:
- Filter traces by environment
- Compare performance across versions
- Separate team workspaces
- Isolate experimental features

---

### Additional Configuration (Optional)

**For EU Deployments**:
```bash
LANGCHAIN_ENDPOINT=https://eu.api.smith.langchain.com
```

**For Multi-Workspace Keys**:
```bash
LANGSMITH_WORKSPACE_ID=<Workspace ID>
```

See full configuration options in [ENV_TEMPLATE.md](../../reference/ENV_TEMPLATE.md).

## Minimal Configuration Examples

**Development (Local)**:
```bash
# .env
ANTHROPIC_API_KEY=sk-ant-api03-your-key
LANGCHAIN_API_KEY=lsv2_pt_abc123...
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=product-oracle-dev
```

**Production (AWS Bedrock)**:
```bash
# .env
AWS_REGION=us-west-2
LANGCHAIN_API_KEY=lsv2_sk_xyz789...  # Service key
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=product-oracle-prod
```

## How Tracing Works in Product Oracle

### Automatic Integration

Product Oracle uses LangGraph, which has built-in LangSmith integration. When environment variables are set:

1. **LangGraph detects** `LANGCHAIN_API_KEY` and `LANGCHAIN_TRACING_V2=true`
2. **Tracing activates** automatically - no code changes needed
3. **Every investigation** creates a trace in LangSmith
4. **All components traced**:
   - Supervisor planning and agent selection
   - Agent tool calls (Slack search, Jira queries, etc.)
   - LLM interactions (Claude Sonnet 4 responses)
   - Subgraph execution (brainstorm, report generation)
   - State updates and data flow

### What Gets Traced

For a typical Product Oracle investigation:

```
Investigation Run (Root Trace)
├── Supervisor (Planning)
│   ├── LLM Call: Analyze query
│   ├── LLM Call: Select agents
│   └── State Update: Selected agents
├── Slack Agent
│   ├── Tool Call: slack_search
│   ├── LLM Call: Analyze results
│   └── State Update: Findings
├── Jira Agent
│   ├── Tool Call: jira_search_issues
│   ├── LLM Call: Synthesize insights
│   └── State Update: Findings
├── Report Subgraph
│   ├── LLM Call: Generate intro
│   ├── LLM Call: Synthesize agent insights
│   ├── LLM Call: Generate recommendations
│   └── State Update: Final report
└── Completion
    └── Total tokens, cost, duration
```

### Integration with LangGraph CLI

When running locally with `langgraph dev`, traces automatically appear in LangSmith:

```bash
$ langgraph dev

> Ready!
> - API: http://localhost:2024
> - Docs: http://localhost:2024/docs
> - Studio Web UI: https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2024
```

The Studio Web UI link takes you directly to LangSmith with your local server connected.

## Using the LangSmith Dashboard

### Accessing Your Traces

1. Visit [smith.langchain.com](https://smith.langchain.com)
2. Navigate to your project (e.g., "product-oracle-dev")
3. View list of investigation traces

### Understanding Trace Hierarchy

**Trace Structure**:
- **Root**: Investigation run (thread ID + timestamp)
- **Level 1**: Main graph nodes (supervisor, agents, report)
- **Level 2**: Tool calls and LLM interactions
- **Level 3**: Sub-steps (MCP calls, data processing)

**Key Metrics** (per trace):
- **Latency**: Total investigation duration
- **Tokens**: Input/output token counts
- **Cost**: Estimated API costs
- **Status**: Success, error, or interrupted

### Filtering and Searching

**Filter by**:
- Project name
- Date range
- Status (success/error)
- Custom tags or metadata

**Search by**:
- User query text
- Agent names
- Error messages
- Custom run IDs

### Debugging Investigations

**Common Use Cases**:

1. **Why did investigation fail?**
   - Find trace → View error in failed node → Inspect inputs/outputs

2. **Which agent found relevant data?**
   - Open trace → Expand agent nodes → Review tool call results

3. **Why is investigation slow?**
   - Check latency breakdown → Identify bottleneck nodes

4. **How much did investigation cost?**
   - View cost metrics → Compare across investigations

5. **What prompt was sent to Claude?**
   - Expand LLM call → View full prompt and response

## Verification

### Confirming Tracing is Active

**Step 1**: Run a test investigation (via Slack bot or API)

**Step 2**: Check LangSmith dashboard at [smith.langchain.com](https://smith.langchain.com)

**Step 3**: Verify trace appears with:
- Investigation query as run name
- Complete node hierarchy
- LLM calls with token counts
- Tool executions with results

**Expected Timeline**: Traces appear within 10-30 seconds of investigation completion.

### Troubleshooting Missing Traces

If traces don't appear:

1. **Verify environment variables**:
   ```bash
   echo $LANGCHAIN_API_KEY
   echo $LANGCHAIN_TRACING_V2
   echo $LANGCHAIN_PROJECT
   ```

2. **Check API key validity**:
   - Ensure no spaces or newlines in `.env`
   - Confirm key wasn't regenerated in LangSmith console
   - Verify key has correct format (`lsv2_pt_...` or `lsv2_sk_...`)

3. **Restart application**:
   - Environment variables load at startup
   - Restart Slack bot or LangGraph server

4. **Check LangSmith status**:
   - Visit [status.langchain.com](https://status.langchain.com)
   - Confirm no service outages

## Advanced Features

### Custom Run IDs, Tags, and Metadata

Product Oracle automatically includes investigation metadata in traces:
- User ID and name
- Slack channel
- Investigation timestamp
- Selected agents

To add custom metadata programmatically, see [LangGraph documentation](https://langchain-ai.github.io/langgraph/how-tos/run-id-langsmith/).

### Organizing Projects

**Strategy**: Use projects to separate concerns

```bash
# Development
LANGCHAIN_PROJECT=product-oracle-dev

# Staging  
LANGCHAIN_PROJECT=product-oracle-staging

# Production
LANGCHAIN_PROJECT=product-oracle-prod

# Experimental features
LANGCHAIN_PROJECT=product-oracle-experiments
```

**Benefits**:
- Isolated traces per environment
- Compare performance across versions
- Test changes without polluting production traces

### Cost Tracking

LangSmith automatically estimates costs based on:
- Model used (e.g., Claude Sonnet 4)
- Input/output token counts
- Provider pricing (Anthropic, Bedrock)

**View costs**:
1. Open investigation trace
2. Check "Costs" tab
3. See breakdown by component (supervisor, agents, report)

**Optimize costs**:
- Identify high-token agents
- Optimize prompts to reduce verbosity
- Use cheaper models for simple tasks

### Performance Optimization

**Use LangSmith to**:

1. **Find bottlenecks**:
   - Sort traces by latency
   - Identify slow agents or tool calls
   - Optimize time-consuming operations

2. **Reduce token usage**:
   - Review LLM call inputs/outputs
   - Shorten prompts without losing quality
   - Implement better summarization

3. **Improve reliability**:
   - Track error rates by agent
   - Identify flaky tool calls
   - Add retry logic where needed

## Security Considerations

### API Key Management

**Best Practices**:

1. **Never commit API keys**:
   - ✅ `.env` is in `.gitignore`
   - ❌ Never commit keys to Git
   - ❌ Never share keys via email/chat

2. **Rotate keys regularly**:
   - Development: Every 90 days
   - Production: Every 30-60 days
   - Immediately if exposed

3. **Use appropriate key types**:
   - Development: Personal Access Tokens
   - Production: Service Keys (organization-scoped)
   - CI/CD: Separate keys with limited scopes

4. **Restrict file permissions**:
   ```bash
   chmod 600 .env
   ```

### Access Control

**Service Keys** (Enterprise):
- Assign specific roles (viewer, editor, admin)
- Scope to workspaces
- Track key usage

**Personal Tokens**:
- Tied to individual accounts
- Full access to user's workspaces
- Revoke when employee leaves

### Data Privacy

**What LangSmith Sees**:
- Investigation queries
- Agent findings (Slack messages, Jira issues, etc.)
- LLM responses
- Tool call results

**Compliance**:
- Review your organization's data handling policies
- Use self-hosted LangSmith if required
- Exclude sensitive fields from traces if needed

## Troubleshooting

### "API key is invalid" Errors

**Symptoms**: Traces not appearing, authentication errors in logs

**Solutions**:
1. Verify no extra spaces or newlines in `.env` values
2. Confirm key wasn't regenerated in LangSmith console
3. Check key format (starts with `lsv2_pt_` or `lsv2_sk_`)
4. Ensure quotes aren't wrapping values in `.env`

---

### Traces Not Appearing

**Symptoms**: Investigations run but no traces in LangSmith

**Solutions**:
1. Verify `LANGCHAIN_TRACING_V2=true` is set
2. Check `LANGCHAIN_API_KEY` is loaded (avoid typos)
3. Restart application after changing `.env`
4. Check LangSmith service status
5. Verify project name matches (case-sensitive)

---

### Connection Issues

**Symptoms**: Timeout errors, slow trace uploads

**Solutions**:
1. Check internet connectivity
2. Verify firewall allows connections to `api.smith.langchain.com`
3. For EU deployments, set `LANGCHAIN_ENDPOINT=https://eu.api.smith.langchain.com`
4. Check proxy settings if behind corporate firewall

---

### Missing Subgraph Traces

**Symptoms**: Parent trace appears but subgraph steps missing

**Solutions**:
1. Ensure subgraphs compiled with persistence enabled
2. Verify LangSmith integration for nested graphs
3. Check LangGraph version (upgrade if outdated)

---

### High Costs

**Symptoms**: Unexpected LangSmith usage charges

**Solutions**:
1. Review trace volume (free tier: 5K traces/month)
2. Disable tracing in CI/CD (`LANGCHAIN_TRACING_V2=false`)
3. Use sampling for high-volume production (trace 10% of requests)
4. Upgrade to paid plan if needed

## Next Steps

After configuring LangSmith:

1. **Run a test investigation**: Verify traces appear in dashboard
2. **Explore the UI**: Familiarize yourself with trace viewer and metrics
3. **Set up alerts**: Configure notifications for errors or slow investigations
4. **Share with team**: Add team members to LangSmith workspace

## Related Documentation

- [Environment Variables Template](../../reference/ENV_TEMPLATE.md) - Complete variable reference
- [Architecture Overview](../../getting-started/ARCHITECTURE.md) - How LangGraph orchestrates investigations
- [Troubleshooting Guide](../../guides/TROUBLESHOOTING.md) - Common issues and solutions
- [Getting Started](../../getting-started/OVERVIEW.md) - Complete setup walkthrough

## External Resources

- [LangSmith Documentation](https://docs.smith.langchain.com/) - Official docs
- [Create Account & API Key](https://docs.langchain.com/langsmith/create-account-api-key) - Detailed setup guide
- [LangGraph Tracing](https://langchain-ai.github.io/langgraph/how-tos/run-id-langsmith/) - Advanced tracing features
- [LangSmith Pricing](https://www.langchain.com/pricing) - Plan comparison
- [LangSmith Status](https://status.langchain.com/) - Service health

---

**Summary**: LangSmith provides essential observability for Product Oracle's multi-agent investigations. Setup takes 5-10 minutes, requires only environment variables (no code changes), and offers powerful debugging, monitoring, and optimization capabilities. The free tier is sufficient for development and light production use.
