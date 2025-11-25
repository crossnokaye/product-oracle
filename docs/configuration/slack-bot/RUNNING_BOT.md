# Running the Product Oracle Bot

Deploy and run the Product Oracle Slack bot locally or in production.

## Overview

This guide covers running the bot, testing functionality, and deploying to production.

**Time Required**: 10-15 minutes  
**Prerequisites**: 
- Completed [APP_CREATION.md](./APP_CREATION.md)
- Completed [INSTALLATION.md](./INSTALLATION.md)
- All environment variables configured

---

## Prerequisites Checklist

Before running the bot:

- [ ] Python 3.13+ installed
- [ ] Project dependencies installed (`uv sync`)
- [ ] `.env` file exists with all required tokens
- [ ] Socket Mode enabled (from APP_CREATION guide)
- [ ] App installed to workspace

**Quick Environment Check**:

```bash
# Verify required variables are set
grep SLACK_BOT_TOKEN .env    # Should start with xoxb-
grep SLACK_APP_TOKEN .env    # Should start with xapp-
grep ANTHROPIC_API_KEY .env

# Test token formats
echo $SLACK_BOT_TOKEN | grep -q "^xoxb-" && echo "✅ Bot token" || echo "❌ Invalid"
echo $SLACK_APP_TOKEN | grep -q "^xapp-" && echo "✅ App token" || echo "❌ Invalid"
```

**If tokens are missing**: Return to [APP_CREATION.md](./APP_CREATION.md)  
**If environment variables need setup**: See [docs/reference/ENV_TEMPLATE.md](../../reference/ENV_TEMPLATE.md)

---

## Running Locally

### Start the Bot

```bash
# Navigate to project directory
cd /path/to/product-oracle

# Run with uv (recommended)
uv run python run_slack_bot.py

# Or with standard Python
python run_slack_bot.py
```

![Terminal showing bot startup](../../../resources/docs-imgs/running_bot_1.png)

---

### Verify Startup

Successful startup shows:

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

**What this means**:
- **Socket Mode (WebSocket)** - Using WebSocket connection (no webhooks needed)
- **Bot/App Token** - Last 4 digits confirm tokens loaded correctly
- **⚡ Bot is now running** - Successfully connected to Slack
- **Health server** - HTTP endpoint for monitoring at port 8080

---

## Testing the Bot

### Test 1: App Home Tab

1. Open Slack workspace
2. Click **Product Oracle (BETA)** in Apps section
3. Verify **Home** tab displays welcome message

**Expected**: Dynamic content with usage instructions and examples

**If blank**: Check bot is running and review terminal logs

---

### Test 2: DM Message

1. Go to **Product Oracle (BETA)** → **Messages** tab
2. Type: `hello`

**Expected**: Bot responds within 1-2 seconds with usage guidance

**If no response**:
- Check terminal for errors
- Verify `SLACK_BOT_TOKEN` is correct
- Ensure bot process is still running

---

### Test 3: @Mention in Channel

1. In a test channel, type: `@ProductOracle hello`

**Expected**: Bot creates thread with usage instructions

**If no response**:
- Verify `app_mentions:read` scope granted ([APP_CREATION](./APP_CREATION.md))
- Check `app_mention` event subscribed
- Review terminal logs for incoming events

---

### Test 4: Full Investigation

Run complete investigation to verify end-to-end:

```
@ProductOracle What are customers saying about our dashboard?
```

**Expected flow**:
1. ✅ Thread created
2. ✅ Investigation plan posted
3. ✅ Awaits your approval
4. ✅ Agents execute sequentially
5. ✅ PDF report uploaded
6. ✅ Investigation complete

![Complete investigation thread](../../../resources/docs-imgs/running_bot_2.png)

---

## Production Deployment

### Background Service (systemd)

**Recommended for Linux servers**

Create `/etc/systemd/system/product-oracle.service`:

```ini
[Unit]
Description=Product Oracle Slack Bot
After=network.target

[Service]
Type=simple
User=your-user
WorkingDirectory=/path/to/product-oracle
Environment="PATH=/path/to/.venv/bin:/usr/local/bin:/usr/bin:/bin"
ExecStart=/path/to/.venv/bin/python run_slack_bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**Enable and start**:

```bash
sudo systemctl daemon-reload
sudo systemctl enable product-oracle
sudo systemctl start product-oracle

# Check status
sudo systemctl status product-oracle

# View logs
sudo journalctl -u product-oracle -f
```

---

### Docker Deployment

**Build and run**:

```bash
# Build image
docker build -t product-oracle:latest .

# Run container
docker run -d \
  --name product-oracle \
  --env-file .env \
  --restart unless-stopped \
  product-oracle:latest

# View logs
docker logs -f product-oracle
```

**Using Docker Compose**:

```bash
docker-compose up -d
```

**Complete guide**: [docs/installation/DOCKER_SETUP.md](../../installation/DOCKER_SETUP.md)

---

### Simple Background Process

**For development/testing**:

```bash
nohup uv run python run_slack_bot.py > slack_bot.log 2>&1 &

