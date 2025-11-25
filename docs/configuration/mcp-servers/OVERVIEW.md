# MCP Servers Configuration Overview

Complete overview of Model Context Protocol (MCP) server integrations for Product Oracle v2.

---

## What is MCP?

**Model Context Protocol (MCP)** is an open standard that enables AI systems to securely connect to external data sources and services. MCP provides a standardized way for AI assistants to interact with business systems through a common protocol, ensuring consistent authentication, error handling, and data access patterns.

### Why Product Oracle Uses MCP

Product Oracle leverages MCP to integrate with four critical business platforms:

1. **Standardized Integration**: Single protocol for all external data sources
2. **Security-First Architecture**: Read-only access by default, token-based authentication
3. **Reliable Communication**: Consistent error handling and retry patterns
4. **Agent Flexibility**: Each specialized agent can access relevant tools
5. **Maintainable Code**: Standardized client/server patterns across integrations

### MCP vs Direct API Integration

**Traditional Approach** (Direct API):
```
Agent → Custom API Client → External API
```
- Requires custom integration code for each service
- Inconsistent error handling across services
- Complex authentication patterns to maintain
- Difficult to add new integrations

**MCP Approach**:
```
Agent → MCP Client → MCP Server → External API
```
- Standardized protocol across all services
- Consistent error handling and retries
- Unified authentication patterns
- Easy to add new MCP-compliant servers

### Core MCP Principles

**1. Read-Only by Default**
- MCP servers provide read access for investigation
- Write operations available but disabled in Product Oracle
- Protects data integrity during autonomous investigations

**2. Standardized Communication**
- Server-to-client protocol (stdio transport)
- JSON-RPC message format
- Consistent tool schemas and responses

**3. Async-First with Sync Compatibility**
- MCP tools are async by default
- Product Oracle wraps tools for sync/async compatibility
- Seamless integration with LangGraph agents

---

## MCP Server Comparison

Product Oracle integrates with four MCP servers, each providing access to different business data sources.

### Quick Comparison Table

| Server | Tools | Data Type | Runtime | Auth Method | Time | Key Feature |
|--------|-------|-----------|---------|-------------|------|-------------|
| **[Slack](./SLACK_MCP.md)** | 5 | Team communication | Node.js (NPX) | User OAuth Token | 15-20 min | Two-app architecture |
| **[Jira](./JIRA.md)** | 17 | Project management | Python | API Token | 10-15 min | Read-only mode default |
| **[Google Drive](./GDRIVE.md)** | 3 | Documents & files | Node.js (build) | Service Account | 20-30 min | Automated auth |
| **[HubSpot](./HUBSPOT.md)** | 23 | CRM & customers | Node.js (NPX) | Private App Token | 15-20 min | Most comprehensive |

### Detailed Comparison

