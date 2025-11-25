# Getting Started with Product Oracle

Welcome to Product Oracle! This guide will walk you through installing and configuring the AI-powered organizational knowledge assistant in your environment.

---

## What to Expect

Installing Product Oracle involves configuring multiple services and integrations. While this might seem daunting, I've broken it down into clear, manageable steps. Most organizations complete the full setup in **30-60 minutes**.

### Installation Journey Overview

```
1. Prerequisites Check (5 min)
   └─> Verify Python, accounts, admin access

2. Local Installation (10 min)
   └─> Clone repo, create environment, install dependencies

3. Environment Configuration (15 min)
   └─> Set up .env file with API keys and credentials

4. MCP Server Configuration (15 min)
   └─> Configure HubSpot, Jira, Slack, and Google Drive agents

5. Slack Bot Setup (10 min)
   └─> Create Slack app, configure permissions, install to workspace

6. Verification & Testing (5 min)
   └─> Run test investigation to confirm everything works
```

**Total Time**: 30-60 minutes (depending on familiarity with services)

---

## What You'll Need

### Required Accounts & Access

✅ **Developer Accounts** (free tiers available):
- [Anthropic](https://console.anthropic.com/) - Claude API access
- [LangSmith](https://smith.langchain.com/) (optional but recommended) - Observability

✅ **Business System Access**:
- **HubSpot**: Admin or API access to create private app
- **Jira**: Account with API token generation permissions
- **Slack**: Workspace admin to create and install apps
- **Google Drive** (optional): Google Cloud Console access for service account

✅ **Development Environment**:
- Python 3.13+ installed
- `uv` package manager ([installation guide](https://docs.astral.sh/uv/))
- Git for cloning the repository
- Text editor for configuration files

### Time & Skill Requirements

**Estimated Time**: 30-60 minutes

**Required Skills**:
- Basic command line usage
- Editing configuration files
- Navigating web dashboards for API key generation
- (Optional) Docker knowledge if using containerized deployment

**No Coding Required**: Installation is purely configuration-based. You won't need to write any code.

---

## Before You Begin

### Important Considerations

#### 1. **Read-Only Access**
Product Oracle uses **read-only** access to all business systems. It cannot:
- ❌ Modify customer data
- ❌ Create or update Jira tickets
- ❌ Send Slack messages (except as the bot itself)
- ❌ Edit or delete Google Drive files

This ensures Product Oracle is safe to deploy across your organization.

#### 2. **Data Privacy**
- All API keys remain in your environment (never transmitted to external services except the ones they authenticate with)
- Investigations run in your infrastructure (local machine or your cloud)
- Only you control access to investigation results

#### 3. **Service Requirements**
Product Oracle requires active subscriptions or free tiers of:
- Anthropic Claude API (primary cost - ~$3-15 per month for typical usage)
- HubSpot, Jira, Slack (your existing accounts)
- Google Drive (optional - only if you want document analysis)

#### 4. **Workspace Permissions**
You'll need admin access to your Slack workspace to install the bot. If you don't have admin access, coordinate with your Slack administrator.

---

## Installation Paths

We offer two installation approaches:

### Option 1: Local Development (Recommended for Getting Started)

**Best for**:
- ✅ Testing Product Oracle in your environment
- ✅ Development and experimentation
- ✅ Small teams or individual use
- ✅ Fast setup and iteration

**Guide**: [Local Setup Instructions](../installation/LOCAL_SETUP.md)

### Option 2: Docker Deployment

**Best for**:
- ✅ Production deployments
- ✅ Team-wide access
- ✅ Cloud deployment (AWS, GCP, Azure)
- ✅ Isolated environment management

**Guide**: [Docker Setup Instructions](../installation/DOCKER_SETUP.md)

**Recommendation**: Start with local development to verify everything works, then move to Docker for production if needed.

---

## Installation Phases

### Phase 1: Prerequisites & Setup
**Time**: ~15 minutes

1. **[Prerequisites Check](PREREQUISITES.md)**
   - Verify Python 3.13+ and uv installation
   - Confirm account access to required services
   - Validate Slack admin permissions

2. **[Architecture Overview](ARCHITECTURE.md)** (optional but recommended)
   - Understand how Product Oracle works
   - Learn about the agent architecture
   - See how data flows through the system

3. **Installation** - Choose your path:
   - **[Local Installation](../installation/LOCAL_SETUP.md)** - Recommended for getting started
   - **[Docker Setup](../installation/DOCKER_SETUP.md)** - For production deployments

### Phase 2: Core Configuration
**Time**: ~15 minutes

4. **[Environment Variables](../configuration/environment-variables/OVERVIEW.md)**
   - Set up `.env` file structure
   - Configure Anthropic API key
   - (Optional) Set up LangSmith for observability

### Phase 3: Agent Configuration
**Time**: ~15 minutes

5. **[MCP Server Setup](../configuration/mcp-servers/OVERVIEW.md)**
   - Understand Model Context Protocol architecture
   - Configure each agent's data source connection:
     - [HubSpot Agent](../configuration/mcp-servers/HUBSPOT.md)
     - [Jira Agent](../configuration/mcp-servers/JIRA.md)
     - [Slack Agent](../configuration/mcp-servers/SLACK_MCP.md)
     - [Google Drive Agent](../configuration/mcp-servers/GDRIVE.md) (optional)

### Phase 4: Slack Bot Integration
**Time**: ~10 minutes

6. **[Slack Bot Configuration](../configuration/slack-bot/APP_CREATION.md)**
   - Create Slack app from manifest
   - Configure permissions and scopes
   - Enable Socket Mode
   - Install to your workspace

### Phase 5: Verification
**Time**: ~5 minutes

7. **[Installation Verification](../installation/VERIFICATION.md)**
   - Test health endpoint
   - Verify environment variables
   - Validate MCP connections
   - Test Slack bot responses
   - Run first investigation

---

## Quick Start (Experienced Users)

If you're comfortable with these technologies and just want the command reference:

```bash
# 1. Clone and install
git clone git@github.com:AsherJN/product-oracle.git
cd product-oracle
uv venv && source .venv/bin/activate
uv pip install -e .

# 2. Configure environment (see reference/ENV_TEMPLATE.md)
cp .env.example .env
# Edit .env with your API keys

# 3. Run the bot
uv run python run_slack_bot.py
```

**Then follow**:
- [Environment Variables Reference](../reference/ENV_TEMPLATE.md)
- [Slack App Manifest Reference](../reference/SLACK_MANIFEST.md)
- [MCP Configuration Guides](../configuration/mcp-servers/OVERVIEW.md)

---

## Common Setup Patterns

### For Product Teams
**Priority Agents**: HubSpot (customer feedback), Slack (team discussions), Jira (development status)

**Optional**: Google Drive if you maintain product research documents

**Setup Time**: ~30 minutes (skip Google Drive)

### For Sales Teams
**Priority Agents**: HubSpot (customer data), Slack (internal discussions), Google Drive (sales collateral)

**Optional**: Jira if tracking technical implementation

**Setup Time**: ~35 minutes

### For Knowledge Management
**Priority Agents**: All four (HubSpot, Slack, Jira, Google Drive)

**Setup Time**: ~60 minutes (full configuration)

---

## Getting Help

### If You Get Stuck

1. **Check Troubleshooting Guide**: [Common Issues & Solutions](../guides/TROUBLESHOOTING.md)
2. **Review FAQ**: [Frequently Asked Questions](../reference/FAQ.md)
3. **Test Individual Components**: [Testing Guide](../guides/TESTING.md)
4. **Open GitHub Issue**: [Report a problem](https://github.com/AsherJN/product-oracle/issues)

### What to Have Ready When Asking for Help

- Which installation step you're on
- Error messages (full text)
- Your operating system
- Python version (`python --version`)
- Whether you're using local or Docker installation

---

## Success Criteria

You'll know Product Oracle is successfully installed when:

✅ Bot responds to `@ProductOracle` mentions in Slack  
✅ Investigation plan is generated and presented for approval  
✅ Agents execute and report progress in real-time  
✅ PDF report is generated and attached to thread  
✅ No error messages in terminal/logs  

---

## Next Steps

Ready to begin? Start with:

👉 **[Prerequisites Check](PREREQUISITES.md)** - Verify you have everything needed

or

👉 **[Architecture Overview](ARCHITECTURE.md)** - Understand the system first (recommended)

---

## Documentation Structure

```
docs/
├── getting-started/          ← You are here
│   ├── OVERVIEW.md          (This page)
│   ├── PREREQUISITES.md     (Requirements checklist)
│   └── ARCHITECTURE.md      (System overview)
│
├── installation/            (Setup instructions)
│   ├── LOCAL_SETUP.md
│   ├── DOCKER_SETUP.md
│   └── VERIFICATION.md
│
├── configuration/           (Detailed configuration)
│   ├── environment-variables/
│   ├── mcp-servers/
│   └── slack-bot/
│
├── guides/                  (Support & best practices)
│   ├── TROUBLESHOOTING.md
│   ├── TESTING.md
│   └── SECURITY.md
│
└── reference/               (Quick lookups)
    ├── ENV_TEMPLATE.md
    ├── SLACK_MANIFEST.md
    └── FAQ.md
```

---

**Questions?** Check the [FAQ](../reference/FAQ.md) or open an issue on [GitHub](https://github.com/AsherJN/product-oracle/issues).

**Ready to install?** Continue to [Prerequisites](PREREQUISITES.md) →
