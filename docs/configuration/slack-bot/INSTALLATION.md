# Slack Bot Installation Guide

Install the Product Oracle bot to your workspace and verify it's ready for use.

## Overview

After creating the Slack app, this guide walks through installing it to your workspace, inviting it to channels, and testing basic functionality.

**Time Required**: 5-10 minutes  
**Prerequisites**: Completed [APP_CREATION.md](./APP_CREATION.md)

---

## Before You Start

### Prerequisites Checklist

- [ ] Slack app created (see [APP_CREATION.md](./APP_CREATION.md))
- [ ] `SLACK_BOT_TOKEN` obtained and saved to `.env`
- [ ] `SLACK_APP_TOKEN` obtained and saved to `.env`
- [ ] Socket Mode enabled in app settings
- [ ] Admin or workspace owner permissions

### Installation Overview

The installation process:
1. **Install app** → Grant permissions to workspace
2. **Invite to channels** → Add bot to relevant channels (optional)
3. **Verify App Home** → Check bot's home tab loads
4. **Test @mentions** → Ensure bot responds to invocations

---

## Step 1: Install App to Workspace

If you haven't already installed the app during app creation:

1. Navigate to [api.slack.com/apps](https://api.slack.com/apps)
2. Select your **Product Oracle** app
3. Click **"OAuth & Permissions"** in sidebar
4. Click **"Install to Workspace"**
5. Review the permissions request
6. Click **"Allow"**

**Success Indicator**: You'll see "✅ Product Oracle has been installed to [Workspace Name]"

---

## Step 2: Locate the Bot in Slack

After installation, the Product Oracle bot appears in your Slack workspace:

1. Open your Slack workspace
2. In the left sidebar, look under **"Apps"**
3. Click on "+ Add apps"
4. Search for **"Product Oracle"** and click **"Open App"**
5. You should see now**"Product Oracle"** added to your apps list in the bottom left corner

**If bot doesn't appear**:
- Refresh Slack (Cmd+R on Mac, Ctrl+R on Windows)
- Check installation completed successfully in Slack API console
- Verify you're in the correct workspace

---

## Step 3: Check App Home Tab

The App Home tab provides users with guidance on using Product Oracle.

1. Click on **Product Oracle** in the Apps section
2. You'll see the **Home** tab by default
3. Verify the welcome message and usage instructions appear

![Product Oracle App Home tab showing welcome message and instructions](../../../resources/docs-imgs/installation_1.png)

**What you should see**:
- 🔮 Welcome header
- How to start investigations (in channels and DMs)
- Example queries
- Investigation workflow explanation

**If Home tab is blank**:
- Bot may not be running yet (see [RUNNING_BOT.md](./RUNNING_BOT.md))
- Static manifest content should display
- Dynamic content appears once bot runs

---

## Step 4: Invite Bot to Channels (Optional)

Product Oracle can be invited to specific channels where you want to conduct investigations.

### Why Invite to Channels?

- **@mention anywhere**: Bot can respond to @mentions even without being in the channel (if `chat:write.public` scope enabled)
- **Thread visibility**: Being in the channel allows bot to better track thread context
- **Team visibility**: Shows team members the bot is available

### How to Invite

**Method 1: Using /invite command**

1. Go to a channel (e.g., `#product-management`)
2. Type: `/invite @ProductOracle`
3. Press Enter

![Channel with /invite command typed](../../../resources/docs-imgs/installation_2.png)

**Method 2: Using channel settings**

1. Click the channel name at the top
2. Select **"Integrations"** tab
3. Click **"Add apps"**
4. Search for **"Product Oracle"**
5. Click **"Add"**

![Channel integrations page with Add apps option](../../../resources/docs-imgs/installation_3.png)

**Recommended Channels**:
- Product management channels
- Feature discussion channels
- Customer feedback channels
- Team stand-up channels

---

## Step 5: Test DM Functionality

Product Oracle works in direct messages without requiring the bot to be in any channel.

1. Click **Product Oracle** in the Apps section (or find it in your DMs)
2. Switch to the **"Messages"** tab
3. Type a test message: `Hello`

**Expected Behavior**:
- Bot should respond with a DM and initialize its own in-thread investigation
- Confirmation that bot is listening

**If bot doesn't respond**:
- Bot may not be running (see [RUNNING_BOT.md](./RUNNING_BOT.md))
- Check tokens and Socket Mode configuration

---

## Step 6: Test @Mention Invocation

Test the primary invocation method - @mentioning the bot in a channel.

1. Go to a test channel (create `#test-product-oracle` if needed)
2. Type: `@ProductOracle hello`
3. Press Enter

**Expected Behavior**:
- Bot creates a thread response

**If bot doesn't respond**:
- Bot may not be running (see [RUNNING_BOT.md](./RUNNING_BOT.md))
- Verify scopes and events (see [APP_CREATION](./APP_CREATION.md))

---

## Step 7: Verify Permissions

Ensure all required permissions are properly configured.

### Check Bot Scopes

1. Go to [api.slack.com/apps](https://api.slack.com/apps)
2. Select **Product Oracle** app
3. Click **"OAuth & Permissions"**
4. Scroll to **"Scopes"** → **"Bot Token Scopes"**

**Critical scopes to verify**:
- ✅ `app_mentions:read` - Detect @mentions
- ✅ `chat:write` - Send messages
- ✅ `chat:write.public` - Post to channels bot isn't in
- ✅ `files:write` - Upload PDF reports
- ✅ `channels:history` - Read channel history
- ✅ `im:history` - Read DM history
- ✅ `im:write` - Send DMs

Full list in [docs/reference/SLACK_MANIFEST.md](../../reference/SLACK_MANIFEST.md)

### Check Event Subscriptions

1. In sidebar, click **"Event Subscriptions"**
2. Verify **"Enable Events"** is **ON**
3. Scroll to **"Subscribe to bot events"**

**Critical events to verify**:
- ✅ `app_mention` - Bot @mentions
- ✅ `message.channels` - Channel messages
- ✅ `message.groups` - Private channel messages
- ✅ `message.im` - Direct messages

---

## Verification Checklist

Before proceeding to run the bot, verify:

- [ ] App installed to workspace successfully
- [ ] Bot appears in Apps section of Slack
- [ ] App Home tab loads and displays content
- [ ] Bot invited to test channel(s)
- [ ] DM conversation started with bot
- [ ] @mention test message sent
- [ ] All critical bot scopes present
- [ ] All critical events subscribed
- [ ] `SLACK_BOT_TOKEN` saved to `.env`
- [ ] `SLACK_APP_TOKEN` saved to `.env`

---

## Common Issues

### Bot Not Appearing in Apps Section

**Problem**: Product Oracle doesn't show up in Slack's Apps list

**Solution**:
1. Refresh Slack (Cmd+R or Ctrl+R)
2. Verify installation completed in Slack API console
3. Check you're in the correct workspace
4. Try logging out and back into Slack

---

### Cannot Invite Bot to Channel

**Problem**: `/invite @ProductOracle` command fails

**Solution**:
1. Ensure bot is installed to workspace
2. Check you have permission to add apps to the channel
3. Verify bot name matches (case-sensitive)
4. Try using channel settings → Integrations → Add apps method

---

### App Home Tab Shows Error

**Problem**: App Home displays error message instead of content

**Solution**:
1. Check bot is running (see [RUNNING_BOT.md](./RUNNING_BOT.md))
2. Verify `app_home_opened` event is subscribed
3. Review bot logs for errors

---

### Bot Doesn't Respond to @Mentions

**Problem**: @mentioning bot produces no response

**Solutions**:

**Bot not running**:
- Start the bot (see [RUNNING_BOT.md](./RUNNING_BOT.md))

**Missing scope**:
- Verify `app_mentions:read` scope is granted
- Reinstall app if scope is missing

**Missing event subscription**:
- Check `app_mention` event is subscribed
- Enable Event Subscriptions if disabled

**Socket Mode not enabled**:
- Verify Socket Mode toggle is ON
- Check `SLACK_APP_TOKEN` is set correctly

---

### "Channel Not Found" Error

**Problem**: Bot responds but says it can't access channel

**Solution**:
1. Invite bot to the channel: `/invite @ProductOracle`
2. Or ensure `chat:write.public` scope is granted
3. Verify channel permissions allow apps

---

### Permission Denied Errors

**Problem**: Bot installed but can't perform certain actions

**Solution**:
1. Review [SLACK_MANIFEST.md](../../reference/SLACK_MANIFEST.md) for scopes
2. Add missing scopes in OAuth & Permissions
3. **Reinstall app** to grant permissions
4. Restart bot

---

## Security Considerations

### Channel Access

**Best Practice**: Only invite bot to channels where investigations are needed

**Why**:
- Reduces bot's data access footprint
- Limits exposure if token compromised
- Makes usage more intentional

**Recommendation**:
- Start with 1-2 test channels
- Expand to production channels after validation

### DM Privacy

**Important**: Bot can read DM history when users message it

**Privacy Note**:
- Only DMs sent directly to the bot
- Not DMs between other users
- Users should avoid sharing sensitive data via DM investigations

### Workspace-Wide Installation

Product Oracle is installed **workspace-wide** but:
- Can only read channels it's invited to
- Cannot read private channels unless invited
- Cannot read other users' DMs

---

## Multi-Workspace Setup

If you need Product Oracle in multiple workspaces:

### Option 1: Separate Apps (Recommended)

Create a separate Slack app for each workspace:
- Pros: Isolated permissions, easier to manage
- Cons: Duplicate setup process

### Option 2: Organization-Wide Deployment

For Slack Enterprise Grid:
1. Enable `org_deploy_enabled` in manifest
2. Deploy to organization
3. Manage centrally

See [Slack Org-Wide App Deployment](https://api.slack.com/enterprise/apps) for details.

---

## Customization Options

### App Display Name

Change the bot's display name:
1. Go to **Basic Information**
2. Scroll to **Display Information**
3. Update **App Name**
4. Click **Save Changes**
5. Users will see new name after refresh

### App Description

Update the description:
1. Edit `product_oracle_slack_manifest.json`
2. Update `display_information.description`
3. Reapply manifest or manually update in **Basic Information**

### Bot Display Name

Change how bot appears in conversations:
1. Go to **App Home**
2. Edit **Bot User Display Name**
3. Save changes

**Note**: This is separate from App Name and appears in message headers

---

## Next Steps

After installation:

1. **Run the Bot**: [RUNNING_BOT.md](./RUNNING_BOT.md) - Start Product Oracle
2. **First Investigation**: Test with real query
3. **Team Onboarding**: Share usage guide

---

## Related Documentation

- [App Creation Guide](./APP_CREATION.md) - Create the Slack app
- [Running the Bot](./RUNNING_BOT.md) - Deploy and run
- [Environment Variables](../../reference/ENV_TEMPLATE.md) - Complete config
- [Slack Manifest Reference](../../reference/SLACK_MANIFEST.md) - Permissions and settings

---

## External Resources

- [Slack App Installation](https://api.slack.com/start/building/bolt-python#installing)
- [Slack Bot Users](https://api.slack.com/bot-users)
- [Slack App Home](https://api.slack.com/surfaces/tabs/using)

---

*Your Product Oracle bot is now installed! Next step: Run the bot.*
