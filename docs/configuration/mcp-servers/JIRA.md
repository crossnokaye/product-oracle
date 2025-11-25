# Jira MCP Configuration Guide

Complete guide to configure the Jira MCP (Model Context Protocol) integration for accessing Jira project data during investigations.

## Overview

**Implementation**: Product Oracle uses the open-source [mcp-atlassian](https://github.com/sooperset/mcp-atlassian) package by sooperset, providing standardized MCP protocol integration for Atlassian's APIs.

The Jira MCP server enables Product Oracle's Jira Agent to access project management data during investigations - searching issues, analyzing sprints, examining backlogs, and tracking development workflows.

**Time Required**: 10-15 minutes  
**Prerequisites**: Atlassian account with Jira access

---

## Before You Start

### Prerequisites Checklist

- [ ] Jira Cloud account (or Server/Data Center access)
- [ ] Admin or sufficient permissions in Jira workspace
- [ ] Access to [id.atlassian.com](https://id.atlassian.com) for token creation
- [ ] Python 3.13+ installed (verified during Product Oracle setup)

### What You'll Configure

By the end of this guide, you'll have:
- ✅ Jira API Token created
- ✅ Three environment variables configured
- ✅ MCP server integration verified
- ✅ 17 tools available to Jira Agent

---

## Part 1: Create Jira API Token

### Step 1: Navigate to Token Creation

1. Go to [id.atlassian.com/manage-profile/security/api-tokens](https://id.atlassian.com/manage-profile/security/api-tokens)
2. Sign in to your Atlassian account
3. Click **Create API token**

---

### Step 2: Name and Create Token

1. Enter a label: `Product Oracle MCP`
2. Click **Create**
3. **IMMEDIATELY copy the token** - it won't be shown again
4. Store securely (you'll add to `.env` shortly)

**Token Format**: Long alphanumeric string (not prefixed like Slack tokens)

---

### Step 3: Add to Environment Variables

Open your `.env` file and add:

```bash
# Jira MCP Configuration
JIRA_URL=https://your-company.atlassian.net
JIRA_USERNAME=your.email@company.com
JIRA_API_TOKEN=your_api_token_here
```

**Important Details**:
- `JIRA_URL`: Your Atlassian instance URL (no trailing slash)
- `JIRA_USERNAME`: Email address associated with token
- `JIRA_API_TOKEN`: Token from Step 2

**Verification**:
```bash
# Check variables are set
grep JIRA_ .env

# Should show 3 lines with your values
```

---

## Part 2: Environment Configuration

### Required Variables

Product Oracle requires three environment variables:

| Variable | Purpose | Example |
|----------|---------|---------|
| `JIRA_URL` | Atlassian instance URL | `https://company.atlassian.net` |
| `JIRA_USERNAME` | Email for authentication | `user@company.com` |
| `JIRA_API_TOKEN` | API token for access | `ATATTxxx...` |

---

### Optional Configuration

```bash
# Read-only mode (recommended for safety)
JIRA_READ_ONLY_MODE=true

# Customize enabled tools (comma-separated)
ENABLED_TOOLS=jira_search,jira_get_issue,jira_get_sprint_issues
```

**Default Behavior**:
- `JIRA_READ_ONLY_MODE`: `true` (write operations disabled)
- `ENABLED_TOOLS`: All 17 tools enabled if not specified

**Recommendation**: Keep `READ_ONLY_MODE=true` for investigation safety.

---

## Part 3: MCP Server Architecture

### How It Works

```
Python Client (jira_mcp.py)
    ↓
MCP Server Process (mcp-atlassian package)
    ↓
Jira API (using JIRA_API_TOKEN)
```

**Server Initialization**:
1. Product Oracle bot starts
2. `jira_mcp.py` launches `mcp-atlassian` subprocess
3. MCP protocol establishes communication
4. Tools become available to Jira Agent

**Key Features**:
- **Python-based**: Runs as Python subprocess (not Node.js like Slack)
- **No cache files**: Simpler than Slack MCP (no channel/user resolution)
- **Read-only default**: Safe for autonomous investigations
- **Persistent connection**: Maintained throughout bot lifetime

---

### Server Startup

When you run Product Oracle bot:

```bash
python run_slack_bot.py

# Expected logs:
[Jira MCP] Running in existing event loop
[Jira MCP] Loading MCP tools synchronously...
[Jira MCP] Successfully loaded 17 MCP tools
Successfully loaded 17 Jira/Atlassian MCP tools
Wrapped 17 tools for sync compatibility
```

**Troubleshooting Startup**:
- Missing credentials → Check `.env` has all 3 variables
- Connection timeout → Verify `JIRA_URL` is correct
- Authentication error → Confirm `JIRA_USERNAME` matches token

---

## Part 4: Available Jira Tools

The mcp-atlassian server provides 17 Jira tools to Product Oracle's Jira Agent:

### Search & Core Operations

#### 1. `jira_search`

**Purpose**: Search issues using JQL (Jira Query Language)

**Parameters**:
- `jql` (required): JQL query string
- `max_results` (optional): Limit results (default: 50)
- `fields` (optional): Comma-separated field list

**Example Usage**:
```python
# In Jira Agent
results = tool_call("jira_search", {
    "jql": "project = PROJ AND status = 'In Progress' AND updated >= -7d",
    "max_results": 100
})
```

**Common JQL Patterns**:
- `project = PROJ` - Filter by project
- `status = "In Progress"` - Filter by status
- `updated >= -7d` - Updated in last 7 days
- `assignee = currentUser()` - Assigned to token user

---

#### 2. `jira_get_issue`

**Purpose**: Get complete details for a specific issue

**Parameters**:
- `issue_key` (required): Issue key (e.g., "PROJ-123")
- `fields` (optional): Specific fields to return

**Example Usage**:
```python
# In Jira Agent
issue = tool_call("jira_get_issue", {
    "issue_key": "PROJ-123"
})
```

**Returns**: Full issue details including description, comments, history, attachments.

---

#### 3. `jira_search_fields`

**Purpose**: Get available Jira fields and their metadata

**Parameters**: None

**Example Usage**:
```python
# In Jira Agent
fields = tool_call("jira_search_fields", {})
```

**Use Case**: Understand available fields for JQL queries or issue analysis.

---

### Project Management

#### 4. `jira_get_all_projects`

**Purpose**: List all accessible projects

**Parameters**: None

**Example Usage**:
```python
# In Jira Agent
projects = tool_call("jira_get_all_projects", {})
```

---

#### 5. `jira_get_project_issues`

**Purpose**: Get issues for a specific project

**Parameters**:
- `project_key` (required): Project key
- `max_results` (optional): Limit results

**Example Usage**:
```python
# In Jira Agent
issues = tool_call("jira_get_project_issues", {
    "project_key": "PROJ",
    "max_results": 200
})
```

---

#### 6. `jira_get_project_versions`

**Purpose**: Get versions/releases for a project

**Parameters**:
- `project_key` (required): Project key

**Example Usage**:
```python
# In Jira Agent
versions = tool_call("jira_get_project_versions", {
    "project_key": "PROJ"
})
```

---

### Agile/Scrum Tools

#### 7. `jira_get_agile_boards`

**Purpose**: List all agile boards

**Parameters**: None

**Example Usage**:
```python
# In Jira Agent
boards = tool_call("jira_get_agile_boards", {})
```

---

#### 8. `jira_get_board_issues`

**Purpose**: Get issues on a specific board

**Parameters**:
- `board_id` (required): Board ID
- `max_results` (optional): Limit results

**Example Usage**:
```python
# In Jira Agent
issues = tool_call("jira_get_board_issues", {
    "board_id": "123",
    "max_results": 100
})
```

---

#### 9. `jira_get_sprints_from_board`

**Purpose**: Get sprints for a board

**Parameters**:
- `board_id` (required): Board ID

**Example Usage**:
```python
# In Jira Agent
sprints = tool_call("jira_get_sprints_from_board", {
    "board_id": "123"
})
```

---

#### 10. `jira_get_sprint_issues`

**Purpose**: Get issues in a specific sprint

**Parameters**:
- `sprint_id` (required): Sprint ID
- `max_results` (optional): Limit results

**Example Usage**:
```python
# In Jira Agent
issues = tool_call("jira_get_sprint_issues", {
    "sprint_id": "456",
    "max_results": 100
})
```

**Use Case**: Analyze sprint progress, identify blockers, track velocity.

---

### Issue Details

#### 11. `jira_get_worklog`

**Purpose**: Get time tracking/worklog for an issue

**Parameters**:
- `issue_key` (required): Issue key

**Example Usage**:
```python
# In Jira Agent
worklog = tool_call("jira_get_worklog", {
    "issue_key": "PROJ-123"
})
```

---

#### 12. `jira_get_transitions`

**Purpose**: Get available status transitions for an issue

**Parameters**:
- `issue_key` (required): Issue key

**Example Usage**:
```python
# In Jira Agent
transitions = tool_call("jira_get_transitions", {
    "issue_key": "PROJ-123"
})
```

---

#### 13. `jira_batch_get_changelogs`

**Purpose**: Get change history for multiple issues (Cloud only)

**Parameters**:
- `issue_keys` (required): Array of issue keys

**Example Usage**:
```python
# In Jira Agent
changelogs = tool_call("jira_batch_get_changelogs", {
    "issue_keys": ["PROJ-123", "PROJ-124", "PROJ-125"]
})
```

**Note**: Only available on Jira Cloud.

---

#### 14. `jira_get_issue_link_types`

**Purpose**: Get available issue link types

**Parameters**: None

**Example Usage**:
```python
# In Jira Agent
link_types = tool_call("jira_get_issue_link_types", {})
```

---

### Users & Attachments

#### 15. `jira_get_user_profile`

**Purpose**: Get user profile information

**Parameters**:
- `account_id` (required): User account ID

**Example Usage**:
```python
# In Jira Agent
user = tool_call("jira_get_user_profile", {
    "account_id": "557058:abc123..."
})
```

---

#### 16. `jira_download_attachments`

**Purpose**: Download issue attachments

**Parameters**:
- `issue_key` (required): Issue key
- `attachment_ids` (optional): Specific attachment IDs

**Example Usage**:
```python
# In Jira Agent
attachments = tool_call("jira_download_attachments", {
    "issue_key": "PROJ-123"
})
```

---

### Write Operations

#### 17. Write Tools Available

While Product Oracle runs in `READ_ONLY_MODE` by default, mcp-atlassian also provides write operations:

- `jira_create_issue` - Create new issues
- `jira_update_issue` - Modify existing issues
- `jira_add_comment` - Add comments
- `jira_transition_issue` - Change issue status
- Additional write operations (see mcp-atlassian docs)

**Note**: Write operations are **disabled by default** for safety during autonomous investigations.

---

## Part 5: Python Integration

### How jira_mcp.py Works

**File**: `src/mcp_servers/jira_mcp.py`

**Key Components**:

1. **setup_mcp_tools()** (Async):
   - Configures MultiServerMCPClient with environment variables
   - Loads tools from mcp-atlassian package
   - Wraps async tools for sync compatibility
   - Returns list of StructuredTool objects

2. **create_sync_compatible_tool()**:
   - Wraps async-only MCP tools
   - Provides both sync and async interfaces
   - Handles event loop conflicts
   - Ensures LangGraph compatibility

3. **setup_mcp_tools_sync()** (Sync):
   - Wrapper for async setup when event loop exists
   - Uses threading for clean async execution
   - Fallback to asyncio.run() when no loop

**Environment Variables Used**:
```python
JIRA_URL = os.getenv("JIRA_URL")
JIRA_USERNAME = os.getenv("JIRA_USERNAME")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN")
READ_ONLY_MODE = os.getenv("JIRA_READ_ONLY_MODE", "true")
ENABLED_TOOLS = os.getenv("JIRA_ENABLED_TOOLS", "jira_search,jira_get_issue,...")
```

---

### Jira Agent Usage

**File**: `src/agents/jira_agent.py`

The Jira Agent receives these tools and uses them during investigations:

**Agent Prompt** (excerpt):
```python
"""
INVESTIGATION GUIDELINES:
1. Find relevant issues based on investigation needs
2. Look for patterns across multiple issues
3. Consider sprint velocity and timeline data
4. Examine issue relationships (blocks, relates to)
5. Review comments for context on decisions
6. Track state transitions for workflow efficiency

BEST PRACTICES:
- Start with broad searches then narrow
- Use date ranges for relevant timeframes
- Consider both open and resolved issues
- Look at epic hierarchies for strategic view
- Examine sprint burndown for delivery insights
"""
```

**Tool Selection**:
- LLM determines which tools to use based on query
- Can chain multiple tool calls sequentially
- Builds upon findings from other agents
- Synthesizes Jira data with Slack, HubSpot, etc.

---

## Part 6: Testing & Verification

### Verify MCP Server Starts

```bash
# Start Product Oracle bot
python run_slack_bot.py

# Look for success messages:
✅ [Jira MCP] Successfully loaded 17 MCP tools
✅ Successfully loaded 17 Jira/Atlassian MCP tools
✅ Wrapped 17 tools for sync compatibility
✅ [Jira Agent] Successfully loaded 17 MCP tools
```

**If server fails to start**:
- Check all 3 environment variables are set
- Verify no typos in variable names
- Confirm `JIRA_URL` format is correct
- Validate API token hasn't expired

---

### Test Tool Availability

```python
# In Python REPL
from src.mcp_servers.jira_mcp import setup_mcp_tools_sync

tools = setup_mcp_tools_sync()
print(f"Available tools: {len(tools)}")  # Should be 17

# Check tool names
for tool in tools:
    print(f"- {tool.name}")

# Expected output includes:
# - jira_search
# - jira_get_issue
# - jira_get_agile_boards
# - jira_get_sprint_issues
# ... (all 17 tools)
```

---

### Test Simple Query

```bash
# In Slack, mention the bot
@ProductOracle What are the high-priority bugs in project PROJ?

# Expected behavior:
1. Bot acknowledges query
2. Brainstorm phase proposes Jira investigation
3. Supervisor calls Jira Agent
4. Jira Agent uses jira_search with JQL
5. Results analyzed and included in report
```

---

### Verify Investigation Flow

Check LangSmith traces (if enabled) to see:
- Jira Agent tool calls
- JQL queries executed
- Issues retrieved
- Data synthesis with other agents

---

## Part 7: Troubleshooting

### "JIRA_API_TOKEN not found in environment"

**Problem**: Environment variable not set or misspelled

**Solution**:
```bash
# Verify variable is set
echo $JIRA_API_TOKEN

# Check .env file
grep JIRA_API_TOKEN .env

# Ensure correct spelling (not JIRA_TOKEN or JIRA_ACCESS_TOKEN)
JIRA_API_TOKEN=your_token_here
```

---

### "Authentication failed" or "401 Unauthorized"

**Problem**: Invalid credentials or expired token

**Solution**:
1. Verify `JIRA_USERNAME` matches email used for token creation
2. Confirm `JIRA_API_TOKEN` is correct (no extra spaces)
3. Check token hasn't been revoked in Atlassian settings
4. Regenerate token if needed and update `.env`

**Token Verification**:
```bash
# Test authentication via curl
curl -u your.email@company.com:your_api_token \
  https://your-company.atlassian.net/rest/api/3/myself

# Should return your user profile, not 401
```

---

### "Connection timeout" or "Cannot connect to Jira"

**Problem**: Incorrect URL or network issue

**Solution**:
```bash
# Verify URL format (no trailing slash)
JIRA_URL=https://company.atlassian.net  ✅
JIRA_URL=https://company.atlassian.net/ ❌

# Test URL accessibility
curl -I https://your-company.atlassian.net

# Should return 200 OK or redirect
```

---

### "Permission denied" Errors During Investigation

**Problem**: Token lacks required Jira permissions

**Solution**:
1. Log in to Jira with token's account
2. Verify access to projects in queries
3. Check project permissions in Jira settings
4. Ensure user has "Browse projects" permission
5. For private projects, user must be added as member

**Permission Requirements**:
- Browse projects
- View issues
- View development tools (for agile boards)
- View voters and watchers (optional)

---

### "No tools loaded" or "Empty tool list"

**Problem**: Server failed to initialize

**Solution**:
```bash
# Check Python can import mcp-atlassian
python -c "import mcp_atlassian; print('OK')"

# Verify package is installed
pip list | grep mcp-atlassian

# Reinstall if needed
pip install mcp-atlassian>=0.11.9
```

---

### JQL Syntax Errors

**Problem**: Invalid JQL in search queries

**Solution**:
- Test JQL in Jira web interface first (Filters → Advanced search)
- Use JQL validator: [confluence.atlassian.com/jirasoftwarecloud/advanced-searching](https://confluence.atlassian.com/jirasoftwarecloud/advanced-searching-764478330.html)
- Common fixes:
  - Use quotes for multi-word values: `status = "In Progress"`
  - Use proper date syntax: `updated >= -7d`
  - Check field names are correct: `assignee` not `assigned_to`

---

## Part 8: Security Considerations

### API Token Permissions

The Jira API token has **extensive read access**:
- All accessible projects
- All issue details, comments, attachments
- Sprint and board information
- User profiles and worklog data

**Why This is Necessary**:
Product Oracle needs comprehensive project visibility to conduct thorough investigations across all development workflows.

**Risk Mitigation**:
- Token is **read-only** by default (`JIRA_READ_ONLY_MODE=true`)
- Separate from personal Jira login
- Used only during investigations
- No modifications to Jira data

---

### Token Storage Security

```bash
# .env file permissions (restrict to owner)
chmod 600 .env

# Verify .env is in .gitignore
grep -q "^\.env$" .gitignore && echo "✅ Protected" || echo "❌ Add to .gitignore"

# Never commit tokens
git status  # .env should NOT appear
```

**Secure Storage**:
- Never share `.env` file
- Don't paste tokens in chat/email
- Use secret management for production
- Rotate tokens regularly

---

### Token Rotation

Rotate `JIRA_API_TOKEN` every 90 days:

1. Go to [id.atlassian.com/manage-profile/security/api-tokens](https://id.atlassian.com/manage-profile/security/api-tokens)
2. **Revoke** old token
3. **Create** new token with same label
4. **Copy** new token
5. **Update** `.env` file
6. **Restart** Product Oracle bot
7. **Verify** investigations work

**Immediate Rotation Required If**:
- Token exposed in logs or code
- Suspicious API activity detected
- Team member with access leaves
- Security audit recommends

---

### Access Monitoring

Monitor token usage via Atlassian:
- Go to **Settings → System → Audit log** in Jira
- Filter by API token user
- Review access patterns
- Look for unusual activity

**Red Flags**:
- API calls from unexpected locations
- High volume of requests
- Access to projects outside investigation scope
- Failed authentication attempts

---

### Read-Only Mode Enforcement

Product Oracle enforces read-only access:

```python
# In jira_mcp.py
"READ_ONLY_MODE": os.getenv("JIRA_READ_ONLY_MODE", "true")
```

**What This Prevents**:
- Creating/updating issues
- Adding comments
- Transitioning issue status
- Modifying sprints or boards
- Any write operations to Jira

**Override** (not recommended for autonomous investigations):
```bash
# In .env - only if needed for specific workflows
JIRA_READ_ONLY_MODE=false
```

---

## Part 9: Advanced Features

### Confluence Integration

mcp-atlassian includes Confluence tools (not enabled in Product Oracle by default):
- `confluence_search` - Search Confluence pages
- `confluence_get_page` - Get page content
- Write operations (create/update pages)

**To Enable**: Add Confluence environment variables to `.env`:
```bash
CONFLUENCE_URL=https://your-company.atlassian.net/wiki
CONFLUENCE_USERNAME=your.email@company.com
CONFLUENCE_API_TOKEN=your_confluence_api_token
```

**Note**: Product Oracle focuses on Jira. Confluence support is available but not documented here.

---

### Server/Data Center Deployment

For on-premise Atlassian installations:

**Authentication**: Use Personal Access Token (PAT) instead of API token
```bash
JIRA_URL=https://jira.your-company.com
JIRA_PERSONAL_TOKEN=your_personal_access_token
JIRA_SSL_VERIFY=false  # Only if self-signed certificates
```

**Compatibility**: Jira Server/Data Center 8.14+

---

### Custom Tool Filtering

Limit available tools with `ENABLED_TOOLS`:

```bash
# Only enable specific tools
ENABLED_TOOLS=jira_search,jira_get_issue,jira_get_sprint_issues,jira_get_board_issues
```

**Use Cases**:
- Reduce tool choice complexity for LLM
- Limit access to specific operations
- Improve performance by loading fewer tools

---

## Part 10: Next Steps

After configuring Jira MCP:

1. **Test Integration**: Run investigation requiring Jira data
2. **Configure Other MCP Servers**: 
   - [HUBSPOT.md](./HUBSPOT.md) - CRM integration
   - [GDRIVE.md](./GDRIVE.md) - Document access
   - [SLACK_MCP.md](./SLACK_MCP.md) - Communication analysis
3. **Review Investigation Results**: Check Jira data quality in reports
4. **Monitor Usage**: Review LangSmith traces for optimization

---

## Related Documentation

- [Environment Variables Reference](../../reference/ENV_TEMPLATE.md) - Complete variable guide
- [MCP Overview](./OVERVIEW.md) - Understanding MCP architecture
- [Jira Agent Behavior](../../agents/JIRA_AGENT.md) - Agent investigation patterns
- [Troubleshooting Guide](../../guides/TROUBLESHOOTING.md) - Common issues

---

## External Resources

### mcp-atlassian (Implementation)
- **GitHub Repository**: [sooperset/mcp-atlassian](https://github.com/sooperset/mcp-atlassian)
- **Description**: Open-source MCP server for Atlassian products (Jira & Confluence)
- **License**: MIT License
- **Usage**: Product Oracle uses via PyPI package (`pip install mcp-atlassian`)
- **Documentation**: See repository README for complete feature list

### Official Documentation
- [Jira REST API](https://developer.atlassian.com/cloud/jira/platform/rest/v3/)
- [JQL Query Guide](https://confluence.atlassian.com/jirasoftwarecloud/advanced-searching-764478330.html)
- [Atlassian API Tokens](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/)
- [Model Context Protocol](https://modelcontextprotocol.io)
- [MCP Specification](https://spec.modelcontextprotocol.io)

### Jira API References
- [Search Issues (JQL)](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issue-search/#api-rest-api-3-search-get)
- [Get Issue](https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/#api-rest-api-3-issue-issueidorkey-get)
- [Agile REST API](https://developer.atlassian.com/cloud/jira/software/rest/intro/)
- [Sprint API](https://developer.atlassian.com/cloud/jira/software/rest/api-group-sprint/)

---

*You've successfully configured Jira MCP integration! Product Oracle can now access and analyze Jira project data during investigations.*
