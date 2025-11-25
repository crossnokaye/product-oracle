# Slack App Manifest Reference

Complete reference for the Product Oracle Slack app manifest used to create the user-facing bot interface.

## Overview

This document details the Slack app manifest (`product_oracle_slack_manifest.json`) used to create the **Product Oracle bot** - the primary user interface for conducting investigations.

**Purpose**: Creates the Slack bot that users interact with via @mentions and DMs  
**Location**: `product_oracle_slack_manifest.json` in project root  
**Usage**: Copy/paste into Slack app creation wizard

**Important Distinction**: This is **different from** the Slack MCP app (`slack_app_mcp.json`). See [Comparison](#two-slack-apps-comparison) below.

---

## Quick Start

### Create Slack App from Manifest

1. Navigate to [api.slack.com/apps](https://api.slack.com/apps)
2. Click **"Create New App"**
3. Select **"From an app manifest"**
4. Choose your workspace
5. Select **YAML** or **JSON** tab
6. Copy contents of `product_oracle_slack_manifest.json` and paste
7. Review permissions and features
8. Click **"Create"**
9. Follow [post-installation steps](#post-installation-checklist)

---

## Complete Manifest with Annotations

```json
{
    "display_information": {
        // App name shown to users in Slack
        "name": "Product Oracle (BETA)",
        
        // Short description (max 140 chars) - appears in app directory
        "description": "(BETA) AI-powered product investigation assistant that gathers insights from HubSpot, Slack, Jira, and Pendo",
        
        // Brand color - appears in app profile
        "background_color": "#1ca621",
        
        // Detailed description shown in app details page
        "long_description": "(BETA) Product Oracle helps product managers conduct comprehensive investigations across business systems. Ask natural language questions and get structured insights with cross-platform analysis."
    },
    
    "features": {
        // App Home tab configuration
        "app_home": {
            "home_tab_enabled": true,           // Enable custom Home tab UI
            "messages_tab_enabled": true,        // Enable direct messages
            "messages_tab_read_only_enabled": false  // Allow bot to respond to DMs
        },
        
        // Bot user configuration
        "bot_user": {
            "display_name": "Product Oracle (BETA)",  // Name shown in conversations
            "always_online": true                      // Show as always online
        }
    },
    
    "oauth_config": {
        "scopes": {
            // USER SCOPES - Granted to individual users who install the app
            "user": [
                "channels:history",  // Read messages in public channels
                "channels:read",     // View basic channel information
                "chat:write",        // Send messages as the installing user
                "files:write",       // Upload files as the installing user
                "groups:history",    // Read messages in private channels
                "im:history"         // Read direct message history
            ],
            
            // BOT SCOPES - Granted to the bot user
            "bot": [
                // Core Bot Functionality
                "app_mentions:read",        // Detect when bot is @mentioned
                "chat:write",               // Send messages as bot
                "chat:write.customize",     // Customize bot message appearance
                "chat:write.public",        // Send messages to channels bot isn't in
                
                // Message Reading
                "channels:history",         // Read message history in public channels
                "channels:read",            // View basic public channel info
                "groups:history",           // Read message history in private channels
                "groups:read",              // View basic private channel info
                "im:history",               // Read direct message history
                "im:read",                  // View basic DM information
                "im:write",                 // Start DM conversations
                "mpim:history",             // Read group DM history
                "mpim:read",                // View group DM information
                "mpim:write",               // Send messages to group DMs
                
                // File Operations
                "files:write",              // Upload PDF reports and files
                "files:read",               // Read file information
                
                // Reactions & Interactivity
                "reactions:read",           // Read message reactions
                "reactions:write",          // Add reactions to messages
                
                // Advanced Features
                "assistant:write",          // Use Slack Assistant features
                "canvases:read"             // Read Slack Canvas content
            ]
        }
    },
    
    "settings": {
        // Event Subscriptions - What events trigger the bot
        "event_subscriptions": {
            // USER EVENTS - Events for user-installed apps
            "user_events": [
                "message.channels",  // New messages in public channels
                "message.groups",    // New messages in private channels
                "message.im"         // New direct messages
            ],
            
            // BOT EVENTS - Events that trigger bot logic
            "bot_events": [
                "app_home_opened",                      // User opens App Home tab
                "app_mention",                          // Bot is @mentioned (PRIMARY TRIGGER)
                "assistant_thread_context_changed",     // Assistant context changes
                "assistant_thread_started",             // New assistant thread
                "message.channels",                     // Messages in public channels
                "message.groups",                       // Messages in private channels
                "message.im",                           // Direct messages to bot
                "message.mpim"                          // Group DM messages
            ]
        },
        
        // Interactivity Settings
        "interactivity": {
            "is_enabled": true,  // Enable interactive components (buttons, modals)
            // Request URL not needed with Socket Mode enabled
            "request_url": "https://your-domain.com/slack/events"
        },
        
        // Deployment Settings
        "org_deploy_enabled": false,      // Organization-wide deployment (Enterprise Grid)
        "socket_mode_enabled": true,      // CRITICAL: Enable Socket Mode (no webhooks needed)
        "token_rotation_enabled": false   // Automatic token rotation
    }
}
```

---

## Manifest Sections Explained

### Display Information

Controls how the app appears to users in Slack.

**Fields**:
- **`name`**: App name (max 35 chars) - appears everywhere the app is shown
- **`description`**: Brief description (max 140 chars) - shown in app directory
- **`background_color`**: Hex color for app avatar background
- **`long_description`**: Detailed description shown in app details page

**Customization**:
```json
{
    "display_information": {
        "name": "Your Organization - Product Oracle",
        "description": "AI investigation assistant for [your team name]",
        "background_color": "#YOUR_BRAND_COLOR",
        "long_description": "Customized description mentioning your specific use cases..."
    }
}
```

---

### Features

Defines what features the app can use.

#### App Home
- **`home_tab_enabled`**: Enable custom Home tab with guidance/documentation
- **`messages_tab_enabled`**: Enable Messages tab (DM interface)
- **`messages_tab_read_only_enabled`**: If false, bot can respond to DMs

**Product Oracle Usage**: 
- Home tab displays user guidance and usage instructions
- Messages tab allows direct investigation requests via DM
- Bot responds to both @mentions (channels) and DMs

#### Bot User
- **`display_name`**: Bot name in conversations (can differ from app name)
- **`always_online`**: Show green "online" indicator (recommended for bots)

---

### OAuth Scopes

Defines what permissions the app requests.

#### User Scopes vs Bot Scopes

**User Scopes**: 
- Granted to **individual users** who install the app
- Actions performed **as the user**
- Rarely used by Product Oracle (installation only)

**Bot Scopes**: 
- Granted to the **bot user**
- Actions performed **as the bot**
- Primary scopes used by Product Oracle

#### Critical Bot Scopes for Product Oracle

| Scope | Purpose | Why Needed |
|-------|---------|------------|
| `app_mentions:read` | Detect @mentions | **PRIMARY TRIGGER** - Enables @ProductOracle invocation |
| `chat:write` | Send messages | Post investigation results and progress updates |
| `files:write` | Upload files | Upload PDF reports for investigations |
| `channels:history` | Read public channels | Access context for thread-based conversations |
| `groups:history` | Read private channels | Support investigations in private channels |
| `im:history` | Read DMs | Support direct message investigations |
| `im:write` | Send DMs | Respond to investigation requests via DM |

#### Scope Security Considerations

**Read-Only Scopes**:
- All `*:history` and `*:read` scopes are read-only
- Bot can view but not modify content
- Aligns with Product Oracle's read-only design philosophy

**Write Scopes**:
- `chat:write*` - Limited to posting messages
- `files:write` - Limited to uploading files
- `reactions:write` - Limited to adding emoji reactions
- **No destructive permissions**: Bot cannot delete, edit, or archive

---

### Event Subscriptions

Defines which Slack events trigger the bot.

#### Primary Event: `app_mention`

**Most Important**: This event fires when someone @mentions the bot.

```
User types: @ProductOracle What are customers saying?
           ↓
Slack fires: app_mention event
           ↓
Product Oracle: Receives query and starts investigation
```

**Why This Matters**: @mention is Product Oracle's primary invocation method.

#### Message Events

Product Oracle subscribes to message events to:
1. **Detect thread replies** - User responses to approval requests
2. **Support DM conversations** - Direct message investigations
3. **Monitor conversation context** - Follow-up questions in threads

**Event Types**:
- `message.channels` - Public channel messages
- `message.groups` - Private channel messages  
- `message.im` - Direct messages
- `message.mpim` - Group direct messages

#### App Home Event

`app_home_opened` fires when user opens the App Home tab:
- Product Oracle displays usage guide
- Shows active investigations
- Provides quick links to documentation

---

### Settings

#### Socket Mode (CRITICAL)

```json
"socket_mode_enabled": true
```

**What is Socket Mode?**
- Real-time WebSocket connection to Slack
- No public webhook URLs required
- Works behind firewalls
- Simpler deployment

**Why Product Oracle Uses Socket Mode**:
- ✅ No exposed HTTP endpoints
- ✅ No SSL certificate management
- ✅ No firewall configuration
- ✅ Works identically locally and in production
- ✅ Real-time bidirectional communication

**Alternative**: Without Socket Mode, you'd need:
- Public HTTPS endpoint with valid SSL
- Webhook URL configuration
- More complex deployment
- Firewall rules

**Related Configuration**:
- Requires `SLACK_APP_TOKEN` environment variable
- App-Level Token needs `connections:write` scope
- See [ENV_TEMPLATE.md](./ENV_TEMPLATE.md) for setup

#### Interactivity

```json
"interactivity": {
    "is_enabled": true,
    "request_url": "https://your-domain.com/slack/events"
}
```

**Purpose**: Enable interactive components (buttons, modals, shortcuts)

**Note**: `request_url` is **ignored when Socket Mode is enabled**. You can leave the placeholder URL.

**Product Oracle Usage**: Enables future interactive features like buttons for quick actions.

---

## Two Slack Apps Comparison

Product Oracle requires **TWO separate Slack apps**:

### 1. Product Oracle Bot (This Manifest)

**File**: `product_oracle_slack_manifest.json`  
**Purpose**: User-facing bot interface  
**Token Type**: Bot token (`xoxb-...`)  
**Environment Variable**: `SLACK_BOT_TOKEN` + `SLACK_APP_TOKEN`

**What it does**:
- Responds to @mentions and DMs
- Posts investigation results
- Uploads PDF reports
- Interactive approvals

**Invocation**: `@ProductOracle what are customers saying?`

---

### 2. Slack MCP Integration (Separate Manifest)

**File**: `slack_app_mcp.json`  
**Purpose**: Backend data integration via MCP server  
**Token Type**: User token (`xoxp-...`)  
**Environment Variable**: `SLACK_MCP_XOXP_TOKEN`

**What it does**:
- Reads Slack messages for analysis
- Searches conversation history
- Extracts team discussions
- Provides data to investigations

**Documentation**: [docs/configuration/mcp-servers/SLACK_MCP.md](../configuration/mcp-servers/SLACK_MCP.md)

---

### Why Two Apps?

**Separation of Concerns**:
- **Bot** (xoxb-) - User interaction and output
- **MCP** (xoxp-) - Data reading and analysis

**Security Benefits**:
- Isolate user-facing permissions from data-reading permissions
- Easier to audit and manage
- Can revoke one without affecting the other

**Technical Benefits**:
- Bot uses Socket Mode (WebSocket)
- MCP uses HTTP requests
- Different authentication patterns

---

## Post-Installation Checklist

After creating the app from this manifest:

### 1. Enable Socket Mode

- [ ] Navigate to **Basic Information**
- [ ] Scroll to **App-Level Tokens**
- [ ] Click **Generate Token and Scopes**
- [ ] Name: `socket-mode-token`
- [ ] Add scope: `connections:write`
- [ ] Copy token (starts with `xapp-`)
- [ ] Save to `.env` as `SLACK_APP_TOKEN`

### 2. Install App to Workspace

- [ ] Navigate to **Install App** in sidebar
- [ ] Click **Install to Workspace**
- [ ] Review requested permissions
- [ ] Click **Allow**
- [ ] Copy **Bot User OAuth Token** (starts with `xoxb-`)
- [ ] Save to `.env` as `SLACK_BOT_TOKEN`

### 3. Customize App Home (Optional)

- [ ] Navigate to **App Home** in sidebar
- [ ] Click **Edit** next to Home Tab section
- [ ] Customize welcome message
- [ ] Add usage instructions
- [ ] Add links to documentation

### 4. Test Installation

```bash
# Verify tokens are set
echo $SLACK_BOT_TOKEN    # Should start with xoxb-
echo $SLACK_APP_TOKEN    # Should start with xapp-

# Run the bot
uv run python run_slack_bot.py

# Expected output:
# ⚡️ Bolt app is running!
# Connected to Socket Mode
```

### 5. Test in Slack

- [ ] Go to Slack workspace
- [ ] In any channel, type: `@ProductOracle hello`
- [ ] Bot should respond with guidance
- [ ] Check App Home tab for welcome message

---

## Customization Options

### Brand Customization

Update these fields to match your organization:

```json
{
    "display_information": {
        "name": "[Your Company] Product Oracle",
        "background_color": "#YOUR_BRAND_COLOR"
    },
    "features": {
        "bot_user": {
            "display_name": "[Your Team] Investigation Bot"
        }
    }
}
```

### Permission Adjustments

**Adding Scopes**:
If you need additional permissions, add to `oauth_config.scopes.bot`:

```json
"bot": [
    // ... existing scopes ...
    "bookmarks:read",  // Read channel bookmarks
    "usergroups:read"  // Read user groups
]
```

**Removing Scopes**:
Only remove scopes you're certain Product Oracle doesn't need. Refer to code to verify usage.

### Deployment Settings

**Organization-Wide Deployment** (Enterprise Grid):
```json
"org_deploy_enabled": true
```

Allows installation across entire Slack Enterprise Grid.

---

## Troubleshooting

### "Missing required scope" Error

**Problem**: Slack reports missing permissions when installing app

**Solution**:
1. Verify manifest includes all scopes from this reference
2. Reinstall app to grant new permissions
3. Check OAuth & Permissions page for granted scopes

---

### "Socket Mode not enabled" Error

**Problem**: Bot can't connect via Socket Mode

**Solution**:
1. Verify `"socket_mode_enabled": true` in manifest
2. Generate App-Level Token with `connections:write` scope
3. Save token to `SLACK_APP_TOKEN` environment variable
4. Restart bot application

---

### "Request URL verification failed" Warning

**Problem**: Slack warns about request URL verification

**Solution**: Ignore this warning when Socket Mode is enabled. The request URL is not used with Socket Mode.

---

### Bot Not Responding to @Mentions

**Problem**: @mentioning bot doesn't trigger investigation

**Symptoms**:
- No response to `@ProductOracle hello`
- App Home tab loads but no interaction works

**Solutions**:
1. **Check event subscription**: Verify `app_mention` is in `bot_events`
2. **Verify scope**: Ensure `app_mentions:read` scope is granted
3. **Check bot running**: Confirm `run_slack_bot.py` is running
4. **Review logs**: Check application logs for errors
5. **Test Socket Mode**: Verify Socket Mode connection is active

---

### Cannot Send Messages to Channel

**Problem**: Bot posts error "channel_not_found" or "not_in_channel"

**Solutions**:
1. Invite bot to channel: `/invite @ProductOracle`
2. Verify `chat:write.public` scope for posting without invite
3. Check bot has been installed to workspace

---

## Security Considerations

### Scope Minimization

**Current Scopes**: Carefully selected for Product Oracle's read-only investigation model

**Before Adding Scopes**: Ask:
- Is this scope absolutely necessary?
- Does it align with read-only principles?
- Can we accomplish the goal with existing scopes?

### Token Security

**Bot Token** (`SLACK_BOT_TOKEN`):
- Treat as highly sensitive
- Has extensive channel and messaging access
- Rotate if exposed

**App Token** (`SLACK_APP_TOKEN`):
- Required for Socket Mode only
- Limited scope: `connections:write`
- Still treat as sensitive

### Access Auditing

**Monitor Bot Activity**:
1. Slack Admin Dashboard → Audit Logs
2. Filter by app name
3. Review channels accessed
4. Monitor file uploads

**Regular Review**:
- Quarterly scope review
- Check channels bot is member of
- Verify only authorized users interact with bot

---

## Version History

**Current Version**: Product Oracle v2.0 (BETA)

**Changes from v1**:
- Added Socket Mode support
- Removed slash command requirement (now uses @mentions)
- Added App Home tab
- Expanded scopes for richer investigations

---

## Next Steps

After installing the Slack app:

1. **Configure Environment Variables**: [ENV_TEMPLATE.md](./ENV_TEMPLATE.md)
2. **Complete Slack Bot Setup**: [docs/configuration/slack-bot/INSTALLATION.md](../configuration/slack-bot/INSTALLATION.md)
3. **Set Up MCP Integration**: Create second Slack app for data reading
4. **Test First Investigation**: Verify complete setup

---

## Related Documentation

- [Environment Variables Reference](./ENV_TEMPLATE.md)
- [Slack Bot Installation Guide](../configuration/slack-bot/INSTALLATION.md)
- [Slack MCP Configuration](../configuration/mcp-servers/SLACK_MCP.md)
- [Getting Started Overview](../getting-started/OVERVIEW.md)
- [Troubleshooting Guide](../guides/TROUBLESHOOTING.md)

---

## External Resources

- [Slack App Manifests](https://api.slack.com/reference/manifests)
- [Slack Bot Token Scopes](https://api.slack.com/scopes)
- [Socket Mode Documentation](https://api.slack.com/apis/connections/socket)
- [Slack API Documentation](https://api.slack.com/)

---

*This manifest creates a secure, fully-featured Slack bot interface for Product Oracle investigations.*
