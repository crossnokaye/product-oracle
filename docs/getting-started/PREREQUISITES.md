# Prerequisites Checklist

Before installing Product Oracle, verify you have all required accounts, access permissions, and development tools. This checklist ensures a smooth installation process.

**Estimated Time**: 15-20 minutes to complete verification

---

## Quick Start Checklist

Use this high-level checklist to quickly verify readiness:

- [ ] Python 3.13+ installed and verified
- [ ] uv package manager installed
- [ ] Git installed
- [ ] Anthropic account with API access
- [ ] HubSpot admin or API permissions
- [ ] Jira API token generation access
- [ ] Slack workspace admin permissions
- [ ] (Optional) Google Cloud Console access for Drive integration

**All boxes checked?** → Continue to [Installation](../installation/LOCAL_SETUP.md)

**Missing items?** → Use detailed sections below for setup guidance

---

## 1. Development Environment

### Python 3.13+

Product Oracle requires Python 3.13 or higher for modern async/await patterns and performance improvements.

#### Verify Python Installation

```bash
# Check Python version
python --version
# or
python3 --version

# Should show: Python 3.13.0 or higher
```

#### If Python Not Installed

**macOS**:
```bash
# Using Homebrew
brew install python@3.13
```

**Linux (Ubuntu/Debian)**:
```bash
sudo apt update
sudo apt install python3.13 python3.13-venv
```

