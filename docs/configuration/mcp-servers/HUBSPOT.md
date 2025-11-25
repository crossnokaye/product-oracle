# HubSpot MCP Server Configuration Guide

Complete guide for integrating Product Oracle v2 with HubSpot CRM data using the official HubSpot MCP server.

---

## Overview

The **HubSpot MCP Server** provides Product Oracle with read-only access to your HubSpot CRM data through the Model Context Protocol (MCP). This integration enables the HubSpot Agent to investigate customer relationships, ticket data, deal pipelines, and other CRM information to provide comprehensive business intelligence.

**Attribution**: This integration uses [HubSpot's official MCP server package](https://www.npmjs.com/package/@hubspot/mcp-server) (`@hubspot/mcp-server`), maintained by HubSpot and available on npm. This server enables AI assistants to securely interact with HubSpot CRM data through natural conversation.

### What This Integration Provides

- **CRM Data Access**: Read-only access to contacts, companies, deals, tickets, and more
- **Property Discovery**: Flexible schema exploration for custom and standard properties
- **Relationship Mapping**: Association tracking between CRM objects
- **Engagement Context**: Access to notes, tasks, and other engagement data
- **UI Link Generation**: Direct links to HubSpot records for verification

### Key Features

- **23 Available Tools**: Comprehensive coverage across 7 categories (OAuth, Objects, Properties, Associations, Engagements, Workflows, Links)
- **Private App Authentication**: Simple token-based setup without OAuth complexity
- **Account-Wide Access**: Single token grants persistent connection based on defined scopes
- **Read-Only Security**: No write operations - investigation only
- **Node.js Runtime**: NPX-based MCP server execution

### Prerequisites

Before setting up the HubSpot MCP integration, ensure you have:

- [ ] HubSpot account with admin/super admin permissions
- [ ] Access to create private apps in HubSpot
- [ ] Node.js and npm installed (required for NPX execution)
- [ ] Product Oracle v2 installed and configured
- [ ] `.env` file ready for credential storage

**Time Estimate**: 15-20 minutes

---

## Part 1: Create HubSpot Private App

The HubSpot MCP server authenticates using a private app access token. This approach provides persistent, account-wide access without the complexity of OAuth flows.

### Step 1.1: Navigate to Private Apps

1. Log into your HubSpot account
2. Click the **Settings** icon (gear icon) in the top navigation
3. In the left sidebar, navigate to **Integrations → Private Apps**
4. Click **Create private app** in the top right

### Step 1.2: Configure App Details

On the **Basic Info** tab:

1. **Name**: `Product Oracle MCP Integration`
2. **Description**: `Provides Product Oracle with read-only access to CRM data for investigation purposes`
3. **Logo**: (Optional) Upload a logo for identification

### Step 1.3: Configure Required Scopes

Click the **Scopes** tab to configure permissions. The HubSpot MCP server requires read access to various CRM objects.

#### Core CRM Objects (Required)

These scopes provide access to primary CRM data:

- [x] `crm.objects.contacts.read` - Read contact records
- [x] `crm.objects.companies.read` - Read company records
- [x] `crm.objects.deals.read` - Read deal records
- [x] `crm.objects.tickets.read` - **Required** for ticket investigations

#### Commerce Objects (Optional but Recommended)

Add these for comprehensive commerce data access:

- [ ] `crm.objects.products.read` - Read product catalog
- [ ] `crm.objects.orders.read` - Read order history
- [ ] `crm.objects.line_items.read` - Read line item details
- [ ] `crm.objects.carts.read` - Read cart data
- [ ] `crm.objects.quotes.read` - Read quote information
- [ ] `crm.objects.invoices.read` - Read invoice records
- [ ] `crm.objects.subscriptions.read` - Read subscription data

#### User & Ownership Data (Optional)

For user context and ownership tracking:

- [ ] `crm.objects.users.read` - Read user information
- [ ] `crm.objects.owners.read` - Read owner assignments

**Scope Selection Guidelines**:
- Start with core objects (contacts, companies, deals, tickets)
- Add commerce objects if your organization uses HubSpot's commerce features
- Add user/owner scopes for complete relationship context
- You can modify scopes later by editing the private app

### Step 1.4: Create App and Copy Token

1. Click **Create app** in the top right
2. Review the confirmation dialog explaining the app's permissions
3. Click **Continue creating**
4. **IMMEDIATELY COPY THE ACCESS TOKEN** - it's only shown once
5. Store the token securely (you'll add it to `.env` in the next section)

**Token Format**: `pat-na1-xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`

**Security Note**: This token grants account-wide access based on the scopes you configured. Treat it as a highly sensitive credential.

### Step 1.5: Verify App Creation

After creation, you should see your app listed in the Private Apps page:

- App name: Product Oracle MCP Integration
- Status: Active
- Created: (current date)
- Scopes: (number of enabled scopes)

**Token Management**:
- **View Token**: Click the app name → Show token
- **Regenerate**: Click Actions → Regenerate token (invalidates old token)
- **Delete**: Click Actions → Delete app (revokes all access)

---

## Part 2: Environment Configuration

Now that you have your private app access token, add it to Product Oracle's environment configuration.

### Step 2.1: Add Token to .env

Open your `.env` file in the project root and add:

```bash
# HubSpot Private App Access Token - Required for HubSpot Agent
# Create private app at: Settings → Integrations → Private Apps
# Required scopes: crm.objects.*.read, tickets
HUBSPOT_PRIVATE_APP_ACCESS_TOKEN=pat-na1-your-token-here
```

**Replace** `pat-na1-your-token-here` with your actual token copied in Part 1.

### Step 2.2: Verify Configuration

Check that your `.env` file includes:

```bash
# Core AI Services
ANTHROPIC_API_KEY=sk-ant-...

# Slack Bot
SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...

# HubSpot MCP
HUBSPOT_PRIVATE_APP_ACCESS_TOKEN=pat-na1-...  # ✅ Added

# Other integrations...
```

### Step 2.3: Security Best Practices

1. **File Permissions**: Ensure `.env` is readable only by you
   ```bash
   chmod 600 .env
   ```

2. **Version Control**: Verify `.env` is in `.gitignore`
   ```bash
   grep -q "^\.env$" .gitignore && echo "✅ Protected" || echo "❌ Add .env to .gitignore"
   ```

3. **Token Rotation**: Plan to regenerate tokens quarterly
4. **Access Monitoring**: Regularly review API usage in HubSpot settings

### Step 2.4: Reference Documentation

For detailed information about the `HUBSPOT_PRIVATE_APP_ACCESS_TOKEN` variable:

- See [docs/reference/ENV_TEMPLATE.md](../reference/ENV_TEMPLATE.md) (HUBSPOT_PRIVATE_APP_ACCESS_TOKEN section)
- Includes: Private app creation instructions, required scopes, security considerations

---

## Part 3: MCP Server Architecture

Understanding how Product Oracle connects to HubSpot through the MCP server helps with troubleshooting and customization.

### How It Works

```
Product Oracle (Python)
    ↓
hubspot_mcp.py (MCP Client)
    ↓
@hubspot/mcp-server (Node.js via NPX)
    ↓ (PRIVATE_APP_ACCESS_TOKEN)
HubSpot CRM API
```

### Technical Implementation

**1. NPX-Based Execution**

The MCP server runs as a Node.js process launched via NPX:

```python
# From src/mcp_servers/hubspot_mcp.py
client = MultiServerMCPClient({
    "hubspot_server": {
        "command": "npx",
        "args": ["-y", "@hubspot/mcp-server"],
        "transport": "stdio",
        "env": {"PRIVATE_APP_ACCESS_TOKEN": hubspot_token}
    }
})
```

**Key Points**:
- `npx -y`: Auto-downloads/runs latest version of `@hubspot/mcp-server`
- `stdio` transport: Communication via standard input/output
- Environment passing: Token provided via `PRIVATE_APP_ACCESS_TOKEN` env var

**2. Sync/Async Wrapper Pattern**

MCP tools are async-only, but LangGraph's `create_react_agent` expects synchronous invocation:

```python
def create_sync_compatible_tool(async_tool) -> StructuredTool:
    """Wrap async MCP tool for sync/async compatibility"""
    def sync_wrapper(**kwargs):
        return asyncio.run(async_tool.ainvoke(kwargs))
    
    async def async_wrapper(**kwargs):
        return await async_tool.ainvoke(kwargs)
    
    return StructuredTool(
        name=async_tool.name,
        description=async_tool.description,
        func=sync_wrapper,
        coroutine=async_wrapper,
        args_schema=input_schema
    )
```

This wrapper enables tools to work in both sync and async contexts.

**3. Tool Loading Process**

```python
# Initialize MCP client
tools = await setup_mcp_tools()

# Expected output: 23 HubSpot tools
# - hubspot-get-user-details
# - hubspot-list-objects
# - hubspot-search-objects
# ... (20 more tools)
```

### Dependencies

- **Node.js**: Required for NPX execution (v16+ recommended)
- **NPM**: Package manager for Node.js
- **Internet Connection**: NPX downloads package on first run
- **Python Packages**: `langchain_mcp_adapters`, `python-dotenv`

---

## Part 4: Available Tools Reference

The HubSpot MCP server provides 23 tools organized into 7 categories. Each tool is read-only and designed for CRM data investigation.

### Category 1: OAuth (1 tool)

#### hubspot-get-user-details

**Purpose**: Authenticates the access token and provides user information, hub details, authorized scopes, and account information.

**Parameters**: None

**Returns**:
- User information (name, email, ID)
- Portal/Hub details (portal ID, UI domain)
- Authorized scopes list
- Account tier and features

**Example Usage**:
```python
# In Agent
result = tool_call("hubspot-get-user-details", {})
# Returns: User details, portal ID, scopes, permissions
```

**Use Case**: 
- **First step** in any investigation to verify authentication
- Obtain `portalId` and `uiDomain` for link generation
- Confirm available scopes and permissions
- Understand account limitations

**Important**: Always call this tool first to get portalId/uiDomain for subsequent link generation.

---

### Category 2: Objects (6 tools)

Tools for creating, reading, updating, and searching CRM objects.

#### hubspot-list-objects

**Purpose**: Retrieves a paginated list of CRM records for a specified object type.

**Parameters**:
- `objectType` (required): CRM object type (e.g., "contacts", "companies", "deals", "tickets")
- `limit` (optional): Number of records to return (default: 10, max: 100)
- `properties` (optional): Array of property names to include
- `after` (optional): Pagination cursor for next page

**Example Usage**:
```python
# Get first 5 contacts with specific properties
result = tool_call("hubspot-list-objects", {
    "objectType": "contacts",
    "limit": 5,
    "properties": ["firstname", "lastname", "email", "company"]
})
```

**Use Case**: 
- Sample records to discover available properties
- Browse recent records in a CRM object type
- Initial exploration before targeted searches

**Best Practice**: Start with small limit (3-5) for property discovery.

#### hubspot-search-objects

**Purpose**: Performs filtered searches across CRM records using complex criteria and property-based filtering.

**Parameters**:
- `objectType` (required): CRM object type to search
- `filters` (optional): Array of filter conditions
- `properties` (optional): Array of property names to return
- `sorts` (optional): Array of sort criteria
- `limit` (optional): Number of results (default: 10, max: 100)
- `after` (optional): Pagination cursor

**Filter Structure**:
```python
{
    "propertyName": "property_name",
    "operator": "EQ" | "NEQ" | "LT" | "LTE" | "GT" | "GTE" | "CONTAINS" | "IN",
    "value": "value_to_match"
}
```

**Example Usage**:
```python
# Search for high-priority tickets in Product pipeline
result = tool_call("hubspot-search-objects", {
    "objectType": "tickets",
    "filters": [
        {"propertyName": "hs_pipeline", "operator": "EQ", "value": "0"},
        {"propertyName": "hs_ticket_priority", "operator": "EQ", "value": "HIGH"}
    ],
    "properties": [
        "subject", "content", "hs_ticket_priority", 
        "product_tag", "createdate", "hs_pipeline_stage"
    ],
    "sorts": [{"propertyName": "createdate", "direction": "DESCENDING"}],
    "limit": 20
})
```

**Use Case**:
- Main tool for targeted CRM investigations
- Filter by pipeline, stage, status, priority, dates
- Find specific records matching criteria
- Support complex multi-filter queries

**Important**: Most powerful tool for CRM investigation. Use strategic filters to minimize results.

#### hubspot-batch-read-objects

**Purpose**: Retrieves multiple CRM records by their IDs in a single batch operation.

**Parameters**:
- `objectType` (required): CRM object type
- `ids` (required): Array of record IDs to retrieve
- `properties` (optional): Array of property names to include

**Example Usage**:
```python
# Get specific contacts by ID
result = tool_call("hubspot-batch-read-objects", {
    "objectType": "contacts",
    "ids": ["12345", "67890", "11111"],
    "properties": ["firstname", "lastname", "email", "phone"]
})
```

**Use Case**:
- Retrieve associated records after listing associations
- Get details for multiple records efficiently
- Follow up on IDs discovered in searches

**Performance**: More efficient than multiple single-record retrievals.

#### hubspot-batch-create-objects

**Purpose**: Creates multiple CRM records of the same object type in a single API call.

**Parameters**:
- `objectType` (required): CRM object type to create
- `inputs` (required): Array of objects with properties to create

**Status**: ⚠️ **Read-Only Mode**: This write operation is available in the tool but **not used** by Product Oracle. The HubSpot Agent operates in read-only investigation mode.

**Documented for Reference**: Understanding available capabilities.

#### hubspot-batch-update-objects

**Purpose**: Updates multiple existing CRM records with new property values in a single API call.

**Parameters**:
- `objectType` (required): CRM object type
- `inputs` (required): Array of objects with `id` and `properties` to update

**Status**: ⚠️ **Read-Only Mode**: This write operation is available but **not used** by Product Oracle for investigation safety.

#### hubspot-get-schemas

**Purpose**: Retrieves available custom object schemas with their objectTypeId and definitions.

**Parameters**: None

**Returns**:
- List of standard and custom object types
- Object type IDs
- Schema definitions
- Available properties

**Example Usage**:
```python
# Discover all available object types
result = tool_call("hubspot-get-schemas", {})
# Returns: contacts, companies, deals, tickets, + custom objects
```

**Use Case**:
- Discover custom object types in the account
- Get objectTypeId for custom objects
- Understand available CRM structure
- Plan investigation scope

---

### Category 3: Properties (4 tools)

Tools for discovering and managing property definitions.

#### hubspot-list-properties

**Purpose**: Retrieves the complete catalog of properties defined for any CRM object type.

**Parameters**:
- `objectType` (required): CRM object type (e.g., "contacts", "companies", "deals", "tickets")

**Returns**:
- Property names
- Property types (string, number, date, enumeration, etc.)
- Property labels and descriptions
- Options for enumeration fields
- Property groups

**Example Usage**:
```python
# Get all properties for tickets
result = tool_call("hubspot-list-properties", {
    "objectType": "tickets"
})
# Returns: 600+ properties with full definitions
```

**Use Case**:
- Comprehensive property discovery
- Understand available data fields
- Find custom properties
- Plan search queries

**Performance Warning**: Returns extensive data (600+ properties for some objects). Use sparingly - prefer property sampling with `hubspot-list-objects` first.

#### hubspot-get-property

**Purpose**: Retrieves detailed information about a specific property definition.

**Parameters**:
- `objectType` (required): CRM object type
- `propertyName` (required): Property name to retrieve

**Returns**:
- Property metadata
- Field type and validation rules
- Enumeration options (for dropdown fields)
- Calculated field formulas
- Property groups

**Example Usage**:
```python
# Get details for product_tag property
result = tool_call("hubspot-get-property", {
    "objectType": "tickets",
    "propertyName": "product_tag"
})
```

**Use Case**:
- Understand specific property meanings
- Get enumeration options (dropdown values)
- Validate property usage
- Debug data issues

#### hubspot-create-property

**Purpose**: Creates new custom properties for CRM object types.

**Status**: ⚠️ **Read-Only Mode**: This write operation is available but **not used** by Product Oracle.

#### hubspot-update-property

**Purpose**: Updates settings for existing custom properties.

**Status**: ⚠️ **Read-Only Mode**: This write operation is available but **not used** by Product Oracle.

---

### Category 4: Associations (3 tools)

Tools for discovering and managing relationships between CRM objects.

#### hubspot-list-associations

**Purpose**: Retrieves existing relationships between a specific record and other associated records.

**Parameters**:
- `objectType` (required): Source object type (e.g., "tickets")
- `objectId` (required): Source record ID
- `toObjectType` (required): Target object type (e.g., "contacts")

**Returns**:
- Array of associated record IDs
- Association type labels
- Relationship metadata

**Example Usage**:
```python
# Find all contacts associated with a ticket
result = tool_call("hubspot-list-associations", {
    "objectType": "tickets",
    "objectId": "12345",
    "toObjectType": "contacts"
})
# Returns: ["67890", "11111"] (contact IDs)

# Then retrieve contact details
contacts = tool_call("hubspot-batch-read-objects", {
    "objectType": "contacts",
    "ids": ["67890", "11111"],
    "properties": ["firstname", "lastname", "email"]
})
```

**Use Case**:
- **Essential for context**: Understand WHO is connected to WHAT
- Map ticket → contact relationships (who reported?)
- Map contact → company relationships (which organization?)
- Map deal → ticket relationships (related issues?)
- Navigate CRM relationship graph

**Best Practice**: ALWAYS check associations for tickets and deals to provide complete investigation context.

#### hubspot-get-association-definitions

**Purpose**: Retrieves valid association types and labels between specific object types.

**Parameters**:
- `fromObjectType` (required): Source object type
- `toObjectType` (required): Target object type

**Returns**:
- Valid association type IDs
- Association labels
- Inverse association definitions

**Example Usage**:
```python
# Get valid associations between tickets and contacts
result = tool_call("hubspot-get-association-definitions", {
    "fromObjectType": "tickets",
    "toObjectType": "contacts"
})
```

**Use Case**:
- Understand valid relationship types
- Plan association queries
- Debug association issues
- Explore CRM relationship schema

#### hubspot-batch-create-associations

**Purpose**: Establishes multiple relationships between CRM records across different object types.

**Status**: ⚠️ **Read-Only Mode**: This write operation is available but **not used** by Product Oracle.

---

### Category 5: Engagements (3 tools)

Tools for accessing notes, tasks, and other engagement data.

#### hubspot-create-engagement

**Purpose**: Creates engagements (Notes or Tasks) associated with contacts, companies, deals, or tickets.

**Status**: ⚠️ **Read-Only Mode**: This write operation is available but **not used** by Product Oracle.

#### hubspot-get-engagement

**Purpose**: Retrieves engagement details by ID (notes, tasks, meetings, calls, emails).

**Parameters**:
- `engagementId` (required): Engagement ID to retrieve

**Returns**:
- Engagement content
- Type (note, task, meeting, call, email)
- Associated records
- Timestamps and metadata
- Creator information

**Example Usage**:
```python
# Retrieve a note engagement
result = tool_call("hubspot-get-engagement", {
    "engagementId": "98765"
})
# Returns: Note content, associated records, timestamps
```

**Use Case**:
- **Qualitative context**: Read customer quotes, feedback, internal discussions
- Understand decision rationale
- Access customer sentiment
- Review conversation history
- Extract action items from tasks

**Important**: Engagements provide the "why" behind CRM data - customer context that structured properties can't capture.

#### hubspot-update-engagement

**Purpose**: Updates an existing engagement with new information.

**Status**: ⚠️ **Read-Only Mode**: This write operation is available but **not used** by Product Oracle.

---

### Category 6: Workflows (2 tools)

Tools for investigating workflow automation.

#### hubspot-list-workflows

**Purpose**: Retrieves a paginated list of workflows.

**Parameters**:
- `limit` (optional): Number of workflows to return

**Returns**:
- Workflow IDs and names
- Workflow status (enabled/disabled)
- Workflow types
- Enrollment criteria summary

**Example Usage**:
```python
# List all workflows
result = tool_call("hubspot-list-workflows", {
    "limit": 50
})
```

**Use Case**:
- Discover automation in the account
- Understand process flows
- Investigate automated actions
- Context for record changes

#### hubspot-get-workflow

**Purpose**: Retrieves detailed information about a specific workflow, including actions, enrollment criteria, and scheduling.

**Parameters**:
- `workflowId` (required): Workflow ID to retrieve

**Returns**:
- Complete workflow definition
- Enrollment triggers and criteria
- Actions and steps
- Scheduling settings
- Performance statistics

**Example Usage**:
```python
# Get workflow details
result = tool_call("hubspot-get-workflow", {
    "workflowId": "12345"
})
```

**Use Case**:
- Understand specific automation logic
- Debug workflow behaviors
- Investigate process-related questions
- Map automated record changes

---

### Category 7: Links (2 tools)

Tools for generating HubSpot UI links and feedback links.

#### hubspot-get-link

**Purpose**: Generates HubSpot UI URLs to directly access records in the HubSpot interface.

**Parameters**:
- `portalId` (required): Hub ID (from hubspot-get-user-details)
- `uiDomain` (required): UI domain (from hubspot-get-user-details)
- `objectTypeId` (required): Object type ID (see ObjectTypeId Reference below)
- `objectId` (optional): Specific record ID (omit for index page)

**ObjectTypeId Reference**:
```
Contacts: "0-1"
Companies: "0-2"
Deals: "0-3"
Tickets: "0-5"
Products: "0-7"
Line Items: "0-8"
Quotes: "0-14"
```

**Returns**: HubSpot UI URL for the record or index page

**Example Usage**:
```python
# First, get portal details
user_details = tool_call("hubspot-get-user-details", {})
portal_id = user_details["portalId"]
ui_domain = user_details["uiDomain"]

# Generate link to specific ticket
link = tool_call("hubspot-get-link", {
    "portalId": portal_id,
    "uiDomain": ui_domain,
    "objectTypeId": "0-5",
    "objectId": "12345"
})
# Returns: https://app.hubspot.com/contacts/{portalId}/record/0-5/12345
```

**Use Case**:
- **MANDATORY**: Generate links for EVERY object referenced in findings
- Enable immediate user verification
- Provide direct access to CRM records
- Support investigation transparency

**Critical Requirement**: The HubSpot Agent MUST generate links for all referenced data. This is a hard requirement for findings presentation.

#### hubspot-generate-feedback-link

**Purpose**: Generates a feedback link for reporting tool issues or providing feedback.

**Parameters**: None

**Returns**: URL for HubSpot MCP tool feedback form

**Example Usage**:
```python
# Generate feedback link
result = tool_call("hubspot-generate-feedback-link", {})
```

**Use Case**:
- Report bugs or issues with MCP tools
- Provide feedback on tool functionality
- Request new features or improvements

---

## Part 5: Integration with Product Oracle

Understanding how the HubSpot Agent uses MCP tools helps users leverage the integration effectively.

### HubSpot Agent Capabilities

The HubSpot Agent (`src/agents/hubspot_agent.py`) specializes in:

1. **CRM Data Investigation**: Contacts, companies, deals, tickets
2. **Property Discovery**: Flexible schema exploration
3. **Relationship Mapping**: Association tracking between objects
4. **Engagement Context**: Notes, tasks, and interaction history
5. **UI Link Generation**: Direct access to HubSpot records

### Investigation Workflow

The agent follows a structured workflow optimized for efficiency:

#### Step 1: Authentication & Setup

```python
# Always starts with user details
user_details = hubspot-get-user-details()
# Captures: portalId, uiDomain, scopes, permissions
```

#### Step 2-4: Property Discovery Workflow

**Step 2: Sample & Discover**
```python
# Get 3-5 sample records to see available properties
samples = hubspot-list-objects(
    objectType="tickets",
    limit=5,
    properties=None  # Returns all populated properties
)
# Review which properties exist and have data
```

**Step 3: Deep Dive (if needed)**
```python
# If comprehensive property list needed
all_properties = hubspot-list-properties(
    objectType="tickets"
)
# Use sparingly - returns 600+ properties
```

**Step 4: Targeted Retrieval**
```python
# Search with discovered relevant properties
results = hubspot-search-objects(
    objectType="tickets",
    filters=[...],
    properties=["subject", "content", "product_tag", "hs_ticket_priority"]
)
```

#### Step 5: Link Generation (MANDATORY)

```python
# For EVERY object referenced in findings
for ticket in results:
    link = hubspot-get-link(
        portalId=portal_id,
        uiDomain=ui_domain,
        objectTypeId="0-5",
        objectId=ticket["id"]
    )
    # Include link in findings
```

**Enforcement**: Agent prompt REQUIRES links for all referenced objects.

#### Step 6: Map Associations (HIGHLY RECOMMENDED)

```python
# Understand relationships
contact_ids = hubspot-list-associations(
    objectType="tickets",
    objectId=ticket_id,
    toObjectType="contacts"
)

# Get contact details
contacts = hubspot-batch-read-objects(
    objectType="contacts",
    ids=contact_ids,
    properties=["firstname", "lastname", "email", "company"]
)
```

**Why Important**: Provides complete context - WHO reported, WHICH company, WHAT related items.

#### Step 7: Association Types (When Needed)

```python
# Understand valid relationships
association_types = hubspot-get-association-definitions(
    fromObjectType="tickets",
    toObjectType="contacts"
)
```

#### Step 8: Qualitative Context (When Applicable)

```python
# Retrieve notes for customer quotes and feedback
engagement = hubspot-get-engagement(
    engagementId=note_id
)
# Provides: Customer sentiment, decision rationale, conversation context
```

**Use Case**: Essential for understanding customer issues, feature requests, and business context that structured data doesn't capture.

### Tool Call Efficiency

The HubSpot Agent enforces a **10 tool call limit** per investigation to:

1. Prevent memory overflow
2. Encourage strategic thinking
3. Focus on essential data
4. Optimize performance

**Strategy**:
- Start with essential data (user details, core searches)
- Use associations and engagements strategically
- Generate links efficiently (batch operations)
- Skip "nice to have" exploration

### CRM Object Specialization

The agent is optimized for:

**Primary Focus**:
- **Tickets**: Product feedback, support issues, feature requests
- **Contacts**: Customer information, relationships
- **Companies**: Organizational context
- **Deals**: Sales pipeline, opportunity analysis

**Secondary Coverage**:
- Products, orders, line items (commerce)
- Quotes, invoices, subscriptions (transactions)
- Workflows (process investigation)

---

## Part 6: Testing & Verification

Verify your HubSpot MCP integration is working correctly.

### Test 1: Verify MCP Server Loads

```python
# In Python REPL or test script
from src.mcp_servers.hubspot_mcp import setup_mcp_tools_sync

# Load tools
tools = setup_mcp_tools_sync()

# Verify count
print(f"Loaded {len(tools)} HubSpot MCP tools")
# Expected: Loaded 23 HubSpot MCP tools

# List tool names
for tool in tools:
    print(f"- {tool.name}")
```

**Expected Output**:
```
Loaded 23 HubSpot MCP tools
- hubspot-get-user-details
- hubspot-list-objects
- hubspot-search-objects
- hubspot-batch-create-objects
- hubspot-batch-update-objects
- hubspot-batch-read-objects
- hubspot-get-schemas
- hubspot-list-properties
- hubspot-get-property
- hubspot-create-property
- hubspot-update-property
- hubspot-batch-create-associations
- hubspot-list-associations
- hubspot-get-association-definitions
- hubspot-create-engagement
- hubspot-get-engagement
- hubspot-update-engagement
- hubspot-list-workflows
- hubspot-get-workflow
- hubspot-generate-feedback-link
- hubspot-get-link
```

### Test 2: Validate Authentication

```python
# Test user details retrieval
user_details_tool = next(t for t in tools if t.name == "hubspot-get-user-details")
result = user_details_tool.invoke({})

print(f"Portal ID: {result.get('portalId')}")
print(f"UI Domain: {result.get('uiDomain')}")
print(f"Scopes: {result.get('scopes', [])}")
```

**Expected**: Portal ID, UI domain, list of scopes

### Test 3: Simple Search Query

```python
# Test search functionality
search_tool = next(t for t in tools if t.name == "hubspot-search-objects")

# Search for recent tickets
result = search_tool.invoke({
    "objectType": "tickets",
    "limit": 3,
    "properties": ["subject", "createdate"],
    "sorts": [{"propertyName": "createdate", "direction": "DESCENDING"}]
})

print(f"Found {len(result.get('results', []))} tickets")
```

**Expected**: List of recent tickets with subject and creation date

### Test 4: Link Generation

```python
# Get portal details first
user_details = user_details_tool.invoke({})
portal_id = user_details["portalId"]
ui_domain = user_details["uiDomain"]

# Generate link
link_tool = next(t for t in tools if t.name == "hubspot-get-link")
link = link_tool.invoke({
    "portalId": portal_id,
    "uiDomain": ui_domain,
    "objectTypeId": "0-5",  # Tickets
    "objectId": "12345"
})

print(f"Generated link: {link}")
```

**Expected**: Valid HubSpot URL (even if record doesn't exist)

### Test 5: Full Integration Test

Run a complete investigation using the HubSpot Agent:

```bash
# Start Product Oracle
python src/main.py

# In Slack, send a test query:
"Investigate recent high-priority tickets in HubSpot"
```

**Expected Behavior**:
1. Agent loads 23 HubSpot tools
2. Authenticates with user details
3. Searches for tickets
4. Generates links for found records
5. Presents findings with clickable links

---

## Part 7: Troubleshooting

Common issues and solutions for the HubSpot MCP integration.

### Issue 1: "HUBSPOT_PRIVATE_APP_ACCESS_TOKEN not found"

**Symptoms**:
```
Warning: HUBSPOT_PRIVATE_APP_ACCESS_TOKEN not found in environment
Loaded 0 HubSpot MCP tools
```

**Causes**:
- Token not set in `.env` file
- Typo in environment variable name
- `.env` file not in project root

**Solutions**:

1. **Verify `.env` file location**:
   ```bash
   ls -la .env
   # Should be in project root
   ```

2. **Check variable name** (exact match required):
   ```bash
   grep HUBSPOT_PRIVATE_APP_ACCESS_TOKEN .env
   ```

3. **Verify token format**:
   ```bash
   # Should start with: pat-na1-
   # Example: HUBSPOT_PRIVATE_APP_ACCESS_TOKEN=pat-na1-abc123...
   ```

4. **Restart application** after modifying `.env`

### Issue 2: "Invalid access token" or 401 Errors

**Symptoms**:
```
Error loading HubSpot MCP tools: 401 Unauthorized
Authentication failed
```

**Causes**:
- Token was regenerated in HubSpot
- Token was deleted/revoked
- Token copied incorrectly (truncated, extra spaces)

**Solutions**:

1. **Regenerate token**:
   - Go to HubSpot Settings → Integrations → Private Apps
   - Click your app → Actions → Regenerate token
   - Copy new token immediately
   - Update `.env` with new token

2. **Verify token has no extra characters**:
   ```bash
   # Check for spaces or newlines
   cat .env | grep HUBSPOT_PRIVATE_APP_ACCESS_TOKEN | od -c
   ```

3. **Test token directly** with curl:
   ```bash
   curl -H "Authorization: Bearer YOUR_TOKEN" \
        https://api.hubapi.com/crm/v3/objects/contacts?limit=1
   ```

### Issue 3: NPX/Node.js Errors

**Symptoms**:
```
Error: command not found: npx
Node.js not installed
```

**Causes**:
- Node.js not installed
- Node.js version too old
- NPX not in PATH

**Solutions**:

1. **Install Node.js** (v16+ recommended):
   ```bash
   # macOS (Homebrew)
   brew install node
   
   # Ubuntu/Debian
   sudo apt-get install nodejs npm
   
   # Windows
   # Download from nodejs.org
   ```

2. **Verify installation**:
   ```bash
   node --version  # Should be v16.0.0 or higher
   npm --version
   npx --version
   ```

3. **Test NPX directly**:
   ```bash
   npx -y @hubspot/mcp-server --help
   ```

### Issue 4: "Insufficient Scopes" Errors

**Symptoms**:
```
Error: This app does not have the required scopes
403 Forbidden: Missing scope crm.objects.tickets.read
```

**Causes**:
- Required scopes not added to private app
- Token generated before scopes were added

**Solutions**:

1. **Review required scopes** in private app:
   - HubSpot Settings → Integrations → Private Apps
   - Click app → Scopes tab
   - Verify all required scopes are checked

2. **Add missing scopes**:
   - Check required scope in error message
   - Add scope in app settings
   - **Regenerate token** (important!)
   - Update `.env` with new token

3. **Common required scopes**:
   ```
   crm.objects.contacts.read
   crm.objects.companies.read
   crm.objects.deals.read
   crm.objects.tickets.read  # Mandatory
   ```

### Issue 5: Tool Loading Hangs or Times Out

**Symptoms**:
```
Loading HubSpot MCP tools...
(hangs for 30+ seconds, then times out)
```

**Causes**:
- Network connectivity issues
- NPX downloading package
- Firewall blocking npm registry
- Corporate proxy issues

**Solutions**:

1. **Check network connectivity**:
   ```bash
   curl -I https://registry.npmjs.org
   ```

2. **Test npm registry access**:
   ```bash
   npm config get registry
   # Should be: https://registry.npmjs.org/
   ```

3. **Configure proxy** (if behind corporate firewall):
   ```bash
   npm config set proxy http://proxy.company.com:8080
   npm config set https-proxy http://proxy.company.com:8080
   ```

4. **Clear npm cache**:
   ```bash
   npm cache clean --force
   ```

5. **Pre-download package**:
   ```bash
   npx -y @hubspot/mcp-server --help
   # Downloads and caches package
   ```

### Issue 6: Memory or Performance Issues

**Symptoms**:
```
Memory overflow error
Process killed
Large tool outputs causing slowdowns
```

**Causes**:
- Large property lists (600+ properties)
- Excessive tool calls
- Large result sets returned

**Solutions**:

1. **Use property sampling first**:
   ```python
   # Instead of hubspot-list-properties (all properties)
   # Use hubspot-list-objects (sample records)
   samples = hubspot-list-objects(objectType="tickets", limit=3)
   ```

2. **Limit search results**:
   ```python
   # Keep limit reasonable
   result = hubspot-search-objects(
       objectType="tickets",
       limit=20  # Not 100
   )
   ```

3. **Respect 10 tool call limit** - Agent enforces this automatically

4. **Monitor memory usage**:
   ```bash
   # Check Python process memory
   ps aux | grep python
   ```

### Issue 7: Agent Not Using HubSpot Tools

**Symptoms**:
```
Agent completes investigation without using HubSpot tools
"No HubSpot data available" in findings
```

**Causes**:
- HubSpot tasks not assigned to agent
- Tools failed to load (check earlier errors)
- Investigation doesn't require HubSpot data

**Solutions**:

1. **Verify tools loaded**:
   ```python
   from src.mcp_servers.hubspot_mcp import setup_mcp_tools_sync
   tools = setup_mcp_tools_sync()
   print(len(tools))  # Should be 23
   ```

2. **Check investigation tasks** - Ensure HubSpot-related tasks exist

3. **Review agent logs** for tool call attempts

4. **Test with explicit HubSpot query**:
   ```
   "Search for high-priority tickets in HubSpot"
   ```

---

## Part 8: Security Considerations

Best practices for securing your HubSpot MCP integration.

### Private App Token Security

**1. Storage**

```bash
# ✅ CORRECT: In .env file with restrictive permissions
chmod 600 .env
cat .env | grep HUBSPOT_PRIVATE_APP_ACCESS_TOKEN

# ❌ WRONG: Hardcoded in source files
# HUBSPOT_TOKEN = "pat-na1-abc123..."  # NEVER DO THIS
```

**2. Version Control**

```bash
# Verify .env is gitignored
grep -q "^\.env$" .gitignore && echo "✅ Protected" || echo "❌ DANGER: Add to .gitignore"

# Check for accidental commits
git log --all --full-history -- .env
# Should return: (no results)
```

**3. Access Control**

- **Principle of Least Privilege**: Only grant scopes actually needed
- **Regular Scope Audits**: Review and remove unused scopes quarterly
- **Separate Environments**: Use different tokens for dev/prod

**4. Token Rotation**

```
Recommended Schedule:
- Development: Every 90 days
- Production: Every 60 days
- After team changes: Immediate
- Suspected exposure: Immediate
```

**Token Rotation Process**:
1. Generate new token in HubSpot (old token still works)
2. Update `.env` with new token
3. Test integration with new token
4. Revoke old token after confirming new token works

### Read-Only Access Philosophy

Product Oracle enforces read-only access to protect your CRM data:

**Why Read-Only**:
- **Investigation Safety**: Can't accidentally modify CRM records
- **Audit Confidence**: All changes require manual user action
- **Compliance**: Easier to audit and demonstrate data protection
- **Risk Reduction**: Limits potential damage from misconfiguration

**Write Tools Available but Unused**:
```python
# These tools exist in the MCP server but are NOT used:
# - hubspot-batch-create-objects
# - hubspot-batch-update-objects
# - hubspot-create-property
# - hubspot-update-property
# - hubspot-batch-create-associations
# - hubspot-create-engagement
# - hubspot-update-engagement
```

**Agent Enforcement**: The HubSpot Agent prompt explicitly prohibits write operations.

### Scope Minimization

**Start Minimal**:
```
Initial Setup (Minimum Viable):
✅ crm.objects.contacts.read
✅ crm.objects.companies.read
✅ crm.objects.deals.read
✅ crm.objects.tickets.read
```

**Add As Needed**:
```
Commerce Investigation:
+ crm.objects.products.read
+ crm.objects.orders.read
+ crm.objects.line_items.read

User Context:
+ crm.objects.users.read
+ crm.objects.owners.read
```

### Monitoring & Auditing

**1. API Usage Monitoring**

HubSpot provides API usage dashboards:
- Settings → Integrations → Private Apps → View app
- Monitor: Request volume, error rates, scope usage
- Set alerts for unusual patterns

**2. Access Logs**

Review who has access to credentials:
```bash
# Check .env file access
ls -la .env
# Should show: -rw------- (only owner can read/write)

# Check who can read .env
# Only authorized team members should have server access
```

**3. Incident Response**

If token exposure suspected:

1. **Immediate**: Revoke token in HubSpot
2. **Generate**: Create new token with same scopes
3. **Update**: Replace in `.env` file
4. **Investigate**: Check API logs for unauthorized usage
5. **Document**: Record incident and lessons learned
6. **Review**: Update access control procedures

### Compliance Considerations

**GDPR/Privacy**:
- Private app tokens access all data within scopes
- No user-level access control
- Consider data minimization in scope selection
- Document data access in privacy policies

**SOC 2/Security**:
- Token = credential requiring protection
- Implement token rotation procedures
- Monitor and log API access
- Encrypt .env files at rest (e.g., encrypted volumes)

---

## Part 9: Advanced Features & Best Practices

Optimize your HubSpot investigations with advanced techniques.

### Property Discovery Optimization

**Strategic Sampling Approach**:

```python
# Step 1: Quick sample (most efficient)
samples = hubspot-list-objects(
    objectType="tickets",
    limit=3  # Just 3 records
)
# Review: Which properties are populated?

# Step 2: Targeted search with discovered properties
results = hubspot-search-objects(
    objectType="tickets",
    filters=[...],
    properties=[
        "subject", "content",  # Discovered in samples
        "product_tag", "hs_ticket_priority"  # Known relevant
    ]
)

# Step 3: Only if needed - full property list
# (Use sparingly - 600+ properties returned)
if need_comprehensive_schema:
    all_props = hubspot-list-properties(objectType="tickets")
```

**Efficiency Gains**:
- Sample approach: ~1 tool call, minimal data
- Full property list: ~1 tool call, extensive data
- Strategic sampling reduces token usage by 80%

### Association Mapping Strategies

**Pattern 1: Ticket Investigation with Full Context**

```python
# 1. Find tickets
tickets = hubspot-search-objects(
    objectType="tickets",
    filters=[{"propertyName": "hs_ticket_priority", "operator": "EQ", "value": "HIGH"}],
    limit=5
)

# 2. For each ticket, map associations
for ticket in tickets:
    # Get associated contacts
    contact_ids = hubspot-list-associations(
        objectType="tickets",
        objectId=ticket["id"],
        toObjectType="contacts"
    )
    
    # Get associated companies
    company_ids = hubspot-list-associations(
        objectType="tickets",
        objectId=ticket["id"],
        toObjectType="companies"
    )
    
    # Batch retrieve details
    contacts = hubspot-batch-read-objects(
        objectType="contacts",
        ids=contact_ids,
        properties=["firstname", "lastname", "email"]
    )
    
    companies = hubspot-batch-read-objects(
        objectType="companies",
        ids=company_ids,
        properties=["name", "industry", "domain"]
    )
    
    # Generate links for all
    ticket_link = hubspot-get-link(
        portalId=portal_id,
        uiDomain=ui_domain,
        objectTypeId="0-5",
        objectId=ticket["id"]
    )
```

**Result**: Complete ticket context with customer and organization information.

**Pattern 2: Company-Centric Investigation**

```python
# Find companies matching criteria
companies = hubspot-search-objects(
    objectType="companies",
    filters=[{"propertyName": "industry", "operator": "EQ", "value": "Technology"}],
    limit=10
)

# For each company, get all associated contacts and deals
for company in companies:
    contacts = hubspot-list-associations(
        objectType="companies",
        objectId=company["id"],
        toObjectType="contacts"
    )
    
    deals = hubspot-list-associations(
        objectType="companies",
        objectId=company["id"],
        toObjectType="deals"
    )
```

**Result**: Organizational view with all relationships.

### Engagement Context Retrieval

**When to Use Engagements**:

✅ **Use When**:
- Need customer quotes or feedback
- Understanding decision rationale
- Investigating sentiment issues
- Reviewing conversation history
- Extracting action items

❌ **Skip When**:
- Structured data is sufficient
- Metrics-only investigation
- Time-constrained (engagements are costly)

**Efficient Engagement Retrieval**:

```python
# Engagements aren't directly searchable
# Must discover engagement IDs through associations or notes

# Method 1: Via associations (if engagement IDs known)
engagement = hubspot-get-engagement(engagementId="123456")

# Method 2: Via ticket/contact associations
# (Check HubSpot UI for engagement IDs)
```

**Best Practice**: Use engagements selectively for high-value context, not routine investigations.

### Custom Object Investigation

**Discovering Custom Objects**:

```python
# Step 1: Get all schemas
schemas = hubspot-get-schemas()

# Review: Standard objects (contacts, companies, deals, tickets)
#         + Custom objects (unique to your account)

# Step 2: Identify custom object
# Look for: objectTypeId starting with "2-" (custom objects)
# Example: "2-123456" = Custom "Projects" object

# Step 3: Investigate custom object
custom_objects = hubspot-list-objects(
    objectType="2-123456",  # Use discovered objectTypeId
    limit=5
)

# Step 4: Search custom objects
results = hubspot-search-objects(
    objectType="2-123456",
    filters=[...],
    properties=[...]  # Discovered from samples
)
```

### Workflow Investigation Patterns

**Use Case 1: Understanding Automation**

```python
# List all workflows
workflows = hubspot-list-workflows(limit=50)

# Filter for active workflows
active = [w for w in workflows if w["enabled"]]

# Get details for specific workflow
workflow_detail = hubspot-get-workflow(workflowId="12345")

# Analysis: Enrollment criteria, actions, timing
```

**Use Case 2: Debugging Process Issues**

```python
# When investigating "Why did this record change?"
# 1. Check if workflow exists for that object type
# 2. Review enrollment criteria
# 3. Map actions to observed changes
# 4. Check workflow execution history in HubSpot UI
```

### Link Generation Best Practices

**Pattern: Batch Link Generation**

```python
# Get portal details once
user_details = hubspot-get-user-details()
portal_id = user_details["portalId"]
ui_domain = user_details["uiDomain"]

# Generate links for multiple objects efficiently
object_type_map = {
    "contacts": "0-1",
    "companies": "0-2",
    "tickets": "0-5"
}

def generate_link(object_type, object_id):
    return hubspot-get-link(
        portalId=portal_id,
        uiDomain=ui_domain,
        objectTypeId=object_type_map[object_type],
        objectId=object_id
    )

# Use in findings
for ticket in results:
    link = generate_link("tickets", ticket["id"])
    # Include in report: [Ticket #{ticket['id']}]({link})
```

### Performance Optimization

**1. Minimize Tool Calls**

```python
# ❌ INEFFICIENT: Multiple single calls
contact1 = hubspot-get-object(objectType="contacts", objectId="1")
contact2 = hubspot-get-object(objectType="contacts", objectId="2")
contact3 = hubspot-get-object(objectType="contacts", objectId="3")

# ✅ EFFICIENT: Single batch call
contacts = hubspot-batch-read-objects(
    objectType="contacts",
    ids=["1", "2", "3"],
    properties=[...]
)
```

**2. Strategic Property Selection**

```python
# ❌ INEFFICIENT: Request all properties
result = hubspot-search-objects(
    objectType="tickets",
    properties=None  # Returns ALL properties
)

# ✅ EFFICIENT: Request only needed properties
result = hubspot-search-objects(
    objectType="tickets",
    properties=[
        "subject", "content", "hs_ticket_priority",
        "product_tag", "createdate"
    ]
)
```

**3. Smart Pagination**

```python
# Start with small limit for verification
initial = hubspot-search-objects(
    objectType="tickets",
    limit=10  # Small test
)

# If results look good, continue with pagination
if need_more:
    next_page = hubspot-search-objects(
        objectType="tickets",
        limit=20,
        after=initial["paging"]["next"]["after"]
    )
```

---

## Part 10: Next Steps & Resources

### Related Documentation

**Other MCP Servers**:
- [Slack MCP Configuration](./SLACK_MCP.md) - Team communication data
- [Jira MCP Configuration](./JIRA.md) - Project management data
- [Google Drive MCP Configuration](./GDRIVE.md) - Document and file access
- [MCP Servers Overview](./OVERVIEW.md) - Integration architecture

**Environment & Configuration**:
- [ENV_TEMPLATE.md](../reference/ENV_TEMPLATE.md) - Complete environment variable reference
- [Environment Variables Overview](../environment-variables/OVERVIEW.md) - Configuration guide

**Product Oracle Guides**:
- [Architecture Overview](../../getting-started/ARCHITECTURE.md) - System design and agent workflow
- [Security Best Practices](../../guides/SECURITY.md) - Comprehensive security guide
- [Troubleshooting Guide](../../guides/TROUBLESHOOTING.md) - General troubleshooting

### External Resources

**HubSpot MCP Server**:
- [npm Package](https://www.npmjs.com/package/@hubspot/mcp-server) - Official package page
- [HubSpot MCP Documentation](https://developers.hubspot.com/mcp) - Official HubSpot MCP docs
- [Integration Guide](https://developers.hubspot.com/docs/apps/developer-platform/build-apps/integrate-with-hubspot-mcp-server) - Setup instructions

**HubSpot API & Private Apps**:
- [HubSpot API Reference](https://developers.hubspot.com/docs/api/overview) - Complete API documentation
- [Private Apps Guide](https://developers.hubspot.com/docs/api/private-apps) - Authentication setup
- [CRM Search API](https://developers.hubspot.com/docs/api/crm/search) - Search capabilities
- [CRM Objects](https://developers.hubspot.com/docs/api/crm/understanding-the-crm) - CRM structure

**Model Context Protocol**:
- [MCP Specification](https://modelcontextprotocol.io/) - Protocol documentation
- [MCP Clients](https://modelcontextprotocol.io/clients) - Compatible applications

### Support & Feedback

**Product Oracle**:
- [GitHub Issues](https://github.com/your-org/product-oracle/issues) - Bug reports and feature requests
- [Documentation](../../getting-started/OVERVIEW.md) - Complete product documentation

**HubSpot MCP**:
- Use `hubspot-generate-feedback-link` tool to submit MCP feedback
- [HubSpot Developer Community](https://community.hubspot.com/t5/APIs-Integrations/ct-p/apis) - Developer support

### What's Next?

After configuring HubSpot MCP:

1. **Test Integration**: Run verification tests from Part 6
2. **Run Investigation**: Test with real HubSpot data
3. **Configure Other MCP Servers**: Add Slack, Jira, Google Drive as needed
4. **Customize Agent Prompts**: Tailor to your organization's needs
5. **Monitor Usage**: Track API calls and performance

### Completing MCP Server Setup

With HubSpot configured, you've completed all 4 MCP server integrations:

- ✅ **Slack MCP** - Team communication insights
- ✅ **HubSpot MCP** - CRM and customer data
- ✅ **Jira MCP** - Project management tracking
- ✅ **Google Drive MCP** - Document and file access

Your Product Oracle instance now has comprehensive access to business data across all major platforms!

---

## Summary

The HubSpot MCP integration provides Product Oracle with read-only access to your CRM data through 23 comprehensive tools. Key highlights:

**Simple Setup**:
- Create private app in HubSpot (5 minutes)
- Add token to `.env` (2 minutes)
- Tools load automatically via NPX (Node.js)

**Powerful Capabilities**:
- CRM object investigation (contacts, companies, deals, tickets)
- Property discovery and schema exploration
- Association mapping for relationship context
- Engagement retrieval for qualitative insights
- UI link generation for verification

**Security-First**:
- Read-only access (no write operations)
- Private app token authentication
- Account-wide access with scope control
- Token rotation and monitoring

**Integration Excellence**:
- 23 tools across 7 categories
- Efficient property discovery workflow
- Strategic association mapping
- 10 tool call limit for optimization

You're now ready to investigate HubSpot CRM data with Product Oracle!

---

*HubSpot MCP Server maintained by [HubSpot](https://hubspot.com) | Product Oracle v2 Integration Guide*
