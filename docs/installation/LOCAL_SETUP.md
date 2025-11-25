# Local Installation Guide

Install Product Oracle on your local machine for development, testing, or individual use.

**Time Required**: 10-15 minutes  
**Difficulty**: Beginner-friendly (copy-paste commands)

---

## Prerequisites

Before starting, complete the [Prerequisites Checklist](../getting-started/PREREQUISITES.md):

- ✅ Python 3.13+ installed
- ✅ uv package manager installed
- ✅ Git installed
- ✅ Anthropic API key ready
- ✅ Account access to HubSpot, Jira, Slack

**Not ready?** → Return to [Prerequisites Guide](../getting-started/PREREQUISITES.md)

---

## Installation Steps

### 1. Clone Repository

```bash
# Clone Product Oracle repository
git clone https://github.com/AsherJN/product-oracle.git

# Navigate to project directory
cd product-oracle

# Verify you're in the right place
ls -la  # Should see: run_slack_bot.py, pyproject.toml, src/, docs/
```

**Expected output**: Repository cloned with project structure visible

**If git clone fails**: Verify Git installation with `git --version`

---

### 2. Create Virtual Environment

```bash
# Create isolated Python environment
uv venv

# Activate virtual environment
source .venv/bin/activate  # macOS/Linux
# OR
.venv\Scripts\activate     # Windows
```

**Verify activation**:
```bash
which python
# Should show: /path/to/product-oracle/.venv/bin/python
```

**What this does**: Isolates Product Oracle's dependencies from your system Python

**Deactivation** (when done): `deactivate`

---

### 3. Install Dependencies

```bash
# Install Product Oracle and all dependencies
uv pip install -e .
```

**Expected output**:
```
Resolved X packages in Y.Zs
Installed X packages in Y.Zs
  + langchain-anthropic
  + langgraph
  + slack-bolt
  [...]
```

**Time**: 30-90 seconds depending on internet speed

**If installation fails**:
- Verify Python version: `python --version` (must be 3.13+)
- Check internet connection
- Try: `uv pip install --upgrade pip`

---

### 4. Configure Environment Variables

#### Create .env File

```bash
# Copy template to create your configuration file
cp docs/reference/.env.example .env
```

**Verify creation**:
```bash
ls -la .env  # Should exist
```

#### Add Required Credentials

Open `.env` in your text editor and add these **required** variables:

```bash
# Required: Anthropic Claude API
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Required: Slack Bot (Socket Mode)
SLACK_BOT_TOKEN=xoxb-your-bot-token-here
SLACK_APP_TOKEN=xapp-your-app-token-here

# Required: HubSpot Integration
HUBSPOT_ACCESS_TOKEN=your_hubspot_private_app_token_here

# Required: Jira Integration
JIRA_API_TOKEN=your_jira_api_token_here
JIRA_EMAIL=your-jira-account@company.com
JIRA_SERVER_URL=https://your-company.atlassian.net

# Required: Slack MCP Server
SLACK_USER_TOKEN=xoxp-your-user-oauth-token-here
```

