# Installation Verification Guide

Systematically test your Product Oracle installation to ensure all components are working correctly.

**Time Required**: 5-10 minutes  
**Prerequisites**: Completed [Local Setup](./LOCAL_SETUP.md) or [Docker Setup](./DOCKER_SETUP.md)

---

## Verification Checklist

Use this checklist to track verification progress:

- [ ] Health endpoint responding
- [ ] Environment variables loaded
- [ ] MCP servers connecting
- [ ] Slack bot online
- [ ] DM test successful
- [ ] @mention test successful
- [ ] First investigation complete

---

## 1. Basic Health Check

### Start the Bot

```bash
# Ensure virtual environment is activated (local setup)
source .venv/bin/activate  # macOS/Linux
# OR
.venv\Scripts\activate     # Windows

# Start Product Oracle
uv run python run_slack_bot.py
```

### Verify Startup

Look for successful startup message:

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
- ✅ No error messages
- ✅ "⚡ Bot is now running!"
- ✅ Health server started
- ✅ Bot and App tokens displayed (last 4 digits)

**If startup fails**: See [Troubleshooting](#troubleshooting) section

---

### Test Health Endpoint

Open a **new terminal** (keep bot running) and test the health endpoint:

```bash
curl http://localhost:8080/health
```

**Expected response**: 
```json
{"ok": true}
```

**If health check fails**:
- Verify bot is still running
- Check port 8080 isn't blocked by firewall
- Try `curl http://127.0.0.1:8080/health`

✅ **Checkpoint**: Health endpoint responding

---

## 2. Environment Variables Test

Verify all required environment variables are loaded:

```bash
# In a new terminal, test environment loading
python -c "
import os
from dotenv import load_dotenv
load_dotenv()

# Required variables
required_vars = {
    'ANTHROPIC_API_KEY': 'Claude API',
    'SLACK_BOT_TOKEN': 'Slack Bot',
    'SLACK_APP_TOKEN': 'Slack App',
    'HUBSPOT_ACCESS_TOKEN': 'HubSpot',
    'JIRA_API_TOKEN': 'Jira',
    'JIRA_EMAIL': 'Jira',
    'JIRA_SERVER_URL': 'Jira',
    'SLACK_USER_TOKEN': 'Slack MCP'
}

print('Environment Variables Check:')
print('=' * 50)
all_set = True
for var, service in required_vars.items():
    value = os.getenv(var)
    if value:
        # Show first/last 4 chars for tokens
        if len(value) > 8:
            masked = f'{value[:4]}...{value[-4:]}'
        else:
            masked = '***'
        print(f'✅ {service:15} {var:25} {masked}')
    else:
        print(f'❌ {service:15} {var:25} NOT SET')
        all_set = False

print('=' * 50)
if all_set:
    print('✅ All required variables configured!')
else:
    print('❌ Some variables missing - check .env file')
"
```

**Expected output**: ✅ for all variables

**If variables missing**:
1. Check `.env` file exists: `ls -la .env`
2. Verify file format (no quotes, no spaces around =)
3. Review [ENV_TEMPLATE.md](../reference/ENV_TEMPLATE.md)

✅ **Checkpoint**: All environment variables configured

---

## 3. MCP Server Connectivity

Test each MCP server connection individually.

### Test HubSpot Connection

```bash
# Test HubSpot MCP server
python -c "
import os
from dotenv import load_dotenv
load_dotenv()

token = os.getenv('HUBSPOT_ACCESS_TOKEN')
if token:
    import requests
    headers = {'Authorization': f'Bearer {token}'}
    response = requests.get('https://api.hubapi.com/oauth/v1/access-tokens/' + token.split('-')[0], headers=headers)
    if response.status_code == 200:
        print('✅ HubSpot: Connected successfully')
    else:
        print(f'❌ HubSpot: Connection failed ({response.status_code})')
else:
    print('❌ HubSpot: Token not configured')
"
```

**Expected**: ✅ HubSpot Connected

**If fails**: Review [HubSpot MCP Guide](../configuration/mcp-servers/HUBSPOT.md)

---

### Test Jira Connection

```bash
# Test Jira API connectivity
python -c "
import os
import requests
from dotenv import load_dotenv
load_dotenv()

server = os.getenv('JIRA_SERVER_URL')
email = os.getenv('JIRA_EMAIL')
token = os.getenv('JIRA_API_TOKEN')

if all([server, email, token]):
    try:
        auth = (email, token)
        response = requests.get(f'{server}/rest/api/3/myself', auth=auth)
        if response.status_code == 200:
            user = response.json()
            print(f'✅ Jira: Connected as {user.get(\"displayName\", \"User\")}')
        else:
            print(f'❌ Jira: Connection failed ({response.status_code})')
    except Exception as e:
        print(f'❌ Jira: Connection error - {e}')
else:
    print('❌ Jira: Credentials not configured')
"
```

**Expected**: ✅ Jira Connected

**If fails**: Review [Jira MCP Guide](../configuration/mcp-servers/JIRA.md)

---

### Test Slack MCP Connection

```bash
# Test Slack user token
python -c "
import os
import requests
from dotenv import load_dotenv
load_dotenv()

token = os.getenv('SLACK_USER_TOKEN')
if token:
    headers = {'Authorization': f'Bearer {token}'}
    response = requests.get('https://slack.com/api/auth.test', headers=headers)
    data = response.json()
    if data.get('ok'):
        print(f'✅ Slack MCP: Connected to {data.get(\"team\", \"workspace\")}')
    else:
        print(f'❌ Slack MCP: {data.get(\"error\", \"Connection failed\")}')
else:
    print('❌ Slack MCP: User token not configured')
"
```

**Expected**: ✅ Slack MCP Connected

**If fails**: Review [Slack MCP Guide](../configuration/mcp-servers/SLACK_MCP.md)

---

### Test Google Drive (Optional)

Skip if you haven't configured Google Drive integration.

```bash
# Test Google Drive service account
python -c "
import os
from dotenv import load_dotenv
load_dotenv()

sa_file = os.getenv('GDRIVE_SERVICE_ACCOUNT_FILE')
if sa_file:
    import os.path
    if os.path.exists(sa_file):
        print(f'✅ Google Drive: Service account file found at {sa_file}')
        # Note: Full connection test requires running MCP server
    else:
        print(f'❌ Google Drive: Service account file not found at {sa_file}')
else:
    print('⚠️  Google Drive: Not configured (optional)')
"
```

**Expected**: ✅ or ⚠️ (if not configured)

**If fails**: Review [Google Drive MCP Guide](../configuration/mcp-servers/GDRIVE.md)

---

✅ **Checkpoint**: MCP servers connecting

---

## 4. Slack Bot Tests

Verify Product Oracle responds in Slack.

### Test 1: Check Bot Online Status

1. Open your Slack workspace
2. Look for **Product Oracle (BETA)** in Apps section (left sidebar)
3. Green dot indicates bot is online

**If bot appears offline**:
- Verify bot is running in terminal
- Check for error messages in terminal
- Restart bot: Stop (Ctrl+C) and start again

---

### Test 2: App Home Tab

1. Click **Product Oracle (BETA)** in Apps
2. View **Home** tab

**Expected**: Welcome message with usage instructions and examples

**If blank or error**:
- Check bot scopes include `im:history`
- Review [Slack Bot Installation](../configuration/slack-bot/INSTALLATION.md)

---

### Test 3: Direct Message Test

1. Go to **Product Oracle (BETA)** → **Messages** tab
2. Type: `hello`
3. Send message

**Expected response** (within 1-2 seconds):
```
👋 Hi! I'm Product Oracle, your AI-powered organizational knowledge assistant.

To start an investigation, simply type your question. Examples:
• What are customers saying about our new feature?
• Show me recent support tickets about performance
• What's the status of the Q4 roadmap items?

I'll analyze data from HubSpot, Slack, Jira, and Google Drive to provide comprehensive insights.
```

**If no response**:
- Check terminal for errors
- Verify `SLACK_BOT_TOKEN` starts with `xoxb-`
- Ensure message events are enabled

---

### Test 4: Channel @Mention Test

1. Invite Product Oracle to a test channel:
   - Type `/invite @ProductOracle` in channel
   - OR: Channel settings → Integrations → Add apps

2. In channel, type: `@ProductOracle hello`

**Expected**: Bot responds in a thread with usage instructions

**If no response**:
- Verify bot was successfully invited to channel
- Check `app_mention` event subscription
- Look for error messages in terminal

---

✅ **Checkpoint**: Slack bot responding to messages

---

## 5. First Investigation Test

Run a complete end-to-end investigation to verify full functionality.

### Simple Test Query

In Slack (DM or channel), send:

```
@ProductOracle Test investigation: verify system is working
```

### Expected Investigation Flow

**1. Investigation Start** (immediate):
```
🔍 Starting investigation: Test investigation: verify system is working

[Creates thread]
```

**2. Investigation Plan** (~5-10 seconds):
```
📋 Investigation Plan Review

Investigation Strategy:
• System verification query detected
• Will test basic system functionality
• Minimal data source queries for validation

Data sources to investigate: HubSpot, Slack, Jira

✅ Reply 'approve' to proceed or provide feedback for changes
```

**3. Approve the Plan**:
Reply in thread: `approve`

**4. Agent Execution** (30-90 seconds):
```
⏳ Investigation started. Analyzing your query...

📊 HUBSPOT: Analyzing data...
📊 HUBSPOT: Analysis complete

💬 SLACK: Analyzing data...
💬 SLACK: Analysis complete

🎫 JIRA: Analyzing data...
🎫 JIRA: Analysis complete

📊 Generating comprehensive report...
```

**5. Final Report**:
```
📊 Investigation Complete

[Either inline Slack blocks or PDF attachment depending on size]

✅ Investigation complete! The full report has been uploaded.
```

### Verify Success Indicators

- ✅ Thread created immediately
- ✅ Investigation plan posted
- ✅ Approval workflow triggered
- ✅ Real-time agent updates
- ✅ All configured agents executed
- ✅ Report generated
- ✅ No error messages

---

### Alternative: Full Investigation

For more comprehensive testing, try a real query:

```
@ProductOracle What recent support tickets mention "login" or "authentication"?
```

This will:
- Exercise HubSpot agent (support ticket search)
- Test natural language understanding
- Generate meaningful report

---

✅ **Checkpoint**: Full investigation completed successfully

---

## 6. Verification Complete

### Success Confirmation

If all checkpoints passed:
- ✅ Installation is working correctly
- ✅ All MCP servers connected
- ✅ Slack bot responsive
- ✅ Investigations executing properly

**You're ready to use Product Oracle!**

---

## Next Steps

### Recommended Actions

**1. Team Onboarding** (if applicable):
- Share Slack channel access
- Demonstrate investigation workflow
- Share example queries

**2. Configure Additional MCP Servers** (if skipped):
- [Google Drive Setup](../configuration/mcp-servers/GDRIVE.md) - Document analysis
- Complete MCP configuration for full capabilities

**3. Production Deployment** (for team use):
- Review [Running the Bot Guide](../configuration/slack-bot/RUNNING_BOT.md)
- Set up systemd service or Docker deployment
- Configure monitoring and logging

**4. Customization**:
- [Prompt Customization](../guides/PROMPT_CUSTOMIZATION.md) - Tailor to your organization
- [Context Files](../configuration/CONTEXT_FILES.md) - Add organizational context

**5. Enable Observability** (recommended):
- [LangSmith Setup](../configuration/environment-variables/LANGSMITH.md) - Investigation tracing
- Monitor API costs and usage patterns

---

## Troubleshooting

### Bot Starts But Doesn't Respond

**Symptoms**: 
- Health check passes
- Bot appears online in Slack
- No response to messages

**Solutions**:

1. **Check Event Subscriptions**:
   - Go to [api.slack.com/apps](https://api.slack.com/apps)
   - Select your app → Event Subscriptions
   - Verify `app_mention` and `message.im` are subscribed

2. **Verify Bot Token**:
   ```bash
   echo $SLACK_BOT_TOKEN | grep "^xoxb-" && echo "✅ Valid format" || echo "❌ Invalid"
   ```

3. **Check Scopes**:
   - App must have `app_mentions:read`, `chat:write`, `im:history`
   - Review [Slack App Creation](../configuration/slack-bot/APP_CREATION.md)

4. **Review Terminal Logs**:
   - Look for incoming message events
   - Check for error messages

---

### MCP Connection Failures

**Symptoms**: Investigation starts but agents fail

**Solutions**:

1. **Check Token Validity**:
   - Tokens may have expired
   - Regenerate tokens in respective platforms
   - Update `.env` file

2. **Verify Network Access**:
   ```bash
   # Test external API connectivity
   curl https://api.hubapi.com
   curl https://slack.com/api/api.test
   ```

3. **Check MCP Server Status**:
   - Review terminal logs during investigation
   - Look for specific error messages
   - Consult individual MCP guide troubleshooting sections

---

### Investigation Hangs

**Symptoms**: Investigation starts but never completes

**Solutions**:

1. **Check LangSmith** (if enabled):
   - View trace at smith.langchain.com
   - Identify where execution stopped

2. **Review Agent Logs**:
   - Look for timeout errors
   - Check for rate limiting

3. **Restart Bot**:
   ```bash
   # Stop bot (Ctrl+C)
   # Start fresh
   uv run python run_slack_bot.py
   ```

4. **Simplify Query**:
   - Try simpler test query
   - Isolate problematic agent

---

### No Report Generated

**Symptoms**: Agents complete but no report appears

**Solutions**:

1. **Check File Upload Permissions**:
   - Verify `files:write` scope granted
   - Review [Slack Manifest](../reference/SLACK_MANIFEST.md)

2. **Check Report Phase Errors**:
   - Review terminal logs
   - Look for report generation failures

3. **Test PDF Generation**:
   ```bash
   # Test ReportLab installation
   python -c "import reportlab; print('✅ ReportLab installed')"
   ```

---

### Python Import Errors

**Symptoms**: `ModuleNotFoundError` during startup

**Solutions**:

```bash
# Verify virtual environment activated
which python  # Should show .venv path

# Reinstall dependencies
uv pip install -e .

# Check specific package
uv pip list | grep langchain
```

---

### Permission Errors

**Symptoms**: "403 Forbidden" or "insufficient_scope"

**Solutions**:

1. **Reinstall Slack App**:
   - Go to app settings → Install App
   - Reinstall to workspace
   - Get new bot token

2. **Verify OAuth Scopes**:
   - Check [Slack Manifest](../reference/SLACK_MANIFEST.md)
   - Ensure all required scopes present

3. **Check MCP Server Permissions**:
   - HubSpot: Private app must have read permissions
   - Jira: API token inherits user permissions
   - Slack MCP: User token needs appropriate scopes

---

## Testing Best Practices

### Regular Health Checks

Periodically verify:
```bash
# Health endpoint
curl http://localhost:8080/health

# Environment variables
python -c "from dotenv import load_dotenv; load_dotenv(); import os; print('✅' if os.getenv('ANTHROPIC_API_KEY') else '❌')"

# Bot responsiveness
# Send DM to bot in Slack
```

### Test After Changes

After modifying configuration:
1. Restart bot
2. Test health endpoint
3. Run simple DM test
4. Try investigation if major changes

### Monitor Logs

```bash
# Watch for errors
tail -f slack_bot.log  # If using nohup

# Or monitor terminal
# Keep terminal open while bot runs
```

---

## Verification Metrics

### Successful Installation Indicators

**Startup Metrics**:
- ⏱️ Bot starts in <5 seconds
- ✅ Health server responds immediately
- ✅ No error messages in terminal

**Response Metrics**:
- ⏱️ DM response in <2 seconds
- ⏱️ Investigation plan in <10 seconds
- ⏱️ Full investigation in 1-3 minutes

**Quality Metrics**:
- ✅ All agents execute successfully
- ✅ Report is comprehensive and readable
- ✅ Thread organization is clean

---

## Related Documentation

**Setup Guides**:
- [Local Setup](./LOCAL_SETUP.md) - Installation instructions
- [Docker Setup](./DOCKER_SETUP.md) - Container deployment
- [Prerequisites](../getting-started/PREREQUISITES.md) - Requirements

**Configuration**:
- [MCP Servers Overview](../configuration/mcp-servers/OVERVIEW.md) - Data sources
- [Environment Variables](../reference/ENV_TEMPLATE.md) - Complete reference
- [Slack Bot Setup](../configuration/slack-bot/APP_CREATION.md) - App configuration

**Deployment**:
- [Running the Bot](../configuration/slack-bot/RUNNING_BOT.md) - Production deployment
- [Troubleshooting Guide](../guides/TROUBLESHOOTING.md) - Common issues

---

**Verification complete!** → Your Product Oracle installation is ready for production use.

For deployment to production, continue to [Running the Bot Guide](../configuration/slack-bot/RUNNING_BOT.md).
