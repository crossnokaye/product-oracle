# Slack MCP Configuration Guide

Complete guide to configure the Slack MCP (Model Context Protocol) integration for reading Slack data during investigations.

## Overview

**Implementation**: Product Oracle uses the open-source [slack-mcp-server](https://github.com/korotovsky/slack-mcp-server) by korotovsky, which provides standardized MCP protocol integration for Slack's API.

The Slack MCP server enables Product Oracle's Slack Agent to read workspace data during investigations - searching messages, reading threads, and analyzing internal team discussions. This is a **separate integration** from the Product Oracle bot interface.

**Time Required**: 15-20 minutes  
**Prerequisites**: Node.js, Slack workspace admin access

---

## Critical: Two Slack Apps Architecture

Product Oracle uses **TWO separate Slack apps** with different purposes:

| Aspect | **Slack Bot** (User Interface) | **Slack MCP** (Data Reading) |
|--------|-------------------------------|------------------------------|
| **Purpose** | User-facing interface for investigations | Backend data reading during investigations |
| **Token Type** | Bot token (`xoxb-`) | User token (`xoxp-`) |
| **Configuration** | [APP_CREATION.md](../slack-bot/APP_CREATION.md) | This guide (SLACK_MCP.md) |
| **Manifest** | `product_oracle_slack_manifest.json` | `slack_app_mcp.json` |
| **Permissions** | Bot scopes for posting/interacting | Extensive user scopes for reading |
| **Socket Mode** | Yes - for real-time connection | No - uses stdio transport |
| **Usage** | Receives @mentions, posts updates | Provides tools to Slack Agent |
| **Environment Variable** | `SLACK_BOT_TOKEN` | `SLACK_MCP_XOXP_TOKEN` |

**Why Two Apps?**
- **Bot**: User invokes investigations with `@ProductOracle query`
- **MCP**: During investigation, bot uses MCP to search/read Slack data to answer query

---

## Before You Start

### Prerequisites Checklist

- [ ] Node.js 18+ installed (`node --version`)
- [ ] npm available (`npm --version`)
- [ ] Admin access to Slack workspace
- [ ] Bot app already created (see [APP_CREATION.md](../slack-bot/APP_CREATION.md))
- [ ] Access to [api.slack.com/apps](https://api.slack.com/apps)
- [ ] `slack_app_mcp.json` manifest file available

### What You'll Create

By the end of this guide, you'll have:
- ✅ Separate Slack MCP app created with read permissions
- ✅ User OAuth Token (`SLACK_MCP_XOXP_TOKEN`)
- ✅ MCP server running via npx
- ✅ Python client integration configured
- ✅ 5 tools available to Slack Agent

---

## Part 1: Create Slack MCP App

### Step 1: Navigate to Slack App Creation

1. Go to [api.slack.com/apps](https://api.slack.com/apps)
2. Sign in to your Slack account
3. Click **"Create New App"**

**Note**: This creates a NEW app separate from your Product Oracle bot.

---

### Step 2: Select "From an app manifest"

1. Click **"From an app manifest"**
2. This uses the pre-configured `slack_app_mcp.json` manifest

**Important**: Do NOT reuse the bot app. This must be a separate app with different permissions.

---

### Step 3: Choose Workspace

1. Select your Slack workspace
2. Click **"Next"**

**Note**: Use the same workspace where Product Oracle bot is installed.

---

### Step 4: Paste MCP Manifest

1. Click the **JSON** tab in the editor
2. Open `docs/reference/slack_app_mcp.json` from project root
3. Copy the **entire contents**
4. Paste into the JSON editor
5. Click **"Next"**

**Key Differences from Bot Manifest**:
- Extensive **user scopes** for reading data
- Admin scopes for analytics (read-only)
- Search permissions across all message types
- No Socket Mode (uses stdio transport instead)

---

### Step 5: Review App Summary

Slack will show what will be created:

**Display Information**:
- Name: slack-mcp
- Description: Slack MCP to be used by the Product Oracle

**User Scopes** (24 scopes):
- `channels:history`, `channels:read`
- `groups:history`, `groups:read`
- `im:history`, `im:read`
- `mpim:history`, `mpim:read`
- `search:read`, `users:read`
- Admin scopes for analytics (read-only)
- And more...

**Bot Scopes** (21 scopes):
- Additional read permissions for bot context

Click **"Create"** to proceed.

---

### Step 6: Obtain User OAuth Token

This is the **critical step** that differs from bot setup.

1. In the sidebar, click **"OAuth & Permissions"**
2. Click **"Install to Workspace"**
3. Review the extensive read permissions
4. Click **"Allow"**

5. **IMPORTANT**: Copy the **"User OAuth Token"** (NOT the Bot token)
   - Look for token starting with `xoxp-`
   - This is your `SLACK_MCP_XOXP_TOKEN`
   - **Do NOT copy the xoxb- bot token**

**Verification**:
```bash
# Verify token format
echo $SLACK_MCP_XOXP_TOKEN | grep "^xoxp-"
# Should output the token if correct format
```

**Add to .env**:
```bash
# In your .env file
SLACK_MCP_XOXP_TOKEN=xoxp-1234567890-1234567890-1234567890-abc123...
```

---

### Step 7: Customize App (Optional)

1. Navigate to **"Basic Information"**
2. Upload app icon (optional - distinguish from bot)
3. Adjust display name if desired

**Tip**: Use a different icon than the bot to visually distinguish the two apps.

---

### Step 8: Verification Checklist

Before proceeding, verify:

- [ ] MCP app created successfully (separate from bot)
- [ ] User OAuth Token obtained (starts with `xoxp-`)
- [ ] Token saved to `.env` as `SLACK_MCP_XOXP_TOKEN`
- [ ] Token NOT committed to version control
- [ ] Both apps visible in workspace apps list

---

## Part 2: MCP Server Setup

### Understanding the Architecture

Product Oracle wraps the `slack-mcp-server` npm package, which handles:
- MCP protocol communication
- Slack API interactions
- Channel/user ID caching
- Tool provision to Python client

**Flow**:
```
Python Client (slack_mcp.py)
    ↓
Persistent MCP Server Process (npx slack-mcp-server)
    ↓
Slack API (using SLACK_MCP_XOXP_TOKEN)
```

---

### How the Server Works

**Persistent Process**:
- Started automatically when Product Oracle bot launches
- Runs via `npx slack-mcp-server@latest --transport stdio`
- Maintains connection throughout bot lifetime
- Communicates via stdin/stdout (stdio transport)

**Cache Management**:
- Creates `.channels_cache.json` - maps channel names to IDs
- Creates `.users_cache.json` - maps user names to IDs
- Enables name-based queries (e.g., "#general" → "C1234567890")
- Auto-updates as needed

**No Manual Setup Required**:
Product Oracle's `slack_mcp.py` handles:
- Starting the server process
- Managing lifecycle
- Wrapping tools for Python usage
- Cache resolution

---

### Server Initialization

The server initializes when you run the Product Oracle bot:

```bash
# When you start the bot
python run_slack_bot.py

# You'll see MCP initialization logs:
🚀 Slack MCP: Starting persistent server...
📁 Slack MCP: Found channels cache with 150 entries
✅ Slack MCP: Loaded 150 channel mappings
📁 Slack MCP: Found users cache with 100 entries
✅ Slack MCP: Loaded 100 user mappings
✅ Slack MCP: Successfully configured 5 tools with cache bypass
```

---

## Part 3: Available Tools

The Slack MCP server provides 4 tools to the Slack Agent:

### 1. `channels_list`

**Purpose**: List channels in the workspace

**Parameters**:
- `channel_types` (string): Comma-separated types - `public_channel,private_channel,im,mpim`
- `cursor` (optional): Pagination cursor
- `limit` (optional): Max results (1-1000, default 100)

**Example Usage**:
```python
# In Slack Agent
channels = tool_call("channels_list", {
    "channel_types": "public_channel,private_channel",
    "limit": 200
})
```

---

### 2. `conversations_history`

**Purpose**: Get messages from a channel

**Parameters**:
- `channel_id` (string): Channel ID or name (e.g., `C1234567890` or `#general`)
- `limit` (optional): Number of messages (default 10)
- `cursor` (optional): Pagination cursor

**Example Usage**:
```python
# In Slack Agent
messages = tool_call("conversations_history", {
    "channel_id": "#product-feedback",
    "limit": 50
})
```

**Note**: Cache automatically resolves `#product-feedback` → actual channel ID

---

### 3. `conversations_search_messages`

**Purpose**: Search for messages across workspace

**Parameters**:
- `search_query` (string): Search query
- `limit` (optional): Max results (default 20)
- `filter_in_channel` (optional): Limit to specific channel
- `filter_users_from` (optional): Filter by user

**Example Usage**:
```python
# In Slack Agent
results = tool_call("conversations_search_messages", {
    "search_query": "dashboard performance issues",
    "limit": 30,
    "filter_in_channel": "#engineering"
})
```

**Powerful Features**:
- Full-text search across all accessible channels
- Filter by channel or user
- Includes message context and metadata

---

### 4. `conversations_replies`

**Purpose**: Get all replies in a thread

**Parameters**:
- `channel_id` (string): Channel ID or name
- `thread_ts` (string): Thread timestamp
- `limit` (optional): Number of messages (default 10)

**Example Usage**:
```python
# In Slack Agent
thread = tool_call("conversations_replies", {
    "channel_id": "#general",
    "thread_ts": "1234567890.123456",
    "limit": 100
})
```

**Use Case**: Analyze full context of discussions and decisions

---

## Part 4: Python Integration

### How slack_mcp.py Works

**File**: `src/mcp_servers/slack_mcp.py`

**Key Components**:

1. **SlackCacheManager**:
   - Reads `.channels_cache.json` and `.users_cache.json`
   - Provides name → ID resolution
   - Handles channel/user lookup with fallbacks

2. **PersistentSlackMCPServer**:
   - Manages subprocess running `npx slack-mcp-server`
   - Maintains persistent connection
   - Handles MCP protocol communication
   - Thread-safe request/response handling

3. **Tool Wrappers**:
   - Wrap MCP tools as LangChain StructuredTools
   - Provide sync and async interfaces
   - Auto-resolve names to IDs before calling MCP server

**Setup Function**:
```python
# Called by Slack Agent
from src.mcp_servers.slack_mcp import setup_mcp_tools_sync

tools = setup_mcp_tools_sync()
# Returns list of 5 wrapped tools ready for agent use
```

---

### Slack Agent Usage

**File**: `src/agents/slack_agent.py`

The Slack Agent receives these tools and uses them during investigations:

```python
# Agent decides which tool to call based on investigation needs
if "search for messages about X":
    use conversations_search_messages
    
if "read channel history":
    use conversations_history
    
if "analyze thread discussion":
    use conversations_replies
```

**Agent Intelligence**:
- LLM determines which tool(s) to use
- Can chain multiple tool calls
- Builds upon findings from other agents
- Synthesizes Slack data with HubSpot, Jira, etc.

---

## Part 5: Testing & Verification

### Verify MCP Server Starts

```bash
# Start the Product Oracle bot
python run_slack_bot.py

# Look for these success messages:
🚀 Slack MCP: Starting persistent server...
✅ Slack MCP: Server started with cache bypass
✅ Slack MCP: Successfully configured 5 tools with cache bypass
```

**If server fails to start**:
- Check `SLACK_MCP_XOXP_TOKEN` is set in `.env`
- Verify token starts with `xoxp-`
- Confirm Node.js is installed and accessible
- Check npm can download packages

---

### Test Tool Availability

```python
# In Python REPL
from src.mcp_servers.slack_mcp import setup_mcp_tools_sync

tools = setup_mcp_tools_sync()
print(f"Available tools: {len(tools)}")  # Should be 5

# Check tool names
for tool in tools:
    print(f"- {tool.name}")

# Expected output:
# - channels_list
# - conversations_history
# - conversations_search_messages
# - conversations_replies
# - conversations_add_message
```

---

### Test Channel Resolution

```bash
# Verify cache files exist
ls -la .channels_cache.json .users_cache.json

# Check cache contents
head .channels_cache.json

# Should show JSON array of channel objects
```

---

### Test Investigation with Slack Data

```text
In Slack:
@ProductOracle What are the engineering team saying about the new dashboard?

Expected behavior:
1. Bot acknowledges query
2. Brainstorm phase proposes Slack investigation
3. Supervisor calls Slack Agent
4. Slack Agent uses conversations_search_messages
5. Results included in final report
```

---

## Common Issues

### "SLACK_MCP_XOXP_TOKEN not found in environment"

**Problem**: Token not set or incorrectly named

**Solution**:
```bash
# Verify token is set
echo $SLACK_MCP_XOXP_TOKEN

# Check .env file
grep SLACK_MCP_XOXP_TOKEN .env

# Ensure correct format
SLACK_MCP_XOXP_TOKEN=xoxp-...
# NOT: SLACK_MCP_TOKEN (wrong name)
# NOT: SLACK_BOT_TOKEN (different token)
```

---

### "Error: Invalid auth" from MCP Server

**Problem**: Token is invalid or revoked

**Solution**:
1. Go to Slack app settings → OAuth & Permissions
2. Check if app is still installed
3. Regenerate User OAuth Token if needed
4. Update `.env` with new token
5. Restart Product Oracle bot

---

### "Cannot find module 'slack-mcp-server'"

**Problem**: npm package not accessible

**Solution**:
```bash
# Verify Node.js is installed
node --version  # Should be 18+

# Verify npm is available
npm --version

# Test npx access
npx --version

# Try manual installation
npm install -g slack-mcp-server

# Verify npx can find it
npx slack-mcp-server --version
```

---

### Cache Files Missing or Empty

**Problem**: `.channels_cache.json` or `.users_cache.json` not generated

**Solution**:
1. MCP server creates these on first run
2. Delete existing cache files: `rm .channels_cache.json .users_cache.json`
3. Restart Product Oracle bot
4. Wait for cache generation (may take 30-60 seconds for large workspaces)

**Verification**:
```bash
# Check file sizes (should not be empty)
ls -lh .channels_cache.json .users_cache.json

# View contents
cat .channels_cache.json | jq . | head -20
```

---

### "Permission denied" Errors During Investigation

**Problem**: Token lacks required scopes

**Solution**:
1. Check manifest includes all scopes from `slack_app_mcp.json`
2. Reinstall app to workspace to update permissions
3. Verify User OAuth Token (not Bot token) is being used
4. Check token has access to specific channels

**Verify Scopes**:
1. Go to app settings → OAuth & Permissions
2. Check "Scopes" section under User Token Scopes
3. Compare with `slack_app_mcp.json` manifest
4. If missing scopes, update manifest and reinstall

---

### "Channel not found" Errors

**Problem**: Cache doesn't have channel or using wrong name

**Solution**:
```python
# Use channel ID directly if known
channel_id = "C1234567890"

# Or use exact channel name with #
channel_name = "#general"

# Cache handles these formats:
# - "#general" → resolves to ID
# - "general" → resolves to ID
# - "C1234567890" → used directly
```

---

## Security Considerations

### Extensive Read Permissions

The Slack MCP token has **very broad read access**:
- All public channels
- Private channels where app is added
- Direct messages (with user consent)
- Multi-person DMs
- Full message history
- User profiles
- Workspace analytics

**Why This is Necessary**:
Product Oracle needs comprehensive workspace visibility to conduct thorough investigations across all communication channels.

**Risk Mitigation**:
- Token is **read-only** (cannot post, delete, or modify)
- Separate from bot token (limited blast radius if compromised)
- Used only during investigations (not exposed to users)
- No write operations to Slack data

---

### Token Storage Security

```bash
# .env file permissions (restrict to owner)
chmod 600 .env

# Verify .env is in .gitignore
grep -q "^\.env$" .gitignore && echo "✅ Protected" || echo "❌ Add to .gitignore"

# Never commit tokens
git status  # .env should NOT appear if in .gitignore
```

---

### Token Rotation

Rotate `SLACK_MCP_XOXP_TOKEN` every 90 days:

1. Go to app settings → OAuth & Permissions
2. Click "Revoke" on old User OAuth Token
3. Click "Reinstall to Workspace"
4. Copy new User OAuth Token
5. Update `.env` file
6. Restart Product Oracle bot
7. Verify investigations still work

---

### Access Monitoring

Monitor token usage:
- Check Slack app dashboard for API calls
- Review workspace audit logs for unusual access patterns
- Set up alerts for high-volume token usage

**Slack App Management**:
- Settings → View Logs → API activity
- Track which endpoints are being called
- Monitor for errors or rate limits

---

## Next Steps

After configuring Slack MCP:

1. **Test Integration**: Run investigation that requires Slack data
2. **Configure Other MCP Servers**: 
   - [HUBSPOT.md](./HUBSPOT.md) - CRM integration
   - [JIRA.md](./JIRA.md) - Project management
   - [GDRIVE.md](./GDRIVE.md) - Document access
3. **Review Agent Configuration**: [docs/agents/](../../agents/)
4. **Run Complete Investigation**: Test all agents working together

---

## Related Documentation

- [Slack Bot Configuration](../slack-bot/APP_CREATION.md) - Create the bot interface
- [Environment Variables](../../reference/ENV_TEMPLATE.md) - All required variables
- [MCP Overview](./OVERVIEW.md) - Understanding MCP architecture
- [Slack Agent](../../agents/SLACK_AGENT.md) - How agent uses these tools

---

## External Resources

### Slack MCP Server (Implementation)
- **GitHub Repository**: [korotovsky/slack-mcp-server](https://github.com/korotovsky/slack-mcp-server)
- **Description**: Open-source MCP server implementation for Slack API integration
- **License**: Check repository for license details
- **Usage**: Product Oracle uses via `npx slack-mcp-server@latest`
- **Documentation**: See repository README for technical details

### Official Documentation
- [Slack API Documentation](https://api.slack.com)
- [Slack OAuth Guide](https://api.slack.com/authentication/oauth-v2)
- [Slack Token Types](https://api.slack.com/authentication/token-types)
- [Model Context Protocol](https://modelcontextprotocol.io)
- [MCP Specification](https://spec.modelcontextprotocol.io)

### Slack API References
- [conversations.history](https://api.slack.com/methods/conversations.history)
- [conversations.replies](https://api.slack.com/methods/conversations.replies)
- [search.messages](https://api.slack.com/methods/search.messages)
- [conversations.list](https://api.slack.com/methods/conversations.list)

---

*You've successfully configured Slack MCP integration! Product Oracle can now read and analyze Slack data during investigations.*