# View logs
tail -f slack_bot.log
```

---

## Monitoring

### Health Endpoint

Product Oracle exposes HTTP health check:

```bash
curl http://localhost:8080/health
# Response: {"ok": true}
```

**Use for**:
- Kubernetes liveness probes
- Load balancer health checks
- Monitoring systems (Prometheus, Datadog)

---

### Logging

**Real-time logs**:

```bash
# Foreground (terminal)
# Logs appear automatically

# Systemd
sudo journalctl -u product-oracle -f

# Docker
docker logs -f product-oracle

# nohup
tail -f slack_bot.log
```

**Adjust log level** in `run_slack_bot.py`:

```python
# Default: INFO
logging.basicConfig(level=logging.INFO)

# Debug mode
logging.basicConfig(level=logging.DEBUG)

# Production (less verbose)
logging.basicConfig(level=logging.WARNING)
```

---

## Common Issues

### "Invalid Token" Error

**Symptom**: Bot fails with "invalid_auth" or "token_revoked"

**Solutions**:

1. **Check token format**:
   ```bash
   echo $SLACK_BOT_TOKEN | grep "^xoxb-" || echo "❌ Wrong format"
   ```

2. **Verify no quotes in .env**:
   ```bash
   # Correct
   SLACK_BOT_TOKEN=xoxb-...
   
   # Wrong
   SLACK_BOT_TOKEN="xoxb-..."
   ```

3. **Regenerate tokens**:
   - Reinstall app for new bot token
   - Generate new app-level token
   - Update `.env` and restart

---

### "Connection Refused" Error

**Symptom**: Can't establish connection to Slack

**Solutions**:

1. Verify Socket Mode enabled ([APP_CREATION Step 7](./APP_CREATION.md#step-7-enable-socket-mode))
2. Check app token has `connections:write` scope
3. Test network connectivity: `curl https://slack.com/api/api.test`
4. Allow outbound HTTPS (443) in firewall

---

### Bot Not Responding

**Symptom**: No response to @mentions or DMs

**Debug checklist**:

1. **Check logs** - Look for errors or incoming events
2. **Verify scopes** - Ensure `app_mentions:read` granted
3. **Check events** - Confirm `app_mention` subscribed
4. **Test DM vs @mention** - Isolate issue type

**If DMs work but @mentions don't**: Event subscription issue  
**If neither work**: Connection or token issue

---

### High Memory Usage

**Solutions**:

1. **Monitor usage**: `ps aux | grep python`
2. **Enable auto-restart**: Use systemd or Docker restart policies
3. **Check investigation sizes**: Review LangSmith traces

---

### Bot Crashes

**Solutions**:

1. Check logs for Python exceptions
2. Verify dependencies: `uv sync`
3. Check system resources (memory, disk)
4. Enable auto-restart in deployment

---

### Module Not Found

**Solution**:

```bash
# Reinstall dependencies
uv sync

# Verify environment
which python  # Should point to .venv

# Check Python version
python --version  # Should be 3.13+
```

---

## Performance Optimization

### Resource Monitoring

```bash
# CPU and memory
top -p $(pgrep -f run_slack_bot)

# Network connections
netstat -an | grep ESTABLISHED | grep slack

# File descriptors
lsof -p $(pgrep -f run_slack_bot)
```

### Connection Features

Product Oracle's Socket Mode connection includes:
- Automatic reconnection on disconnect
- Exponential backoff for retries
- Thread-safe concurrent investigation handling
- AsyncIO-based architecture

---

## Security Considerations

### Token Security

**Best practices**:
- Store in `.env` (never commit)
- Use secret management in production (AWS Secrets Manager, Kubernetes Secrets)
- Rotate every 90 days
- Monitor for suspicious activity

### Network Security

**Socket Mode benefits**:
- ✅ No public endpoints
- ✅ No SSL certificate management
- ✅ Outbound-only traffic
- ✅ Firewall-friendly

**Still required**:
- Secure token storage
- Server access control
- Network monitoring

---

## Environment-Specific Setup

Use different `.env` files per environment:

```bash
# Development
cp .env.example .env.dev
# Edit with dev credentials

# Production  
cp .env.example .env.prod
# Edit with prod credentials

# Run specific environment
export ENV_FILE=.env.prod
uv run python run_slack_bot.py
```

---

## Next Steps

After bot is running:

1. **Test Real Investigation** - Try actual investigation queries
2. **Team Onboarding** - Share usage guide
3. **Monitor Performance** - Track success rates
4. **Configure MCP Servers** - Enable additional data sources
5. **Production Deployment** - Move to stable environment

---

## Related Documentation

- [App Creation](./APP_CREATION.md) - Create Slack app and enable Socket Mode
- [Installation](./INSTALLATION.md) - Install to workspace
- [Environment Variables](../../reference/ENV_TEMPLATE.md) - Complete configuration
- [Slack Manifest Reference](../../reference/SLACK_MANIFEST.md) - Permissions and settings
- [Docker Setup](../../installation/DOCKER_SETUP.md) - Container deployment
- [Troubleshooting](../../guides/TROUBLESHOOTING.md) - General troubleshooting

---

## External Resources

- [Slack Socket Mode](https://api.slack.com/apis/connections/socket)
- [Slack Bolt for Python](https://slack.dev/bolt-python/concepts)

---

*Your Product Oracle bot is running! Start investigating with @ProductOracle.*
