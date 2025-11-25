# Environment Variables Reference

Complete reference for all environment variables used by Product Oracle v2.

## Overview

Product Oracle requires several API keys and tokens to integrate with AI services, business platforms, and Slack. This guide provides comprehensive documentation for every environment variable in the `.env` file.

**Location**: `.env` in project root directory  
**Template**: Copy from `.env.example` to get started

---

## Quick Start

```bash
# Copy the template
cp .env.example .env

# Edit with your credentials
nano .env  # or use your preferred editor
```

---

## Environment Variables by Category

### Core AI Services (Required)

#### `ANTHROPIC_API_KEY`

**Purpose**: Enables Claude Sonnet 4 language model integration  
**Required**: ✅ Yes - Product Oracle cannot function without this  
**Format**: `sk-ant-...` (starts with `sk-ant-`)

**How to Obtain**:
1. Create account at [console.anthropic.com](https://console.anthropic.com)
2. Navigate to API Keys section
3. Generate new API key
4. Copy immediately (not shown again)

**Documentation**: [Anthropic API Docs](https://docs.anthropic.com/en/api/getting-started)

**Cost Considerations**:
- Pay-per-use model (no subscription required)
- Claude Sonnet 4: ~$3/million input tokens, ~$15/million output tokens
- Typical investigation: $0.10 - $0.50 depending on complexity
- Budget ~$3-15/month for moderate usage

**Security Note**: Keep this secret! Anyone with this key can make API calls to your Anthropic account.

**Example**:
```bash
ANTHROPIC_API_KEY=sk-ant-api03-abc123def456...
```

---

#### `OPENAI_API_KEY`

**Purpose**: OpenAI integration (currently unused but available for future features)  
**Required**: ❌ No - Not currently used in Product Oracle v2  
**Format**: `sk-...` (starts with `sk-`)

**Status**: Template includes this for future extensibility but system currently uses Claude exclusively.

**Example**:
```bash
OPENAI_API_KEY=sk-abc123def456...
```

---

### LangSmith Observability (Optional but Recommended)

LangSmith provides powerful tracing, debugging, and monitoring capabilities for LangGraph applications.

#### `LANGCHAIN_API_KEY`

**Purpose**: Authenticate with LangSmith tracing service  
**Required**: ❌ Optional - System works without it but loses observability  
**Format**: `ls__...` (starts with `ls__`)

**How to Obtain**:
1. Create account at [smith.langchain.com](https://smith.langchain.com)
2. Navigate to Settings → API Keys
3. Create new API key
4. Copy and store securely

**Benefits of Enabling**:
- **Visual Trace Viewer**: See complete execution flow of investigations
- **Performance Metrics**: Track token usage, latency, cost per investigation
- **Debugging**: Inspect every LLM call with full input/output
- **Error Analysis**: Quickly identify where investigations fail
- **Optimization**: Identify bottlenecks and optimize prompts

**Cost**: Free tier available (sufficient for development and light production use)

**Example**:
```bash
LANGCHAIN_API_KEY=ls__abc123def456...
```

---

#### `LANGCHAIN_TRACING_V2`

**Purpose**: Enable/disable LangSmith tracing  
**Required**: ❌ Optional - Only relevant if using LangSmith  
**Format**: `true` or `false`

**Usage**:
- `true` - Enable tracing (sends data to LangSmith)
- `false` - Disable tracing (no data sent)

**Recommendation**: Set to `true` during development for debugging visibility. Consider enabling in production for monitoring.

**Example**:
```bash
LANGCHAIN_TRACING_V2=true
```

---

#### `LANGCHAIN_PROJECT`

**Purpose**: Organize traces into named projects in LangSmith  
**Required**: ❌ Optional - Only relevant if using LangSmith  
**Format**: String (any project name)

**Usage**: Group investigations by environment, version, or team.

**Examples**:
```bash
# Development environment
LANGCHAIN_PROJECT=product-oracle-v2-dev

# Production environment
LANGCHAIN_PROJECT=product-oracle-v2-prod

# Team-specific
LANGCHAIN_PROJECT=product-oracle-pm-team
```

**Default**: If not specified, traces go to "default" project.

---

### Slack Bot Configuration (Required for Slack Interface)

Product Oracle's primary interface is a Slack bot. These tokens authenticate the bot and enable Socket Mode.

#### `SLACK_BOT_TOKEN`

**Purpose**: Authenticates the Product Oracle Slack bot  
**Required**: ✅ Yes - Required to run the Slack bot interface  
**Format**: `xoxb-...` (starts with `xoxb-`)

**How to Obtain**:
1. Create Slack app using [docs/reference/SLACK_MANIFEST.md](./SLACK_MANIFEST.md)
2. Navigate to **OAuth & Permissions** in app settings
3. Install app to workspace
4. Copy **Bot User OAuth Token** (starts with `xoxb-`)

**Scopes Required**: See [docs/configuration/slack-bot/PERMISSIONS.md](../configuration/slack-bot/PERMISSIONS.md) for complete scope list.

**Security**: This token has significant permissions. Treat as highly sensitive.

**Documentation**: [Slack Bot Tokens](https://api.slack.com/authentication/token-types#bot)

**Example**:
```bash
SLACK_BOT_TOKEN=xoxb-1234567890-1234567890123-abc123def456...
```

---

#### `SLACK_APP_TOKEN`

**Purpose**: Enables Socket Mode for real-time WebSocket connection  
**Required**: ✅ Yes - Required for Socket Mode (recommended deployment method)  
**Format**: `xapp-...` (starts with `xapp-`)

**How to Obtain**:
1. In Slack app settings, go to **Basic Information**
2. Scroll to **App-Level Tokens**
3. Click **Generate Token and Scopes**
4. Add `connections:write` scope
5. Copy the generated token (starts with `xapp-`)

**Why Socket Mode**:
- No public webhook URL required
- Works behind firewalls
- Simpler deployment (no HTTPS setup)
- Real-time bidirectional communication
- Same code works locally and in production

**Alternative**: If not using Socket Mode, you'd need HTTP webhook endpoints and public URLs.

**Documentation**: [Slack Socket Mode](https://api.slack.com/apis/connections/socket)

**Example**:
```bash
SLACK_APP_TOKEN=xapp-1-ABC123-1234567890-abc123def456...
```

---

### External Service Authentication

Product Oracle integrates with multiple business platforms. Each requires authentication.

#### `TAVILY_API_KEY`

**Purpose**: Web search integration via Tavily API  
**Required**: ❌ Optional - Used for web research capabilities  
**Format**: `tvly-...` (format may vary)

**Status**: Currently optional. Some features may require web search capabilities.

**How to Obtain**:
1. Create account at [tavily.com](https://tavily.com)
2. Navigate to API Keys section
3. Generate API key

**Example**:
```bash
TAVILY_API_KEY=tvly-abc123def456...
```

---

#### `HUBSPOT_PRIVATE_APP_ACCESS_TOKEN`

**Purpose**: Read-only access to HubSpot CRM data  
**Required**: ✅ Yes (if using HubSpot Agent)  
**Format**: Alphanumeric token

**How to Obtain**:
1. Navigate to HubSpot Settings → Integrations → Private Apps
2. Click **Create private app**
3. Configure required scopes (see [docs/configuration/mcp-servers/HUBSPOT.md](../configuration/mcp-servers/HUBSPOT.md))
4. Generate and copy access token

**Required Scopes**:
- `crm.objects.contacts.read`
- `crm.objects.companies.read`
- `crm.objects.deals.read`
- `tickets` (read access)
- `crm.schemas.contacts.read`
- Additional scopes as needed for your use case

**Security**: Read-only token reduces risk but still treat as sensitive.

**Documentation**: [HubSpot Private Apps](https://developers.hubspot.com/docs/api/private-apps)

**Example**:
```bash
HUBSPOT_PRIVATE_APP_ACCESS_TOKEN=pat-na1-abc123def456...
```

---

#### `SLACK_MCP_XOXP_TOKEN`

**Purpose**: Authenticate the Slack MCP server (separate from bot token)  
**Required**: ✅ Yes (if using Slack Agent for data analysis)  
**Format**: `xoxp-...` (starts with `xoxp-` - this is a **user token**)

**Important Distinction**:
- `SLACK_BOT_TOKEN` (xoxb-) - For the Product Oracle **bot interface**
- `SLACK_MCP_XOXP_TOKEN` (xoxp-) - For the Slack **MCP data integration**

These are **two different Slack apps** with different purposes:
1. **Product Oracle Bot** (SLACK_BOT_TOKEN) - User-facing bot that receives queries
2. **Slack MCP** (SLACK_MCP_XOXP_TOKEN) - Backend integration for reading Slack data

**How to Obtain**:
1. Create separate Slack app using `slack_app_mcp.json` manifest
2. Configure OAuth scopes (see [docs/configuration/mcp-servers/SLACK_MCP.md](../configuration/mcp-servers/SLACK_MCP.md))
3. Install app to workspace
4. Copy **User OAuth Token** (starts with `xoxp-`)

**Required Scopes**: Extensive read permissions for channels, groups, DMs, search, analytics.

**Security**: This token has broad read access. Treat as highly sensitive.

**Example**:
```bash
SLACK_MCP_XOXP_TOKEN=xoxp-1234567890-1234567890-1234567890-abc123def456...
```

---

### AWS Bedrock Configuration (Production Deployment)

For production deployments on AWS, Product Oracle can use Claude via AWS Bedrock instead of direct Anthropic API.

#### `DEPLOYMENT_ENV`

**Purpose**: Signals which deployment environment is active  
**Required**: ❌ Optional - Auto-detected based on AWS_REGION  
**Format**: `aws` or `local`

**Usage**:
- `aws` - Forces AWS Bedrock mode
- `local` - Forces direct Anthropic API mode
- Not set - Auto-detect based on AWS_REGION presence

**When to Set**:
- Set to `aws` when deploying to AWS infrastructure
- Leave unset for local development

**Example**:
```bash
DEPLOYMENT_ENV=aws
```

---

#### `AWS_REGION`

**Purpose**: Specify AWS region for Bedrock API calls  
**Required**: ❌ Optional - Only needed for AWS Bedrock deployment  
**Format**: AWS region identifier (e.g., `us-east-1`, `us-west-2`)

**Auto-Detection**: If set, system automatically uses AWS Bedrock instead of Anthropic API.

**Recommendation**: Choose region closest to your infrastructure for lower latency.

**Example**:
```bash
AWS_REGION=us-west-2
```

---

#### `BEDROCK_MODEL_ID`

**Purpose**: Specify Claude model ID in AWS Bedrock  
**Required**: ❌ Optional - Has sensible default  
**Format**: Bedrock model identifier

**Default**: `anthropic.claude-3-5-sonnet-20241022-v2:0`

**When to Override**: Only if you want to use a different Claude version available in Bedrock.

**Example**:
```bash
BEDROCK_MODEL_ID=anthropic.claude-3-5-sonnet-20241022-v2:0
```

---

## Complete Annotated Template

Copy this template to `.env` and fill in your values:

```bash
# =============================================================================
# PRODUCT ORACLE v2 - ENVIRONMENT VARIABLES
# =============================================================================

# -----------------------------------------------------------------------------
# CORE AI SERVICES (Required)
# -----------------------------------------------------------------------------

# Anthropic API Key - Required for Claude Sonnet 4 integration
# Obtain at: https://console.anthropic.com
# Cost: ~$3-15/month for moderate usage
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# OpenAI API Key - Currently unused but available for future features
OPENAI_API_KEY=your_openai_api_key_here

# -----------------------------------------------------------------------------
# LANGSMITH OBSERVABILITY (Optional but Recommended)
# -----------------------------------------------------------------------------

# LangSmith API Key - Enables tracing and debugging
# Obtain at: https://smith.langchain.com
# Free tier available for development
LANGCHAIN_API_KEY=your_langsmith_api_key_here

# Enable LangSmith tracing (true/false)
LANGCHAIN_TRACING_V2=true

# LangSmith project name for organizing traces
LANGCHAIN_PROJECT=product-oracle-v2

# -----------------------------------------------------------------------------
# SLACK BOT CONFIGURATION (Required for Slack Interface)
# -----------------------------------------------------------------------------

# Slack Bot Token - Authenticates Product Oracle bot
# Obtain from: OAuth & Permissions after installing app
# Format: xoxb-...
SLACK_BOT_TOKEN=xoxb-your-bot-token-here

# Slack App Token - Enables Socket Mode for real-time connection
# Obtain from: Basic Information → App-Level Tokens
# Format: xapp-...
# Scope required: connections:write
SLACK_APP_TOKEN=xapp-your-app-token-here

# -----------------------------------------------------------------------------
# EXTERNAL SERVICE AUTHENTICATION
# -----------------------------------------------------------------------------

# Tavily API Key - Optional web search integration
TAVILY_API_KEY=your_tavily_api_key_here

# HubSpot Private App Access Token - Required for HubSpot Agent
# Create private app at: Settings → Integrations → Private Apps
# Required scopes: crm.objects.*.read, tickets
HUBSPOT_PRIVATE_APP_ACCESS_TOKEN=your_hubspot_token_here

# Slack MCP User Token - Required for Slack Agent (separate from bot token)
# This is for the Slack MCP integration (different app than main bot)
# Format: xoxp-... (user token, not bot token)
# See: docs/configuration/mcp-servers/SLACK_MCP.md
SLACK_MCP_XOXP_TOKEN=your_slack_xoxp_token_here

# -----------------------------------------------------------------------------
# AWS BEDROCK CONFIGURATION (Optional - Production Deployment)
# -----------------------------------------------------------------------------

# Deployment environment - Set to 'aws' for AWS Bedrock integration
# Leave unset for local development with direct Anthropic API
# DEPLOYMENT_ENV=aws

# AWS Region - Auto-enables Bedrock integration when set
# Choose region closest to your infrastructure
# AWS_REGION=us-west-2

# Bedrock Model ID - Override default Claude model if needed
# Default: anthropic.claude-3-5-sonnet-20241022-v2:0
# BEDROCK_MODEL_ID=anthropic.claude-3-5-sonnet-20241022-v2:0
```

---

## Security Best Practices

### Protecting Credentials

1. **Never Commit `.env`**
   - ✅ `.env` is in `.gitignore` by default
   - ❌ Never commit API keys to version control
   - ✅ Only commit `.env.example` (without real values)

2. **File Permissions**
   ```bash
   # Restrict .env file to owner only
   chmod 600 .env
   ```

3. **Rotation**
   - Rotate API keys regularly (every 90 days recommended)
   - Immediately rotate if exposed or suspected compromise
   - Use separate keys for development and production

4. **Team Sharing**
   - Use secret management tools (AWS Secrets Manager, 1Password, etc.)
   - Never share credentials via email or chat
   - Each team member should have their own development keys

5. **Production Secrets**
   - Use environment-specific secret management
   - AWS: Use AWS Secrets Manager or Parameter Store
   - Kubernetes: Use Kubernetes Secrets
   - Never hardcode production credentials

### Access Control

1. **Principle of Least Privilege**
   - Only grant scopes/permissions actually needed
   - Review permissions quarterly
   - Remove unused integrations

2. **Read-Only Access**
   - Product Oracle is designed for read-only access
   - Never grant write/modify permissions to MCP integrations
   - Audit token scopes regularly

3. **Monitoring**
   - Enable API usage monitoring in each service
   - Set up alerts for unusual usage patterns
   - Review access logs regularly

### Emergency Procedures

**If credentials are exposed:**

1. **Immediate Actions**
   - Revoke compromised tokens immediately
   - Generate new tokens
   - Update `.env` with new values
   - Restart Product Oracle services

2. **Investigation**
   - Check API usage logs for unauthorized access
   - Review recent activities in each service
   - Document incident and lessons learned

3. **Prevention**
   - Review how exposure occurred
   - Update security practices
   - Train team on secure credential handling

---

## Validation Checklist

Before running Product Oracle, verify:

- [ ] `.env` file exists in project root
- [ ] `ANTHROPIC_API_KEY` is set and valid
- [ ] `SLACK_BOT_TOKEN` is set (if using Slack interface)
- [ ] `SLACK_APP_TOKEN` is set (if using Socket Mode)
- [ ] External service tokens set for agents you plan to use
- [ ] File permissions are restrictive (`chmod 600 .env`)
- [ ] `.env` is in `.gitignore`
- [ ] LangSmith configured (optional but recommended)

## Troubleshooting

### "API key is invalid" Errors

**Symptoms**: Authentication failures, "Invalid API key" messages

**Solutions**:
1. Verify no extra spaces or newlines in `.env` values
2. Confirm key wasn't regenerated in service console
3. Check key format (correct prefix: `sk-ant-`, `xoxb-`, etc.)
4. Ensure quotes aren't wrapping values in `.env`

### "Module not found" or Import Errors

**Symptoms**: Python import errors, missing dependencies

**Solutions**:
1. Activate virtual environment: `source .venv/bin/activate`
2. Install dependencies: `uv pip install -e .`
3. Verify Python 3.13+ is being used

### Environment Variables Not Loading

**Symptoms**: Variables are set but code doesn't see them

**Solutions**:
1. Verify `.env` location is project root
2. Restart application after changing `.env`
3. Check for syntax errors in `.env` (no spaces around `=`)
4. Ensure `python-dotenv` is installed

### Socket Mode Connection Failures

**Symptoms**: "Connection refused", "Invalid app token"

**Solutions**:
1. Verify `SLACK_APP_TOKEN` starts with `xapp-`
2. Confirm Socket Mode is enabled in Slack app settings
3. Check `connections:write` scope is granted to app token
4. Restart application after updating tokens

---

## Next Steps

After configuring environment variables:

1. **Verify Installation**: [docs/installation/VERIFICATION.md](../installation/VERIFICATION.md)
2. **Configure MCP Servers**: [docs/configuration/mcp-servers/OVERVIEW.md](../configuration/mcp-servers/OVERVIEW.md)
3. **Set Up Slack Bot**: [docs/configuration/slack-bot/APP_CREATION.md](../configuration/slack-bot/APP_CREATION.md)
4. **Test Investigation**: Run your first investigation to validate setup

---

## Related Documentation

- [Getting Started Overview](../getting-started/OVERVIEW.md)
- [Slack Bot Setup](../configuration/slack-bot/APP_CREATION.md)
- [MCP Server Configuration](../configuration/mcp-servers/OVERVIEW.md)
- [Security Best Practices](../guides/SECURITY.md)
- [Troubleshooting Guide](../guides/TROUBLESHOOTING.md)

---

*This reference ensures secure, correct configuration of Product Oracle v2 across all deployment environments.*