**Windows**:
- Download from [python.org](https://www.python.org/downloads/)
- Ensure "Add Python to PATH" is checked during installation

**Verification**: ✅ Python 3.13+ shows when running `python --version`

---

### uv Package Manager

Product Oracle uses `uv` for fast, reliable package management.

#### Verify uv Installation

```bash
# Check if uv is installed
uv --version

# Should show: uv 0.x.x or higher
```

#### If uv Not Installed

**macOS/Linux**:
```bash
# Using official installer
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows**:
```powershell
# Using PowerShell
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**Alternative (any OS with Python)**:
```bash
pip install uv
```

**Documentation**: [uv Installation Guide](https://docs.astral.sh/uv/)

**Verification**: ✅ `uv --version` displays version number

---

### Git Version Control

Required for cloning the Product Oracle repository.

#### Verify Git Installation

```bash
# Check Git version
git --version

# Should show: git version 2.x.x or higher
```

#### If Git Not Installed

**macOS**:
```bash
# Using Homebrew
brew install git

# Or use Xcode Command Line Tools
xcode-select --install
```

**Linux (Ubuntu/Debian)**:
```bash
sudo apt update
sudo apt install git
```

**Windows**:
- Download from [git-scm.com](https://git-scm.com/download/win)
- Or install via [GitHub Desktop](https://desktop.github.com/)

**Verification**: ✅ `git --version` displays version number

---

### Text Editor

You'll need a text editor for editing configuration files (`.env`, etc.).

**Recommended Options**:
- **Visual Studio Code** - [Download](https://code.visualstudio.com/)
- **Sublime Text** - [Download](https://www.sublimetext.com/)
- **Vim/Nano** - Pre-installed on most Unix systems

**Verification**: ✅ Can open and edit text files

---

## 2. Required Accounts

### Anthropic (Claude API)

**Required**: Yes (primary AI reasoning engine)

**Purpose**: Claude Sonnet 4 powers Product Oracle's investigation and synthesis capabilities

#### Account Setup

1. **Create Account**: Visit [console.anthropic.com](https://console.anthropic.com/)
2. **Add Payment Method**: Navigate to Settings → Billing
3. **Generate API Key**: Go to Settings → API Keys → Create Key
4. **Save Key**: Store securely (you'll add to `.env` file during installation)

**Pricing**: Pay-as-you-go (~$3-15/month for typical usage)
- Claude 3.5 Sonnet: $3 per million input tokens, $15 per million output tokens
- Typical investigation: 20K-50K tokens (~$0.15-$1.00 per investigation)

**Free Tier**: $5 credit for testing (approximately 5-30 investigations depending on complexity)

#### Verification Checklist

- [ ] Account created at console.anthropic.com
- [ ] Payment method added (or using free credits)
- [ ] API key generated and saved securely
- [ ] Can access API Keys page in console

**Verification**: ✅ API key saved and ready for `.env` file

---

### HubSpot

**Required**: Yes (unless you plan to use Product Oracle without the HubSpot agent)

**Purpose**: CRM data, customer feedback, support ticket analysis

#### Account Requirements

**Need ONE of the following**:
- Workspace admin permissions
- OR ability to create Private Apps (typically requires Super Admin)

#### Setup Steps

1. **Verify Access**: Log into your HubSpot account
2. **Navigate to Settings**: Click settings gear icon → Integrations → Private Apps
3. **Check Permissions**: Ensure you can view or create private apps

**If you lack permissions**: Coordinate with your HubSpot administrator

#### API Access Details

You'll create a **Private App** during installation to get API credentials. This requires:
- Read permissions for: Contacts, Companies, Deals, Tickets, Communication
- No write permissions needed (Product Oracle is read-only)

**Documentation**: [HubSpot Private Apps Guide](https://developers.hubspot.com/docs/api/private-apps)

#### Verification Checklist

- [ ] Can log into HubSpot account
- [ ] Can access Settings → Integrations → Private Apps
- [ ] Have permission to create private apps (or admin can do this step)

**Verification**: ✅ Access to Private Apps confirmed

---

### Jira

**Required**: Yes (unless you plan to use Product Oracle without the Jira agent)

**Purpose**: Project management data, bug tracking, sprint analysis

#### Account Requirements

**Need**:
- Active Jira account in your organization's workspace
- Permissions to generate API tokens (typically available to all users)

#### Setup Steps

1. **Verify Access**: Log into your Jira workspace
2. **Navigate to Account Settings**: Click profile → Manage Account
3. **Check API Token Access**: Security → Create and manage API tokens

#### API Access Details

You'll generate an **API Token** during installation:
- Tokens are personal to your account
- Inherit your Jira permissions (typically read-only for most projects)
- Can be revoked anytime

**Documentation**: [Jira API Tokens](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/)

#### Verification Checklist

- [ ] Can log into Jira workspace
- [ ] Can access Atlassian Account settings
- [ ] Can navigate to API tokens page
- [ ] Understand which Jira projects you have access to

**Verification**: ✅ API token generation access confirmed

---

### Slack

**Required**: Yes (Slack is Product Oracle's primary user interface)

**Purpose**: User interface for investigations, real-time updates, report delivery

#### Account Requirements

**Need ONE of the following**:
- Workspace admin or owner permissions
- OR a workspace admin who can install apps on your behalf

**Why admin access is required**:
- Creating Slack apps requires workspace admin privileges
- Installing apps to workspace requires approval
- Configuring OAuth scopes and permissions

#### Setup Requirements

During installation, you'll need to:
1. **Create Slack App**: Via [api.slack.com/apps](https://api.slack.com/apps)
2. **Configure Permissions**: Set OAuth scopes and event subscriptions
3. **Enable Socket Mode**: Generate App-Level Token
4. **Install to Workspace**: Install app and generate Bot User Token

**If you lack admin access**: 
- Coordinate with your Slack workspace admin
- Share [Slack Bot Setup Guide](../configuration/slack-bot/APP_CREATION.md) with them
- You can complete other installation steps while waiting for Slack setup

#### Verification Checklist

- [ ] Can log into Slack workspace
- [ ] Have workspace admin/owner role (or know who does)
- [ ] Can access https://api.slack.com/apps
- [ ] Understand which channels Product Oracle should access

**Verification**: ✅ Slack admin access confirmed (or coordinator identified)

---

### Google Drive (Optional)

**Required**: No (optional for document analysis)

**Purpose**: Access meeting notes, user research, strategic documents

**Skip this section if**: You don't need Product Oracle to analyze Google Drive documents

#### Account Requirements

**Need ONE of the following**:
- Google Cloud Console access (typically available to developers/admins)
- OR someone technical who can create service accounts

**Why service account**:
- No OAuth popup interruptions during investigations
- Can be shared across team (single authentication)
- Stable, long-term access without token refresh

#### Setup Overview

During installation, you'll:
1. Create Google Cloud Project (or use existing)
2. Enable Google Drive API
3. Create Service Account
4. Generate JSON key file
5. Share relevant Drive folders with service account email

**Complexity**: Medium (requires Google Cloud Console familiarity)

**Time Required**: 15-20 minutes

**Documentation**: [Google Drive Service Account Setup](../configuration/mcp-servers/GDRIVE.md)

#### Verification Checklist

- [ ] Can access [console.cloud.google.com](https://console.cloud.google.com)
- [ ] Can create projects or have access to existing project
- [ ] Have permission to enable APIs
- [ ] Can create service accounts

**Verification**: ✅ Google Cloud Console access confirmed (or skip if not using Drive)

---

## 3. System Requirements

### Operating System

**Supported**:
- ✅ **macOS**: 10.15+ (Catalina or newer)
- ✅ **Linux**: Ubuntu 20.04+, Debian 10+, CentOS 8+, or equivalent
- ✅ **Windows**: Windows 10/11 with WSL2 or native Python

**Recommended**: macOS or Linux for simplest setup

**Windows Notes**:
- WSL2 (Windows Subsystem for Linux) recommended for best experience
- Native Windows works but may require adjusting shell commands
- Use PowerShell or Command Prompt for Windows-native installation

**Verification**: ✅ Running supported operating system

---

### Disk Space

**Required**: ~500 MB minimum

**Breakdown**:
- Python dependencies: ~300 MB
- Product Oracle codebase: ~50 MB
- Working space (logs, cache): ~150 MB

**Recommended**: 2 GB free for comfortable operation

**Verification**: ✅ Sufficient disk space available

---

### Network Requirements

**Outbound Connectivity Required**:

**During Installation**:
- GitHub (clone repository)
- PyPI (download Python packages)
- uv's package index

**During Operation**:
- `api.anthropic.com` (Claude API)
- `slack.com` (Slack Socket Mode WebSocket)
- HubSpot API endpoints (e.g., `api.hubapi.com`)
- Jira API endpoints (e.g., `your-domain.atlassian.net`)
- Google Drive API (if using Drive agent)
- (Optional) `api.smith.langchain.com` (LangSmith observability)

**Firewall Requirements**:
- HTTPS (port 443) outbound must be allowed
- WebSocket connections must be allowed (for Slack Socket Mode)

**Proxy Considerations**:
- If behind corporate proxy, ensure proxy settings are configured
- May need to set `HTTP_PROXY` and `HTTPS_PROXY` environment variables

**Verification**: ✅ Network connectivity confirmed

---

## 4. Skills Assessment

### Required Skills

**Essential** (you must be comfortable with these):
- [ ] **Command Line Basics**: Navigate directories, run commands
- [ ] **Environment Variables**: Understand concept and how to set them
- [ ] **Text File Editing**: Edit configuration files
- [ ] **Following Instructions**: Step-by-step guide adherence

**Helpful But Not Required**:
- [ ] **API Key Management**: Experience with API tokens and credentials
- [ ] **Python Basics**: Familiarity with Python (but no coding needed)
- [ ] **Git Basics**: Clone repositories (instructions provided)

### Skill Level Expectations

**Beginner-Friendly**: No coding or software development experience required

**What you'll do during installation**:
1. Run terminal commands (copy-paste provided)
2. Edit text files with API keys
3. Navigate web dashboards to generate credentials
4. Verify installation with test commands

**What you WON'T do**:
- Write any code
- Modify Product Oracle's source code
- Debug complex errors (comprehensive troubleshooting guide provided)
- Configure complex cloud infrastructure

**Verification**: ✅ Comfortable with required skills

---

## 5. Cost Considerations

### Service Costs

**Anthropic Claude API**:
- **Required**: Yes
- **Cost**: Pay-as-you-go, ~$3-15/month for typical usage
- **Free Tier**: $5 initial credit (~5-30 investigations)
- **Pricing Model**: $3 per million input tokens, $15 per million output tokens

**Existing Subscriptions**:
- **HubSpot**: Use existing account (no additional cost)
- **Jira**: Use existing account (no additional cost)
- **Slack**: Use existing workspace (no additional cost)
- **Google Drive**: Use existing account (no additional cost)

**Product Oracle Software**:
- **Cost**: Free and open source (MIT License)
- **No licensing fees**: Use commercially without restrictions

**Optional Services**:
- **LangSmith**: Free tier available (100K traces/month), $39/mo for teams
- **AWS/GCP Hosting**: If deploying to cloud (varies by usage)

### Total Expected Costs

**Minimum**: $3-15/month (Anthropic API only)

**Typical Team Usage**:
- 20-50 investigations/month
- ~$10-30/month in Claude API costs
- No additional service fees

**Cost Control**:
- Set usage limits in Anthropic console
- Monitor usage in billing dashboard
- Investigations only run when explicitly requested (no background costs)

**Verification**: ✅ Budget approved for API costs

---

## 6. Pre-Installation Decisions

### Installation Path

**Decision**: Choose local development OR Docker deployment

#### Option 1: Local Development (Recommended for First-Time Setup)

**Best for**:
- Testing Product Oracle before team deployment
- Development and experimentation
- Individual use or small teams
- Fast iteration and debugging

**Pros**: Simple, fast setup, easy troubleshooting  
**Cons**: Requires Python environment on your machine

**Guide**: [Local Setup Instructions](../installation/LOCAL_SETUP.md)

#### Option 2: Docker Deployment

**Best for**:
- Production team-wide deployment
- Cloud hosting (AWS, GCP, Azure)
- Isolated environment management
- Organizations with existing container infrastructure

**Pros**: Portable, consistent environments, scalable  
**Cons**: Requires Docker knowledge, slightly more complex setup

**Guide**: [Docker Setup Instructions](../installation/DOCKER_SETUP.md)

**Recommendation**: Start local, move to Docker for production if needed

**Decision**: [ ] Local Development OR [ ] Docker Deployment

---

### Agent Configuration

**Decision**: Which agents to configure

#### All Four Agents (Recommended)

Configure: HubSpot, Slack, Jira, Google Drive

**Best for**: Maximum investigation depth and cross-platform insights

**Time**: ~60 minutes total setup

#### Subset of Agents

**Minimum Viable**: HubSpot + Slack + Jira (skip Google Drive)

**Best for**:
- Faster initial setup
- Don't need document analysis
- Can add Google Drive later

**Time**: ~30-40 minutes total setup

**Note**: You can always add agents later. Start with the minimum you need.

**Decision**: [ ] All Four Agents OR [ ] Subset (specify: _______________)

---

### Observability

**Decision**: Enable LangSmith tracing (optional)

#### What is LangSmith?

LangSmith provides observability for LangGraph applications:
- Trace investigation flow step-by-step
- Debug issues with detailed logs
- Monitor performance and costs
- Analyze agent behavior

#### Should You Enable It?

**Enable if**:
- You're technical and want detailed debugging
- You're troubleshooting issues
- You want to understand agent decision-making
- You want to monitor API costs closely

**Skip if**:
- You just want Product Oracle to work
- You don't need deep debugging
- You prefer simpler setup
- You're trying Product Oracle for the first time

**Cost**: Free tier (100K traces/month) is sufficient for most use cases

**Setup Time**: +5 minutes

**Decision**: [ ] Enable LangSmith OR [ ] Skip (can enable later)

---

## 7. Pre-Installation Checklist Summary

Before proceeding to installation, verify all essential items:

### Development Environment
- [ ] Python 3.13+ installed (`python --version`)
- [ ] uv package manager installed (`uv --version`)
- [ ] Git installed (`git --version`)
- [ ] Text editor ready

### Required Accounts
- [ ] Anthropic account + API key generated
- [ ] HubSpot access + Private App permissions verified
- [ ] Jira access + API token generation access verified
- [ ] Slack admin access confirmed (or coordinator identified)
- [ ] (Optional) Google Cloud Console access for Drive

### System Readiness
- [ ] Sufficient disk space (500 MB minimum)
- [ ] Network connectivity to required services
- [ ] Outbound HTTPS allowed through firewall

### Skills & Understanding
- [ ] Comfortable with command line basics
- [ ] Understand environment variable concept
- [ ] Can edit text configuration files
- [ ] Budget approved for API costs (~$3-15/month)

### Decisions Made
- [ ] Installation path chosen (local vs Docker)
- [ ] Agent configuration decided (all vs subset)
- [ ] Observability decision made (LangSmith or skip)

---

## Next Steps

### All Prerequisites Met?

✅ **Ready to Install** → Continue to [Local Setup](../installation/LOCAL_SETUP.md) or [Docker Setup](../installation/DOCKER_SETUP.md)

### Missing Prerequisites?

Use the links below for setup guidance:

**Development Tools**:
- [Python Installation Guide](https://www.python.org/downloads/)
- [uv Installation Guide](https://docs.astral.sh/uv/)
- [Git Installation Guide](https://git-scm.com/book/en/v2/Getting-Started-Installing-Git)

**Account Creation**:
- [Anthropic Console](https://console.anthropic.com/)
- [HubSpot Developers](https://developers.hubspot.com/)
- [Jira API Tokens](https://support.atlassian.com/atlassian-account/docs/manage-api-tokens-for-your-atlassian-account/)
- [Slack API Dashboard](https://api.slack.com/apps)
- [Google Cloud Console](https://console.cloud.google.com/)

**Need Help?**:
- [Troubleshooting Guide](../guides/TROUBLESHOOTING.md)
- [FAQ](../reference/FAQ.md)
- [GitHub Issues](https://github.com/AsherJN/product-oracle/issues)

---

## FAQ

### Do I need all four agents?

No. HubSpot + Slack + Jira provides comprehensive insights. Google Drive is optional for document analysis.

### Can I add agents later?

Yes. Start with minimum viable agents, add more as needed. Each agent has independent setup.

### What if I'm not a Slack admin?

Coordinate with your workspace admin. Share the [Slack Bot Setup Guide](../configuration/slack-bot/APP_CREATION.md) with them. You can complete other setup steps while waiting.

### How much does Product Oracle cost?

Product Oracle itself is free (MIT License). Primary cost is Anthropic Claude API (~$3-15/month). All other services use your existing accounts.

### Can I use Product Oracle without coding?

Yes. Installation is configuration-based (editing text files, generating API keys). No coding required.

### What if I get stuck?

Check the [Troubleshooting Guide](../guides/TROUBLESHOOTING.md) first. If still stuck, open a [GitHub Issue](https://github.com/AsherJN/product-oracle/issues) with details about where you're blocked.

### How long does setup take?

**Minimal setup** (HubSpot + Slack + Jira): 30-40 minutes  
**Full setup** (all four agents + LangSmith): 60-75 minutes  

Times assume accounts already exist and you have required permissions.

---

**Ready to proceed?** Continue to [Local Setup](../installation/LOCAL_SETUP.md) →
