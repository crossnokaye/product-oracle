# Slack App Creation Guide

Step-by-step guide to create the Product Oracle Slack app from manifest.

## Overview

This guide walks through creating the **Product Oracle bot app** - the user-facing interface for investigations.

**Time Required**: 10-15 minutes  
**Prerequisites**: Slack workspace admin access

**Important**: This creates the **bot app** (user-facing). The separate **Slack MCP app** (data reading) is covered in [docs/configuration/mcp-servers/SLACK_MCP.md](../mcp-servers/SLACK_MCP.md).

---

## Before You Start

### Prerequisites Checklist

- [ ] Admin access to Slack workspace
- [ ] Access to [api.slack.com/apps](https://api.slack.com/apps)
- [ ] Project files downloaded (including `product_oracle_slack_manifest.json`)
- [ ] Text editor to copy manifest content

### What You'll Create

By the end of this guide, you'll have:
- ✅ Slack app created with all required permissions
- ✅ Bot User OAuth Token (`SLACK_BOT_TOKEN`)
- ✅ App-Level Token (`SLACK_APP_TOKEN`)
- ✅ Socket Mode enabled

---

## Step 1: Navigate to Slack App Creation

1. Go to [api.slack.com/apps](https://api.slack.com/apps)
2. Sign in to your Slack account
3. Click **"Create New App"**

---

## Step 2: Select "From an app manifest"

You'll see two options:
- **From scratch** - Manual configuration (not recommended)
- **From an app manifest** - Pre-configured setup ✅

Click **"From an app manifest"**

---

## Step 3: Choose Workspace

1. Select the workspace where you want to install Product Oracle
2. Click **"Next"**

**Note**: You must have admin permissions in the selected workspace.

---

## Step 4: Paste Manifest

1. You'll see three tabs: **YAML**, **JSON**, **README**
2. Click the **JSON** tab
3. Open `product_oracle_slack_manifest.json` in your project root
4. Copy the **entire contents**
5. Paste into the JSON editor
6. Click **"Next"**

**Tip**: The manifest pre-configures all permissions, events, and features. See [docs/reference/SLACK_MANIFEST.md](../../reference/SLACK_MANIFEST.md) for complete reference.

---

## Step 5: Review App Summary

Slack will show a summary of what will be created:

**Display Information**:
- Name: Product Oracle (BETA)
- Description: AI-powered product investigation assistant

**Features**:
- Bot user with custom display name
- App Home tab
- Interactive components

**Permissions (Bot Scopes)**:
- 24 bot scopes including `app_mentions:read`, `chat:write`, `files:write`
- Full list in [docs/reference/SLACK_MANIFEST.md](../../reference/SLACK_MANIFEST.md)

**Event Subscriptions**:
- 8 bot events including `app_mention`, `message.channels`, `message.im`

Click **"Create"** to proceed.

---

## Step 6: Obtain Bot User OAuth Token

After creation, you'll be on the app's Basic Information page.

1. In the sidebar, click **"OAuth & Permissions"**
2. Scroll to **"OAuth Tokens"**
3. Click **"Install to Workspace"**
4. Review requested permissions
5. Click **"Allow"**

6. After installation, copy the **"Bot User OAuth Token"**
   - Starts with `xoxb-`
   - This is your `SLACK_BOT_TOKEN`

**Security**: Treat this token as highly sensitive. Never commit to version control.

```bash
# Add to .env file
SLACK_BOT_TOKEN=xoxb-1234567890-1234567890123-abc123def456...
```

---

## Step 7: Enable Socket Mode

Socket Mode allows Product Oracle to connect via WebSocket without requiring a public URL.

1. In the sidebar, click **"Socket Mode"**
2. Toggle **"Enable Socket Mode"** to **ON**

**Why Socket Mode**:
- ✅ No public webhook URLs required
- ✅ Works behind firewalls
- ✅ Simpler deployment (no HTTPS/SSL setup)
- ✅ Real-time bidirectional communication

See [RUNNING_BOT.md](./RUNNING_BOT.md) for complete details.

---

## Step 8: Generate App-Level Token

Socket Mode requires an app-level token with `connections:write` scope.

1. In the sidebar, click **"Basic Information"**
2. Scroll to **"App-Level Tokens"** section
3. Click **"Generate Token and Scopes"**
4. Name the token: `socket-mode-token`
5. Click **"Add Scope"**
6. Select `connections:write`
7. Click **"Generate"**
8. Copy the token immediately (starts with `xapp-`)
   - This is your `SLACK_APP_TOKEN`
   - **Important**: Token only shown once!

```bash
# Add to .env file
SLACK_APP_TOKEN=xapp-1-ABC123-1234567890-abc123def456...
```

---

## Step 9: Customize App (Optional)

### App Icon and Colors

1. Navigate to **"Basic Information"**
2. Scroll to **"Display Information"**
3. Upload custom icon (512x512 PNG recommended)
4. Adjust background color if desired

### App Home Tab

1. Navigate to **"App Home"**
2. Click **"Edit"** in Home Tab section
3. Customize welcome message (optional)

**Note**: The bot code automatically updates the App Home tab with usage instructions when users open it.

---

## Step 10: Verification Checklist

Before proceeding to installation, verify:

- [ ] App created successfully
- [ ] Bot User OAuth Token obtained (`xoxb-...`)
- [ ] App-Level Token obtained (`xapp-...`)
- [ ] Socket Mode enabled
- [ ] Both tokens saved to `.env` file
- [ ] Tokens NOT committed to version control

### Test Token Format

```bash
# Verify token formats
echo $SLACK_BOT_TOKEN    # Should start with xoxb-
echo $SLACK_APP_TOKEN    # Should start with xapp-

# Verify tokens are set
if [[ -z "$SLACK_BOT_TOKEN" ]]; then echo "❌ SLACK_BOT_TOKEN not set"; fi
if [[ -z "$SLACK_APP_TOKEN" ]]; then echo "❌ SLACK_APP_TOKEN not set"; fi
```

---

## Common Issues

### "Missing required scope" Error

**Problem**: Slack reports missing permissions during app creation

**Solution**:
1. Ensure you copied the **entire** manifest JSON
2. Verify no characters were lost during copy/paste
3. Check for JSON syntax errors (use [jsonlint.com](https://jsonlint.com))

---

### "Cannot enable Socket Mode" Error

**Problem**: Socket Mode toggle is grayed out

**Solution**:
1. Ensure app was created from manifest (not from scratch)
2. Check that manifest includes `"socket_mode_enabled": true`
3. Reinstall app if necessary

---

### "Invalid workspace" Warning

**Problem**: Selected workspace doesn't support app installation

**Solution**:
1. Verify you have admin permissions in the workspace
2. Check workspace is not in restricted mode
3. Contact workspace admin for permission escalation

---

### Token Not Showing After Generation

**Problem**: Copied token but it's not working

**Solution**:
1. App-Level Tokens are only shown once at generation
2. If lost, delete the old token and generate a new one
3. Update `.env` with new token
4. Restart Product Oracle bot

---

## Security Best Practices

### Token Storage

```bash
# .env file (never commit this)
SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...

# Verify .env is in .gitignore
grep -q "^\.env$" .gitignore && echo "✅ .env ignored" || echo "❌ Add .env to .gitignore"
```

### Token Rotation

Rotate tokens every 90 days:
1. Generate new token in Slack app settings
2. Update `.env` file
3. Restart Product Oracle bot
4. Delete old token from Slack settings

### Access Control

- Limit app installation to specific channels
- Review app permissions quarterly
- Monitor usage via Slack admin dashboard
- Disable app immediately if token compromised

---

## Next Steps

After completing app creation:

1. **Install App**: [INSTALLATION.md](./INSTALLATION.md) - Install to workspace and test
2. **Run the Bot**: [RUNNING_BOT.md](./RUNNING_BOT.md) - Start and test the bot
3. **Environment Setup**: [docs/reference/ENV_TEMPLATE.md](../../reference/ENV_TEMPLATE.md) - Complete environment variables

---

## Related Documentation

- [Slack App Manifest Reference](../../reference/SLACK_MANIFEST.md) - Complete manifest documentation
- [Environment Variables](../../reference/ENV_TEMPLATE.md) - All required environment variables
- [Running the Bot](./RUNNING_BOT.md) - Deploy and run the bot
- [Installation Guide](./INSTALLATION.md) - Install to workspace

---

## External Resources

- [Slack App Manifests Documentation](https://api.slack.com/reference/manifests)
- [Slack Socket Mode Guide](https://api.slack.com/apis/connections/socket)
- [Slack OAuth Documentation](https://api.slack.com/authentication/oauth-v2)

---

*You've successfully created the Product Oracle Slack app! Proceed to installation to start using it.*