**Where to get these credentials**:
- **Anthropic API Key**: [console.anthropic.com](https://console.anthropic.com/) → Settings → API Keys
- **Slack Tokens**: Follow [Slack Bot Setup Guide](../configuration/slack-bot/APP_CREATION.md)
- **HubSpot Token**: Follow [HubSpot MCP Guide](../configuration/mcp-servers/HUBSPOT.md)
- **Jira Credentials**: Follow [Jira MCP Guide](../configuration/mcp-servers/JIRA.md)
- **Slack User Token**: Follow [Slack MCP Guide](../configuration/mcp-servers/SLACK_MCP.md)

**Complete environment variable reference**: [ENV_TEMPLATE.md](../reference/ENV_TEMPLATE.md)

#### Optional: LangSmith Observability

For debugging and tracing (recommended for development):

```bash
# Optional: LangSmith tracing
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=product-oracle-v2
LANGCHAIN_API_KEY=your_langsmith_api_key_here
```

**Get LangSmith key**: [smith.langchain.com](https://smith.langchain.com/) (free tier available)

#### Optional: Google Drive Integration

Skip if you don't need document analysis:

```bash
# Optional: Google Drive MCP Server
GDRIVE_SERVICE_ACCOUNT_FILE=/path/to/service-account-key.json
```

**Setup guide**: [Google Drive MCP Configuration](../configuration/mcp-servers/GDRIVE.md)

---

### 5. Verify Installation

#### Quick Health Check

```bash
# Test Python environment
python --version
# Should show: Python 3.13.x

# Test dependencies loaded
python -c "import langchain_anthropic; print('✅ LangChain installed')"
python -c "import langgraph; print('✅ LangGraph installed')"
python -c "import slack_bolt; print('✅ Slack Bolt installed')"
```

**Expected output**: Three ✅ success messages

**If import fails**: Return to Step 3 and reinstall dependencies

#### Verify Environment Variables

```bash
# Check required variables are set
python -c "
import os
from dotenv import load_dotenv
load_dotenv()

required = [
    'ANTHROPIC_API_KEY',
    'SLACK_BOT_TOKEN',
    'SLACK_APP_TOKEN',
    'HUBSPOT_ACCESS_TOKEN',
    'JIRA_API_TOKEN',
    'SLACK_USER_TOKEN'
]

for var in required:
    if os.getenv(var):
        print(f'✅ {var} configured')
    else:
        print(f'❌ {var} MISSING')
"
```

**Expected**: ✅ for all required variables

**If variables missing**: Return to Step 4 and add to `.env` file

---

### 6. Test Basic Functionality

#### Start the Bot (First Run)

```bash
# Run Product Oracle bot
uv run python run_slack_bot.py
```

**Expected output**:
```
============================================================
🚀 Product Oracle Slack Bot Starting...
============================================================
Configuration:
  - Mode: Socket Mode (WebSocket)
  - Bot Token: xoxb-...1234
  - App Token: xapp-...5678
============================================================
⚡ Bot is now running! Press Ctrl+C to stop.
============================================================
✅ Health server listening on http://0.0.0.0:8080
```

**Success indicators**:
- ✅ "⚡ Bot is now running!"
- ✅ No error messages
- ✅ Health server started

**If errors appear**: See [Troubleshooting](#troubleshooting) below

#### Test Health Endpoint

Open a new terminal (keep bot running) and test:

```bash
curl http://localhost:8080/health
```

**Expected**: `{"ok": true}`

**Stop the bot**: Press `Ctrl+C` in the terminal running the bot

---

## Installation Complete ✅

Your Product Oracle installation is ready for configuration and testing!

### Next Steps

**Required Next Steps:**
1. **[Verification Guide](./VERIFICATION.md)** - Test MCP connections and run first investigation
2. **[Slack Bot Configuration](../configuration/slack-bot/APP_CREATION.md)** - If not already completed
3. **[MCP Server Setup](../configuration/mcp-servers/OVERVIEW.md)** - Configure remaining data sources

**Optional But Recommended:**
4. **[Environment Variables Reference](../reference/ENV_TEMPLATE.md)** - Complete configuration options
5. **[Running the Bot](../configuration/slack-bot/RUNNING_BOT.md)** - Production deployment patterns
6. **[LangSmith Setup](../configuration/environment-variables/LANGSMITH.md)** - Enable observability

---

## Troubleshooting

### Import Errors

**Symptom**: `ModuleNotFoundError` when importing packages

**Solutions**:
```bash
# Ensure virtual environment is activated
source .venv/bin/activate

# Reinstall dependencies
uv pip install -e .

# Verify installation
uv pip list | grep langchain
```

---

### Environment Variable Errors

**Symptom**: `KeyError` or "environment variable not set"

**Solutions**:
```bash
# Verify .env file exists
ls -la .env

# Check file contents (tokens will be visible - be careful!)
cat .env

# Test loading
python -c "from dotenv import load_dotenv; load_dotenv(); import os; print(os.getenv('ANTHROPIC_API_KEY')[:10] if os.getenv('ANTHROPIC_API_KEY') else 'NOT SET')"
```

**Common mistakes**:
- ❌ Quotes around values: `ANTHROPIC_API_KEY="sk-..."` (wrong)
- ✅ No quotes: `ANTHROPIC_API_KEY=sk-...` (correct)
- ❌ Spaces: `ANTHROPIC_API_KEY = sk-...` (wrong)
- ✅ No spaces: `ANTHROPIC_API_KEY=sk-...` (correct)

---

### Port Already in Use

**Symptom**: `Address already in use: 8080`

**Solutions**:
```bash
# Find process using port 8080
lsof -i :8080

# Kill the process
kill -9 <PID>

# Or use different port (edit run_slack_bot.py)
```

---

### Slack Connection Failures

**Symptom**: "invalid_auth" or "token_revoked"

**Solutions**:

1. **Verify token format**:
   ```bash
   # Bot token must start with xoxb-
   echo $SLACK_BOT_TOKEN | grep "^xoxb-"
   
   # App token must start with xapp-
   echo $SLACK_APP_TOKEN | grep "^xapp-"
   ```

2. **Regenerate tokens**:
   - Go to [api.slack.com/apps](https://api.slack.com/apps)
   - Select your app
   - Reinstall app for new bot token
   - Generate new app-level token
   - Update `.env` file

3. **Verify Socket Mode enabled**: [APP_CREATION Guide Step 7](../configuration/slack-bot/APP_CREATION.md)

---

### MCP Server Errors

**Symptom**: "MCP server connection failed"

**Solutions**:

1. **HubSpot**: Verify private app token is valid
2. **Jira**: Check API token, email, and server URL are correct
3. **Slack**: Ensure user token (xoxp-) has correct scopes
4. **Google Drive**: Verify service account JSON file path exists

**Detailed troubleshooting**: Each MCP guide has comprehensive troubleshooting sections

---

### Python Version Issues

**Symptom**: "Python 3.13+ required"

**Solutions**:
```bash
# Check current version
python --version

# Use python3.13 explicitly if available
python3.13 --version

# Update uv to use specific version
uv venv --python python3.13
```

**Install Python 3.13**:
- **macOS**: `brew install python@3.13`
- **Ubuntu**: `sudo apt install python3.13`
- **Windows**: Download from [python.org](https://www.python.org/downloads/)

---

## File Locations Reference

**Quick reference for common file locations:**

```
product-oracle/
├── .env                          # Your environment configuration
├── run_slack_bot.py             # Slack bot entry point
├── src/                         # Source code
│   ├── main.py                  # Main graph
│   ├── slack_bot.py             # Slack integration
│   └── agents/                  # Agent implementations
├── docs/                        # Documentation
│   ├── getting-started/         # Overview and prerequisites
│   ├── installation/            # This guide
│   ├── configuration/           # Detailed setup guides
│   └── reference/               # Quick reference docs
└── memory-bank/                 # Project context (for contributors)
```

---

## Understanding Your Installation

### What You Just Installed

**Core Components**:
- ✅ **LangGraph**: Multi-agent orchestration framework
- ✅ **Claude Integration**: Anthropic API for AI reasoning
- ✅ **Slack Bot**: Socket Mode WebSocket connection
- ✅ **MCP Servers**: Integration with business systems

**What Happens When Bot Runs**:
1. Loads environment variables from `.env`
2. Connects to Slack via Socket Mode (WebSocket)
3. Starts health check server on port 8080
4. Waits for @mentions in Slack
5. Executes investigations using LangGraph orchestration

### Security Notes

**Your installation is secure because**:
- ✅ All credentials stored locally in `.env` (not committed to Git)
- ✅ Read-only access to all business systems
- ✅ Socket Mode requires no public endpoints
- ✅ WebSocket connection is outbound-only

**Keep secure**:
- 🔒 Never commit `.env` file to version control
- 🔒 Rotate API keys every 90 days
- 🔒 Use different tokens for dev/prod environments

---

## Getting Help

### If Installation Fails

1. **Check this troubleshooting section** - Common issues covered above
2. **Review Prerequisites** - [Prerequisites Guide](../getting-started/PREREQUISITES.md)
3. **Check environment variables** - [ENV_TEMPLATE Reference](../reference/ENV_TEMPLATE.md)
4. **Read detailed guides** - [Configuration Documentation](../configuration/)
5. **Search GitHub Issues** - [Existing issues](https://github.com/AsherJN/product-oracle/issues)
6. **Open new issue** - [Report problem](https://github.com/AsherJN/product-oracle/issues/new)

### Information to Include in Issue

When asking for help, provide:
- Operating system and version
- Python version (`python --version`)
- Step where installation failed
- Full error message
- Output of `uv pip list` (shows installed packages)

---

## Alternative: Docker Installation

Prefer containers? See [Docker Installation Guide](./DOCKER_SETUP.md)

**Benefits of Docker**:
- Isolated environment
- Consistent across machines
- Production-ready
- Easy scaling

**When to use Docker**:
- Production deployments
- Team-wide installations
- Cloud hosting
- CI/CD pipelines

---

## Related Documentation

**Installation & Setup**:
- [Prerequisites](../getting-started/PREREQUISITES.md) - Requirements checklist
- [Verification Guide](./VERIFICATION.md) - Test installation
- [Docker Setup](./DOCKER_SETUP.md) - Container deployment

**Configuration**:
- [Environment Variables](../reference/ENV_TEMPLATE.md) - Complete reference
- [MCP Servers Overview](../configuration/mcp-servers/OVERVIEW.md) - Data source setup
- [Slack Bot Setup](../configuration/slack-bot/APP_CREATION.md) - Slack app configuration

**Running & Deployment**:
- [Running the Bot](../configuration/slack-bot/RUNNING_BOT.md) - Production deployment
- [Troubleshooting Guide](../guides/TROUBLESHOOTING.md) - Common issues

---

**Installation complete!** → Continue to [Verification Guide](./VERIFICATION.md) to test your setup.