#### Slack MCP Server
- **Implementation**: [korotovsky/slack-mcp-server](https://github.com/korotovsky/slack-mcp-server)
- **Purpose**: Read internal team discussions, analyze communication patterns, search messages
- **Tools**: 5 tools (channels_list, conversations_history, conversations_search_messages, conversations_replies, conversations_add_message)
- **Unique Aspect**: Two-app architecture - separate Slack app for bot interface vs MCP data reading
- **Agent**: Slack Agent analyzes team communication, sentiment, discussion patterns
- **Authentication**: User OAuth token (xoxp-) for comprehensive read access
- **Runtime**: Node.js via NPX (npx slack-mcp-server)
- **Cache**: Creates .channels_cache.json and .users_cache.json for name resolution
- **Configuration Guide**: [SLACK_MCP.md](./SLACK_MCP.md)

#### Jira MCP Server
- **Implementation**: [sooperset/mcp-atlassian](https://github.com/sooperset/mcp-atlassian)
- **Purpose**: Access project management data, sprint analysis, issue tracking, backlog examination
- **Tools**: 17 tools organized by category (Search, Project Management, Agile/Scrum, Issue Details, Users & Attachments)
- **Unique Aspect**: Only Python-based MCP server (others are Node.js), read-only mode enforced by default
- **Agent**: Jira Agent investigates development workflows, sprint velocity, issue patterns
- **Authentication**: API token + username + Jira URL
- **Runtime**: Python subprocess (mcp-atlassian package)
- **No Cache**: Simpler than Slack - no channel/user resolution needed
- **Configuration Guide**: [JIRA.md](./JIRA.md)

#### Google Drive MCP Server
- **Implementation**: Anthropic foundation, extended by [isaacphi/mcp-gdrive](https://github.com/isaacphi/mcp-gdrive), enhanced by [AsherJN/mcp-gdrive-service-account](https://github.com/AsherJN/mcp-gdrive-service-account)
- **Purpose**: Access qualitative data - meeting notes, stakeholder interviews, research findings, product context
- **Tools**: 3 read-only tools (gdrive_search, gdrive_read_file, gsheets_read) with advanced filtering
- **Unique Aspect**: Service account authentication (automated, no browser interaction) vs OAuth (personal)
- **Agent**: GDrive Agent seeks strategic context, cross-meeting insights, qualitative research
- **Authentication**: Service account JSON key (stored locally or AWS Secrets Manager)
- **Runtime**: Node.js (requires local build: npm install && npm run build)
- **Enhanced Features**: Content search inside documents, PDF extraction, date filtering, webViewLink URLs
- **Configuration Guide**: [GDRIVE.md](./GDRIVE.md)

#### HubSpot MCP Server
- **Implementation**: [HubSpot official @hubspot/mcp-server](https://www.npmjs.com/package/@hubspot/mcp-server)
- **Purpose**: CRM data investigation - contacts, companies, deals, tickets, customer relationships
- **Tools**: 23 tools across 7 categories (OAuth, Objects, Properties, Associations, Engagements, Workflows, Links)
- **Unique Aspect**: Most comprehensive server, mandatory link generation for all referenced objects
- **Agent**: HubSpot Agent investigates customer data, ticket patterns, CRM relationships
- **Authentication**: Private app access token (account-wide, no OAuth complexity)
- **Runtime**: Node.js via NPX (npx @hubspot/mcp-server)
- **Critical Feature**: Link generation tools for direct HubSpot UI access (transparency requirement)
- **Configuration Guide**: [HUBSPOT.md](./HUBSPOT.md)

---

## Architecture Overview

Understanding how MCP servers integrate with Product Oracle helps with configuration and troubleshooting.

### High-Level Architecture

```
┌─────────────────────────────────────────────────┐
│         Product Oracle (Python)                  │
│                                                  │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐     │
│  │  Slack   │  │   Jira   │  │  GDrive  │ ... │
│  │  Agent   │  │  Agent   │  │  Agent   │     │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘     │
│       │             │              │            │
│  ┌────▼─────────────▼──────────────▼─────┐    │
│  │      MCP Client (Python Wrapper)       │    │
│  └────┬─────────────┬──────────────┬─────┘    │
└───────┼─────────────┼──────────────┼──────────┘
        │             │              │
   ┌────▼────┐   ┌───▼────┐    ┌────▼────┐
   │  Slack  │   │  Jira  │    │ GDrive  │
   │   MCP   │   │  MCP   │    │   MCP   │
   │ Server  │   │ Server │    │ Server  │
   │(Node.js)│   │(Python)│    │(Node.js)│
   └────┬────┘   └───┬────┘    └────┬────┘
        │            │              │
   ┌────▼────┐  ┌───▼────┐    ┌────▼─────┐
   │  Slack  │  │  Jira  │    │  Google  │
   │   API   │  │  API   │    │ Drive API│
   └─────────┘  └────────┘    └──────────┘
```

### Component Breakdown

**1. Specialized Agents**
- Each agent has access to specific MCP tools
- Agents decide which tools to use based on investigation needs
- Can chain multiple tool calls sequentially
- 10 tool call limit per investigation for efficiency

**2. Python MCP Client Wrapper**
```python
# Located in src/mcp_servers/{server}_mcp.py
# Example: slack_mcp.py, jira_mcp.py, gdrive_mcp.py, hubspot_mcp.py

# Key responsibilities:
- Spawn and manage MCP server subprocess
- Handle authentication (tokens, service accounts)
- Wrap async tools for sync/async compatibility
- Provide LangChain StructuredTool interface
```

**3. MCP Server Process**
- Runs as background subprocess during investigations
- Communicates via stdin/stdout (stdio transport)
- Handles external API authentication and requests
- Returns structured JSON responses

**4. External APIs**
- Slack API, Jira API, Google Drive API, HubSpot API
- Authentication handled by MCP server
- Rate limiting and error handling at MCP layer

### Sync/Async Compatibility

MCP tools are async-only by default, but LangGraph's `create_react_agent` expects synchronous tool invocation. Product Oracle bridges this gap:

```python
def create_sync_compatible_tool(async_tool):
    """Wrap async MCP tool for sync/async compatibility"""
    
    def sync_wrapper(**kwargs):
        # For sync contexts (LangGraph agent execution)
        return asyncio.run(async_tool.ainvoke(kwargs))
    
    async def async_wrapper(**kwargs):
        # For async contexts
        return await async_tool.ainvoke(kwargs)
    
    return StructuredTool(
        name=async_tool.name,
        func=sync_wrapper,          # Sync interface
        coroutine=async_wrapper,    # Async interface
        args_schema=input_schema
    )
```

This pattern enables seamless tool usage in both synchronous and asynchronous execution contexts.

---

## Configuration Priority & Order

### Recommended Configuration Sequence

We recommend configuring MCP servers in this order based on dependencies and complexity:

**1. Jira MCP** (Easiest - 10-15 minutes)
- Simplest setup (3 environment variables)
- No app creation required
- Pure API token authentication
- Good first integration to verify MCP architecture
- **Start here**: [JIRA.md](./JIRA.md)

**2. HubSpot MCP** (Medium - 15-20 minutes)
- Simple private app creation
- Single token authentication
- Most comprehensive tool set (23 tools)
- No complex OAuth flows
- **Next**: [HUBSPOT.md](./HUBSPOT.md)

**3. Slack MCP** (Medium - 15-20 minutes)
- Requires understanding two-app architecture
- User OAuth token (separate from bot token)
- Cache file management
- Builds on Slack bot setup knowledge
- **Then**: [SLACK_MCP.md](./SLACK_MCP.md)

**4. Google Drive MCP** (Most Complex - 20-30 minutes)
- Requires GCP project setup
- Service account configuration
- Local MCP server build (npm install && npm run build)
- File sharing with service account
- Most setup steps but most powerful qualitative access
- **Finally**: [GDRIVE.md](./GDRIVE.md)

### Prerequisites for All MCP Servers

Before configuring any MCP server, ensure:

**System Requirements**:
- [ ] Python 3.13+ installed (verified during Product Oracle setup)
- [ ] Node.js 16+ installed (for Slack, GDrive, HubSpot MCP servers)
- [ ] npm available (comes with Node.js)
- [ ] Git installed (for cloning if needed)

**Access Requirements**:
- [ ] Admin or sufficient permissions in each external service
- [ ] Ability to create apps, tokens, or service accounts
- [ ] Access to `.env` file in Product Oracle root directory

**Verification Commands**:
```bash
# Check Python version
python --version  # Should be 3.13+

# Check Node.js version
node --version  # Should be 16.0.0+
npm --version

# Verify .env file exists
ls -la .env  # Should show file in project root
```

### Configuration Checklist

Use this checklist to track your MCP server setup progress:

- [ ] **Jira MCP** configured
  - [ ] API token created
  - [ ] Environment variables added (JIRA_URL, JIRA_USERNAME, JIRA_API_TOKEN)
  - [ ] Tool loading verified (17 tools)
  
- [ ] **HubSpot MCP** configured
  - [ ] Private app created in HubSpot
  - [ ] Required scopes added (crm.objects.*.read)
  - [ ] Access token added to .env (HUBSPOT_PRIVATE_APP_ACCESS_TOKEN)
  - [ ] Tool loading verified (23 tools)
  
- [ ] **Slack MCP** configured
  - [ ] Separate Slack MCP app created (not bot app)
  - [ ] User OAuth token obtained (xoxp-)
  - [ ] Token added to .env (SLACK_MCP_XOXP_TOKEN)
  - [ ] Cache files generated (.channels_cache.json, .users_cache.json)
  - [ ] Tool loading verified (5 tools)
  
- [ ] **Google Drive MCP** configured
  - [ ] GCP project created
  - [ ] Google Drive, Sheets, Docs APIs enabled
  - [ ] Service account created
  - [ ] Service account JSON key downloaded
  - [ ] Files shared with service account email
  - [ ] MCP server built locally (npm install && npm run build)
  - [ ] Tool loading verified (4 tools, 3 used)

---

## Quick Reference

### Environment Variables Summary

```bash
# Jira MCP (3 variables)
JIRA_URL=https://your-company.atlassian.net
JIRA_USERNAME=your.email@company.com
JIRA_API_TOKEN=your_api_token_here

# HubSpot MCP (1 variable)
HUBSPOT_PRIVATE_APP_ACCESS_TOKEN=pat-na1-your-token-here

# Slack MCP (1 variable)
SLACK_MCP_XOXP_TOKEN=xoxp-your-user-token-here

# Google Drive MCP (optional - auto-detected)
GOOGLE_SERVICE_ACCOUNT_JSON=/path/to/service-account.json
GDRIVE_SERVICE_ACCOUNT_SECRET=product-oracle/gdrive-service-account
```

**Note**: Google Drive MCP automatically detects service account credentials from:
1. Local file: `resources/gdrive-service-account.json`
2. AWS Secrets Manager (if deployed to cloud)

### Common Issues & Solutions

**"Tools not loading"**
- Verify environment variables are set correctly
- Check `.env` file is in project root
- Restart Product Oracle bot after .env changes
- Review server-specific troubleshooting sections

**"Authentication failed"**
- Verify tokens haven't been revoked or regenerated
- Check token format matches expected pattern
- Confirm sufficient permissions/scopes
- Test authentication with curl (see individual guides)

**"NPX command not found"**
- Install Node.js 16+ (includes NPM and NPX)
- Verify installation: `node --version` && `npx --version`
- Add Node.js to PATH if needed

**"Permission denied" errors**
- Check file permissions: `chmod 600 .env`
- Verify service account has file access (Google Drive)
- Confirm app has required scopes (HubSpot, Slack)
- Review user permissions in external service

### Security Best Practices

**Token Storage**:
```bash
# Restrict .env permissions
chmod 600 .env

# Verify .env is in .gitignore
grep -q "^\.env$" .gitignore && echo "✅ Protected" || echo "❌ Add to .gitignore"

# Never commit tokens
git status  # .env should NOT appear if properly ignored
```

**Token Rotation**:
- Rotate all tokens every 90 days
- Regenerate immediately if exposure suspected
- Document rotation procedures
- Test new tokens before revoking old ones

**Access Monitoring**:
- Review API usage in external service dashboards
- Monitor for unusual access patterns
- Set up alerts for high-volume usage
- Audit token scopes quarterly

**Read-Only Enforcement**:
- All MCP integrations are read-only by default
- Write operations available but disabled in agents
- No modifications to external data during investigations
- Manual user action required for any data changes

---

## Tool Loading Verification

After configuring MCP servers, verify tools load correctly:

### Python REPL Test

```python
# Test Jira MCP
from src.mcp_servers.jira_mcp import setup_mcp_tools_sync
jira_tools = setup_mcp_tools_sync()
print(f"Jira: {len(jira_tools)} tools")  # Expected: 17

# Test HubSpot MCP
from src.mcp_servers.hubspot_mcp import setup_mcp_tools_sync
hubspot_tools = setup_mcp_tools_sync()
print(f"HubSpot: {len(hubspot_tools)} tools")  # Expected: 23

# Test Slack MCP
from src.mcp_servers.slack_mcp import setup_mcp_tools_sync
slack_tools = setup_mcp_tools_sync()
print(f"Slack: {len(slack_tools)} tools")  # Expected: 5

# Test Google Drive MCP (async)
import asyncio
from src.mcp_servers.gdrive_mcp import setup_mcp_tools
gdrive_tools = asyncio.run(setup_mcp_tools())
print(f"GDrive: {len(gdrive_tools)} tools")  # Expected: 4 (3 used)
```

### Expected Startup Logs

When running Product Oracle bot, you should see:

```
✅ [Jira MCP] Successfully loaded 17 MCP tools
✅ Successfully loaded 17 Jira/Atlassian MCP tools
✅ Wrapped 17 tools for sync compatibility

✅ Loaded 23 HubSpot MCP tools
✅ Wrapped 23 tools for sync compatibility

🚀 Slack MCP: Starting persistent server...
✅ Slack MCP: Successfully configured 5 tools with cache bypass

[Google Drive MCP] Service account file found at: resources/gdrive-service-account.json
✅ Loaded 4 Google Drive MCP tools
```

---

## Next Steps

### Complete Individual Server Configuration

Work through detailed configuration guides in recommended order:

1. **[Jira MCP Configuration](./JIRA.md)** (10-15 minutes)
   - Simplest setup to start with
   - API token creation
   - 17 tools for project management data

2. **[HubSpot MCP Configuration](./HUBSPOT.md)** (15-20 minutes)
   - Private app creation
   - Single token authentication
   - 23 tools for CRM investigation

3. **[Slack MCP Configuration](./SLACK_MCP.md)** (15-20 minutes)
   - Two-app architecture understanding
   - User OAuth token setup
   - 5 tools for communication analysis

4. **[Google Drive MCP Configuration](./GDRIVE.md)** (20-30 minutes)
   - GCP project and service account setup
   - Local MCP server build
   - 3 tools for qualitative data access

### Related Documentation

**Environment & Configuration**:
- [ENV_TEMPLATE.md](../../reference/ENV_TEMPLATE.md) - Complete environment variable reference
- [Environment Variables Overview](../environment-variables/OVERVIEW.md) - Configuration guide

**Getting Started**:
- [Architecture Overview](../../getting-started/ARCHITECTURE.md) - System design and agent workflow
- [Prerequisites](../../getting-started/PREREQUISITES.md) - System requirements

**Advanced Topics**:
- [Security Best Practices](../../guides/SECURITY.md) - Comprehensive security guide
- [Troubleshooting Guide](../../guides/TROUBLESHOOTING.md) - General troubleshooting

### Test Your Integration

After configuring all MCP servers, test the complete integration:

```bash
# Start Product Oracle bot
python run_slack_bot.py

# In Slack, run test investigations:
@ProductOracle What are the high-priority bugs in Jira?
@ProductOracle What support tickets are open in HubSpot?
@ProductOracle Search Slack for discussions about feature X
@ProductOracle Find customer research notes in Google Drive
```

**Expected Behavior**:
- Bot acknowledges query
- Brainstorm phase proposes relevant agent
- Agent uses appropriate MCP tools
- Findings include data from external systems
- Report cites sources with links

---

## Support & Resources

### External MCP Resources

**Model Context Protocol**:
- [MCP Specification](https://modelcontextprotocol.io/) - Official protocol documentation
- [MCP Servers Registry](https://github.com/modelcontextprotocol/servers) - Community MCP servers

**Server Implementations**:
- [Slack MCP Server](https://github.com/korotovsky/slack-mcp-server) - korotovsky implementation
- [Jira MCP Server](https://github.com/sooperset/mcp-atlassian) - sooperset mcp-atlassian
- [Google Drive MCP Server](https://github.com/AsherJN/mcp-gdrive-service-account) - AsherJN service account version
- [HubSpot MCP Server](https://www.npmjs.com/package/@hubspot/mcp-server) - Official HubSpot package

### Product Oracle Support

**Documentation**:
- [Product Oracle README](../../../README.md) - Project overview
- [Getting Started Guide](../../getting-started/OVERVIEW.md) - Setup and installation
- [FAQ](../../reference/FAQ.md) - Frequently asked questions

**Community**:
- GitHub Issues - Bug reports and feature requests
- Documentation contributions welcome

---

## Summary

The MCP server architecture provides Product Oracle with standardized, secure, read-only access to four critical business platforms:

- ✅ **Slack MCP** (5 tools) - Team communication and discussion analysis
- ✅ **Jira MCP** (17 tools) - Project management and development tracking  
- ✅ **Google Drive MCP** (3 tools) - Qualitative research and document access
- ✅ **HubSpot MCP** (23 tools) - CRM data and customer relationship investigation

**Total**: 48 specialized tools across 4 platforms for comprehensive business intelligence.

Each MCP server runs as a background process, handling authentication and API communication while providing standardized tool interfaces to Product Oracle's specialized agents. The read-only architecture ensures data integrity while enabling powerful autonomous investigations.

Follow the configuration guides in the recommended order, starting with Jira MCP for the simplest setup, and progressively adding more complex integrations as needed.

---

*MCP Servers Overview for Product Oracle v2 | Updated: November 22, 2025*
