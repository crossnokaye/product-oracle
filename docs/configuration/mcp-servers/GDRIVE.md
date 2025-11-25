# Google Drive MCP Configuration Guide

**Complete setup guide for Google Drive integration with Product Oracle v2**

---

## Overview

**Implementation**: Product Oracle uses a customized version of the Google Drive MCP server, originally developed by Anthropic and extended by Isaac Phi ([@isaacphi/mcp-gdrive](https://github.com/isaacphi/mcp-gdrive)), with critical enhancements by Joshua Nelson ([@asherjn/mcp-gdrive-service-account](https://github.com/AsherJN/mcp-gdrive-service-account)) to support service account authentication and advanced search capabilities.

**What This Integration Provides**:
- **Qualitative Data Access**: Read internal documents, meeting notes, stakeholder interviews, and research findings
- **Strategic Context**: Access product context, research synthesis, and cross-meeting insights
- **Spreadsheet Analysis**: Read Google Sheets with aggregated data and tracking spreadsheets
- **Advanced Search**: Filter by file type, date ranges, and search inside document content
- **Citation Support**: All tool responses include webViewLink URLs for report citations

**Critical Enhancement**: Unlike the public OAuth-based implementation, Product Oracle uses **service account authentication** for automated, production-ready deployments.

**Time to Complete**: 20-30 minutes (includes GCP setup, service account configuration, and local server build)

### Prerequisites

Before starting, ensure you have:
- [ ] Google Cloud Platform account with project creation permissions
- [ ] Google Drive with files you want to access
- [ ] AWS Secrets Manager access (for cloud deployments) OR local file system access (for development)
- [ ] Node.js 16+ installed (`node --version`)
- [ ] npm installed (`npm --version`)
- [ ] Git (for cloning if needed)

---

## Part 1: Service Account Setup

### Critical Distinction: Service Account vs OAuth

**Public mcp-gdrive** ([@isaacphi](https://github.com/isaacphi/mcp-gdrive)):
- OAuth authentication (browser-based)
- User tokens stored in local files
- Manual authentication flow
- Great for personal use

**Product Oracle** ([@asherjn](https://github.com/AsherJN/mcp-gdrive-service-account)):
- Service account authentication (automated)
- No browser interaction required
- Perfect for CI/CD pipelines and production deployments
- Automatic authentication via AWS Secrets Manager

### Step 1: Create Google Cloud Project

1. Navigate to [Google Cloud Console](https://console.cloud.google.com)
2. Click **Create Project**
3. Enter project name (e.g., "Product Oracle GDrive")
4. Click **Create**
5. Wait for project creation to complete

### Step 2: Enable Required APIs

Enable three Google APIs for your project:

1. [Enable Google Drive API](https://console.cloud.google.com/apis/library/drive.googleapis.com)
   - Search for "Google Drive API"
   - Click **Enable**

2. [Enable Google Sheets API](https://console.cloud.google.com/apis/library/sheets.googleapis.com)
   - Search for "Google Sheets API"
   - Click **Enable**

3. [Enable Google Docs API](https://console.cloud.google.com/apis/library/docs.googleapis.com)
   - Search for "Google Docs API"
   - Click **Enable**

### Step 3: Create Service Account

1. Navigate to [IAM & Admin → Service Accounts](https://console.cloud.google.com/iam-admin/serviceaccounts)
2. Click **Create Service Account**
3. Enter service account details:
   - **Name**: `product-oracle-gdrive` (or your preference)
   - **Description**: "Service account for Product Oracle Google Drive access"
4. Click **Create and Continue**
5. **Skip** role assignment (not needed for Drive access)
6. Click **Done**

### Step 4: Generate Service Account Key

1. Click on your newly created service account
2. Go to **Keys** tab
3. Click **Add Key → Create new key**
4. Select **JSON** format
5. Click **Create**
6. **Save the downloaded JSON file securely** - you'll need this

The JSON file contains critical authentication information:
```json
{
  "type": "service_account",
  "project_id": "your-project-id",
  "private_key_id": "...",
  "private_key": "-----BEGIN PRIVATE KEY-----\n...",
  "client_email": "product-oracle-gdrive@your-project.iam.gserviceaccount.com",
  "client_id": "...",
  ...
}
```

**🔑 Critical Field**: The `client_email` field is the email address you'll use to share Drive files.

### Step 5: Share Google Drive Files with Service Account

**CRITICAL**: The service account can only access files explicitly shared with it. Service accounts don't have their own Google Drive - they access files shared by users.

1. **Find the service account email** in the JSON file (`client_email` field)
   - Example: `product-oracle-gdrive@your-project.iam.gserviceaccount.com`

2. **Share Drive files** (individual files or entire folders):
   - Right-click file/folder in Google Drive
   - Click **Share**
   - Paste the service account email
   - Set permissions:
     - **Viewer**: Read-only (recommended for Product Oracle)
     - **Editor**: Read + write (not needed for investigations)
   - **Uncheck** "Notify people" (service accounts don't receive emails)
   - Click **Share**

3. **Verification**:
   - Service accounts won't appear in Drive interface
   - Files must be shared BEFORE accessing through MCP server
   - Share parent folders to grant access to all contained files

**Security Best Practice**: Only share folders containing data needed for investigations. Don't share entire "My Drive" unless necessary.

### Step 6: Store Service Account Credentials

#### For Local Development:

Place the JSON file in your project's `resources/` directory:
```bash
# From project root
cp ~/Downloads/your-service-account-key.json resources/gdrive-service-account.json

# Secure the file
chmod 600 resources/gdrive-service-account.json
```

The code automatically detects and uses this file location.

#### For Cloud Deployment (AWS):

Store the JSON content in AWS Secrets Manager:

1. Navigate to AWS Secrets Manager in your deployment region
2. Click **Store a new secret**
3. Select **Other type of secret**
4. Paste the entire JSON file content as plaintext
5. Name the secret: `product-oracle/gdrive-service-account`
6. Click **Store**

Product Oracle automatically fetches this secret at startup when deployed to AWS.

**Environment Variable** (optional):
```bash
# If using a custom secret name
GDRIVE_SERVICE_ACCOUNT_SECRET=your-custom-secret-name

# If using a different local path
GOOGLE_SERVICE_ACCOUNT_JSON=/custom/path/to/service-account.json
```

---

## Part 2: MCP Server Build

The Google Drive MCP server is a Node.js application that must be built locally before use.

### Step 1: Navigate to MCP Server Directory

```bash
# From project root
cd resources/mcp-gdrive-main
```

### Step 2: Install Dependencies

```bash
npm install
```

This installs all required packages, including:
- `@google-cloud/local-auth`: Service account authentication
- `googleapis`: Google Drive API client
- `@modelcontextprotocol/sdk`: MCP protocol implementation
- `pdf.js-extract`: PDF text extraction (AsherJN enhancement)

### Step 3: Build the Server

```bash
npm run build
```

This compiles TypeScript to JavaScript in the `dist/` directory.

**Verify Success**:
```bash
ls dist/index.js
# Should output: dist/index.js
```

### Step 4: Architecture Overview

```
Python Agent (gdrive_agent.py)
    ↓
Python MCP Client (gdrive_mcp.py)
    ↓ spawns subprocess
Node.js MCP Server (dist/index.js)
    ↓ authenticates with
Service Account JSON
    ↓ calls
Google Drive API
```

**Key Points**:
- Python wrapper spawns Node.js server as subprocess
- Server runs in background during investigations
- Service account authentication happens automatically
- All communication via stdin/stdout (stdio transport)

---

## Part 3: Available Google Drive Tools

Product Oracle provides **3 read-only tools** for Google Drive investigations. All tools return JSON with webViewLink URLs for citation in reports.

### Tool 1: gdrive_search

**Purpose**: Search for files in Google Drive with advanced filtering and content search capabilities.

**Enhanced Features** (AsherJN v1.0.0):
- **Content search**: Search inside Google Docs/Sheets/Slides content, not just filenames
- **File type filtering**: Use friendly names like "document", "spreadsheet", "pdf"
- **Date filtering**: Find files modified or created within specific time ranges
- **Custom sorting**: Sort by date, name, or size with ascending/descending control
- **Pagination**: Handle large result sets with page tokens
- **URL links**: All results include webViewLink for direct browser access

**Parameters**:

1. **query** (required)
   - Search term or keywords
   - Simple queries work best (tool handles complex query building)
   - Example: `"customer feedback"`, `"Q4 planning"`, `"user research"`

2. **searchType** (optional, default: `"name"`)
   - `"name"`: Search only file names (fastest, most targeted)
   - `"fullText"`: Search inside document content (Google Docs/Sheets/Slides only)
   - `"both"`: Search both filenames and content
   - **Recommendation**: Start with `"name"`, use `"fullText"` if results insufficient

3. **mimeType** (optional)
   - Filter by file type using friendly names
   - Options:
     - `"document"` → Google Docs
     - `"spreadsheet"` → Google Sheets
     - `"presentation"` → Google Slides
     - `"folder"` → Folders
     - `"pdf"` → PDF files
     - `"form"` → Google Forms
     - `"drawing"` → Google Drawings
   - Can also use full MIME types (e.g., `"application/pdf"`)

4. **Date Filters** (optional, ISO 8601 format: `"2024-01-01T00:00:00"`)
   - `modifiedAfter`: Files modified after this date
   - `modifiedBefore`: Files modified before this date
   - `createdAfter`: Files created after this date
   - `createdBefore`: Files created before this date

5. **Sorting** (optional)
   - `orderBy`: `"modifiedTime"` (default), `"createdTime"`, `"name"`, `"quotaBytesUsed"`
   - `orderDirection`: `"desc"` (default, newest first), `"asc"` (oldest first)

6. **Pagination** (optional)
   - `pageSize`: Number of results per page (default 10, max 100)
   - `pageToken`: Token for next page (returned in response)

**Returns**: JSON with:
```json
{
  "results": [
    {
      "id": "1abc...",
      "name": "Customer Feedback Q4.docx",
      "mimeType": "application/vnd.google-apps.document",
      "webViewLink": "https://docs.google.com/document/d/1abc.../edit",
      "modifiedTime": "2024-10-15T14:30:00Z",
      "createdTime": "2024-10-01T09:00:00Z",
      "size": "45678"
    }
  ],
  "totalResults": 15,
  "nextPageToken": "token123...",
  "searchQuery": "name contains 'Customer Feedback'"
}
```

**Example Usage**:

```python
# In Agent - Basic filename search
result = tool_call("gdrive_search", {
    "query": "user interview"
})

# Search inside document content
result = tool_call("gdrive_search", {
    "query": "customer pain points",
    "searchType": "fullText"
})

# Find recent spreadsheets
result = tool_call("gdrive_search", {
    "query": "research tracking",
    "mimeType": "spreadsheet",
    "modifiedAfter": "2024-10-01T00:00:00"
})

# Combined filters for targeted search
result = tool_call("gdrive_search", {
    "query": "product requirements",
    "searchType": "both",
    "mimeType": "document",
    "modifiedAfter": "2024-09-01T00:00:00",
    "orderBy": "modifiedTime",
    "orderDirection": "desc"
})
```

**Use Cases**:
- Find documents by topic: `query="feature X feedback"`
- Locate recent updates: `modifiedAfter="2024-10-01T00:00:00"`
- Filter by type: `mimeType="spreadsheet"` for tracking sheets
- Content search: `searchType="fullText"` for keyword-in-document searches

**Best Practices**:
- ✅ Use `searchType="name"` for initial searches (faster)
- ✅ Apply `mimeType` filter when you know the file type
- ✅ Use date filters to focus on recent documents
- ✅ Keep pageSize small (10-20) for sampling
- ❌ Avoid overly broad queries without filters
- ❌ Don't search inside content unless necessary (slower)

---

### Tool 2: gdrive_read_file

**Purpose**: Read the full content of a specific Google Drive file.

**Enhanced Features** (AsherJN v1.0.0):
- **PDF text extraction**: Automatically extracts readable text from PDFs (fixed via pdf.js-extract)
- **Markdown conversion**: Google Docs automatically converted to clean markdown
- **URL links**: Response includes webViewLink for easy report citations

**Parameters**:
- `fileId` (required): The ID of the file to read (obtained from search results)

**Supported File Types**:
- **Google Docs**: Converted to markdown with full formatting
- **PDF files**: Text extraction (if PDF contains searchable text)
- **Plain text files**: Raw content
- **Not supported**: Images, videos, binary files (returns error)

**Returns**: JSON with:
```json
{
  "file": {
    "id": "1abc...",
    "name": "Customer Interview Notes.docx",
    "webViewLink": "https://docs.google.com/document/d/1abc.../edit",
    "mimeType": "application/vnd.google-apps.document"
  },
  "content": "# Customer Interview Notes\n\n## Key Insights\n- Pain point 1...\n- Pain point 2...\n\n## Quotes\n> Customer: \"We really need...\"\n"
}
```

**Example Usage**:

```python
# In Agent - Read a Google Doc
result = tool_call("gdrive_read_file", {
    "fileId": "1abc123def456..."
})

# Access the content
content = result["content"]
web_link = result["file"]["webViewLink"]
```

**Use Cases**:
- Read meeting notes: Extract insights from stakeholder meetings
- Review interviews: Analyze customer interview transcripts
- Get context: Read product requirement documents
- Extract quotes: Find specific customer feedback quotes

**Best Practices**:
- ✅ Only read files directly relevant to your investigation
- ✅ Sample 2-3 representative documents rather than reading all
- ✅ Use webViewLink in citations for traceability
- ❌ Don't read entire lengthy documents if summary would suffice
- ❌ Avoid reading binary files (check mimeType first)

---

### Tool 3: gsheets_read

**Purpose**: Read structured data from Google Spreadsheets.

**Enhanced Features** (AsherJN v1.0.0):
- **URL links**: Response includes spreadsheet webViewLink for citations

**Parameters**:

1. **spreadsheetId** (required)
   - The spreadsheet ID (obtained from search results)

2. **ranges** (optional)
   - Array of A1 notation ranges
   - Example: `["Sheet1!A1:D10", "Summary!A1:B20"]`
   - If not provided, reads entire first sheet

3. **sheetId** (optional)
   - Specific sheet ID to read
   - Use when you know which sheet contains relevant data

**Returns**: JSON with:
```json
{
  "spreadsheet": {
    "id": "1xyz...",
    "webViewLink": "https://docs.google.com/spreadsheets/d/1xyz.../edit"
  },
  "sheets": [
    {
      "title": "User Research Tracking",
      "data": [
        ["Date", "Participant", "Key Finding", "Priority"],
        ["2024-10-15", "User A", "Needs feature X", "High"],
        ["2024-10-14", "User B", "Confused by UI", "Medium"]
      ],
      "rowCount": 50,
      "columnCount": 4
    }
  ]
}
```

**Example Usage**:

```python
# In Agent - Read entire first sheet
result = tool_call("gsheets_read", {
    "spreadsheetId": "1xyz789..."
})

# Read specific range
result = tool_call("gsheets_read", {
    "spreadsheetId": "1xyz789...",
    "ranges": ["Summary!A1:E50"]
})
```

**Use Cases**:
- Read research tracking sheets: Get aggregated interview insights
- Extract metrics: Pull data from tracking spreadsheets
- Review summaries: Read synthesis sheets that consolidate findings
- Get context: Access reference data and categorizations

**Best Practices**:
- ✅ Specify ranges to reduce data volume
- ✅ Prefer spreadsheets over individual documents (often more aggregated)
- ✅ Use for structured data that's been pre-organized
- ❌ Don't read entire massive spreadsheets without ranges
- ❌ Avoid using this for unstructured notes (use gdrive_read_file instead)

---

### Tool NOT Used: gsheets_update_cell

**Status**: Available in MCP server but **NOT USED** by Product Oracle

**Why Read-Only**:
- Product Oracle operates in read-only mode for safety
- Write operations could corrupt investigation tracking sheets
- All external integrations follow read-only principle
- If write access needed, use Google Sheets UI directly

---

## Part 4: Python Integration

### MCP Server Wrapper (gdrive_mcp.py)

The Python MCP client manages the Node.js server lifecycle:

```python
# Key components:
# 1. Service account file management
# 2. Node.js subprocess spawning
# 3. Tool wrapping for sync/async compatibility
# 4. Automatic authentication

# Server starts automatically when agent initializes
client = MultiServerMCPClient({
    "gdrive": {
        "command": "node",
        "args": ["/path/to/dist/index.js"],
        "transport": "stdio",
        "env": {
            "GOOGLE_SERVICE_ACCOUNT_JSON": "/path/to/service-account.json"
        }
    }
})
```

**Service Account Discovery**:
1. Checks local file: `resources/gdrive-service-account.json`
2. If not found, fetches from AWS Secrets Manager
3. Stores temporarily with secure permissions (chmod 600)
4. Passes path to Node.js server via environment variable

**Sync/Async Compatibility**:
- MCP tools are async-only by default
- Wrapper creates sync-compatible versions for LangGraph
- Uses threading to run async tools in sync contexts
- Enables seamless integration with create_react_agent

### Google Drive Agent (gdrive_agent.py)

Specialized agent for qualitative data investigation:

**Focus Areas**:
- Meeting notes and stakeholder interviews
- Customer feedback documents
- Research findings and synthesis
- Product context documentation
- Cross-meeting patterns and themes

**Investigation Strategy**:
- Strategic search using enhanced filters
- Targeted document reading (sampling over exhaustive)
- Cross-document synthesis for patterns
- Qualitative insight extraction ("why" not just "what")

**Tool Call Management**:
- **10 tool call limit** per investigation
- **ONE tool call at a time** (technical constraint)
- Dynamic prompts with remaining call counter
- Efficiency warnings as limit approaches

**Memory Management**:
- Automatic summarization of tool outputs >20K tokens
- Focuses on relevant excerpts for citations
- Preserves key quotes and themes

---

## Part 5: Testing & Verification

### Step 1: Verify Service Account File

**Local Development**:
```bash
# Check file exists
ls -l resources/gdrive-service-account.json

# Verify permissions (should be 600)
ls -l resources/gdrive-service-account.json
# Output: -rw------- 1 user group ... gdrive-service-account.json

# Validate JSON format
cat resources/gdrive-service-account.json | python -m json.tool
# Should output formatted JSON without errors
```

**AWS Deployment**:
```bash
# Verify secret exists in AWS Secrets Manager
aws secretsmanager describe-secret \
  --secret-id product-oracle/gdrive-service-account \
  --region us-west-2
```

### Step 2: Verify MCP Server Build

```bash
# Check dist directory
ls -l resources/mcp-gdrive-main/dist/

# Should see:
# index.js
# auth.js
# tools/ directory with .js files
```

### Step 3: Test Tool Loading

**Python REPL Test**:
```python
import asyncio
from src.mcp_servers.gdrive_mcp import setup_mcp_tools

# Load tools
tools = asyncio.run(setup_mcp_tools())

# Verify count (should be 4)
print(f"Loaded {len(tools)} tools")

# List tool names
for tool in tools:
    print(f"  - {tool.name}")

# Expected output:
# Loaded 4 tools
#   - gdrive_search
#   - gdrive_read_file
#   - gsheets_read
#   - gsheets_update_cell
```

### Step 4: Test Simple Search Query

**Via Slack Bot** (easiest method):
```
You: @ProductOracle Search Google Drive for documents about customer feedback

Bot: Starting investigation...
[Agent: gdrive]
[Tool: gdrive_search] Query: "customer feedback"
Results: Found 5 documents...
```

**Expected Behavior**:
- Agent successfully loads 4 tools
- Search executes without authentication errors
- Results include webViewLink URLs
- Files shared with service account appear in results

### Step 5: Verify File Access

Test reading a document:
```
You: @ProductOracle Read the customer feedback document from Drive

Bot: [Agent: gdrive]
[Tool: gdrive_search] Finding document...
[Tool: gdrive_read_file] Reading content...
Content: [Document text appears]
```

**Expected Behavior**:
- Document content successfully retrieved
- Google Docs converted to markdown
- PDFs extracted as text
- webViewLink included in response

---

## Part 6: Troubleshooting

### Issue: Service Account File Not Found

**Symptoms**:
```
[Google Drive MCP] Failed to load service account secret
FileNotFoundError: gdrive-service-account.json not found
```

**Solutions**:
1. **Check file location**:
   ```bash
   ls resources/gdrive-service-account.json
   ```

2. **Verify AWS secret** (cloud deployment):
   ```bash
   aws secretsmanager get-secret-value \
     --secret-id product-oracle/gdrive-service-account
   ```

3. **Check environment variable** (if using custom path):
   ```bash
   echo $GOOGLE_SERVICE_ACCOUNT_JSON
   ```

4. **Verify file permissions**:
   ```bash
   chmod 600 resources/gdrive-service-account.json
   ```

---

### Issue: Permission Denied (403 Errors)

**Symptoms**:
```
Error: The caller does not have permission
Details: File not shared with service account
```

**Solutions**:
1. **Verify file sharing**:
   - Open file in Google Drive
   - Check if service account email is in share list
   - Service account email format: `name@project.iam.gserviceaccount.com`

2. **Share the file**:
   - Right-click file/folder → Share
   - Add service account email
   - Set to "Viewer" permissions
   - Uncheck "Notify people"
   - Click Share

3. **Check parent folder permissions**:
   - If file is in a folder, folder must also be shared
   - Share parent folder to grant access to all contained files

4. **Verify service account email**:
   ```bash
   cat resources/gdrive-service-account.json | grep client_email
   ```

---

### Issue: MCP Server Build Failed

**Symptoms**:
```
npm ERR! Failed to compile TypeScript
Error: Cannot find module 'typescript'
```

**Solutions**:
1. **Clean and reinstall**:
   ```bash
   cd resources/mcp-gdrive-main
   rm -rf node_modules package-lock.json
   npm install
   npm run build
   ```

2. **Verify Node.js version**:
   ```bash
   node --version  # Should be 16.x or higher
   ```

3. **Check TypeScript installation**:
   ```bash
   npm list typescript
   ```

4. **Manual TypeScript install** (if needed):
   ```bash
   npm install --save-dev typescript
   npm run build
   ```

---

### Issue: PDF Extraction Errors

**Symptoms**:
```
Error extracting PDF: Cannot read PDF structure
Falling back to base64 encoding
```

**Solutions**:
1. **Verify PDF is text-based**:
   - Scanned PDFs without OCR cannot be extracted
   - Image-based PDFs will return base64 (unreadable)

2. **Check pdf.js-extract installation**:
   ```bash
   cd resources/mcp-gdrive-main
   npm list pdf.js-extract
   ```

3. **Rebuild with latest dependencies**:
   ```bash
   npm install
   npm run build
   ```

4. **Alternative**: Use Google Drive preview to convert PDF to Doc first

---

### Issue: Search Returns No Results

**Symptoms**:
```
Results: []
totalResults: 0
```

**Solutions**:
1. **Verify files are shared**:
   - Service account only sees files explicitly shared with it
   - Check sharing settings on files

2. **Check query syntax**:
   - Use simple keywords: `"customer feedback"`
   - Avoid complex operators: `NOT name contains 'X'`
   - Tool handles query building automatically

3. **Try different search types**:
   ```python
   # If name search fails, try fullText
   gdrive_search(query="keyword", searchType="fullText")
   ```

4. **Verify API is enabled**:
   - Ensure Google Drive API is enabled in GCP project
   - Check [API Dashboard](https://console.cloud.google.com/apis/dashboard)

---

### Issue: Authentication Failures

**Symptoms**:
```
Error: Invalid credentials
Status: 401 Unauthorized
```

**Solutions**:
1. **Check JSON file format**:
   ```bash
   python -m json.tool resources/gdrive-service-account.json
   # Should not show parsing errors
   ```

2. **Verify required fields**:
   ```bash
   cat resources/gdrive-service-account.json | grep -E "(type|project_id|private_key|client_email)"
   # All four should be present
   ```

3. **Regenerate key** (if corrupted):
   - Go to GCP → IAM & Admin → Service Accounts
   - Delete old key
   - Create new key
   - Update JSON file

4. **Check API enablement**:
   - Verify Google Drive API is enabled
   - Verify Google Sheets API is enabled
   - Verify Google Docs API is enabled

---

### Issue: Node.js Version Compatibility

**Symptoms**:
```
SyntaxError: Unexpected token 'export'
Error: Node.js version too old
```

**Solutions**:
1. **Check version**:
   ```bash
   node --version
   # Should be 16.0.0 or higher
   ```

2. **Update Node.js**:
   ```bash
   # Using nvm
   nvm install 18
   nvm use 18

   # Or via package manager (macOS)
   brew upgrade node
   ```

3. **Rebuild after upgrade**:
   ```bash
   cd resources/mcp-gdrive-main
   npm run build
   ```

---

## Part 7: Security Considerations

### Service Account Permissions

**Read-Only by Default**:
- Product Oracle only uses read operations
- `gsheets_update_cell` tool available but unused
- No write, delete, or modification operations
- Investigation data remains unchanged

**Minimum Viable Access**:
- Only share files/folders needed for investigations
- Don't share entire "My Drive" unless necessary
- Use "Viewer" permissions, not "Editor"
- Regularly audit which files are shared

### File Sharing Best Practices

**Folder-Level Sharing** (Recommended):
```
✅ Share "Product Management" folder → All contained files accessible
✅ Share "Research" folder → All interview notes accessible
❌ Don't share "My Drive" root → Too broad access
```

**Individual File Sharing**:
- Use for sensitive documents requiring granular control
- More maintenance overhead (must share each file)
- Better for temporary investigation access

**Share Review Checklist**:
- [ ] Only necessary folders/files shared
- [ ] Service account has "Viewer" permissions (not "Editor")
- [ ] No sensitive personal data in shared folders
- [ ] Share list reviewed quarterly

### Credential Security

**Service Account JSON**:
- Contains private key material
- Treat as highly sensitive (equivalent to passwords)
- Never commit to version control
- Store securely with restricted permissions

**Local Development**:
```bash
# Restrict file permissions
chmod 600 resources/gdrive-service-account.json

# Verify .gitignore includes it
cat .gitignore | grep gdrive-service-account.json

# Add if missing
echo "resources/gdrive-service-account.json" >> .gitignore
```

**Cloud Deployment**:
- Use AWS Secrets Manager (encrypted at rest)
- Enable secret rotation if supported
- Restrict IAM access to secret
- Enable CloudTrail logging for access audit

### Access Monitoring

**Google Workspace Audit Logs**:
1. Navigate to [Admin Console](https://admin.google.com)
2. Go to Reporting → Audit → Drive
3. Filter by service account email
4. Review file access patterns

**Monitor For**:
- Unexpected file access
- Access to non-investigation files
- High volume of read operations
- Access outside business hours

### Token Rotation

**Service Account Keys**:
- Google recommends key rotation every 90 days
- Unlike user tokens, service account keys don't expire automatically
- Manual rotation process:

1. Create new service account key in GCP
2. Update AWS Secrets Manager with new JSON
3. Deploy updated secret to production
4. Verify new key works
5. Delete old key from GCP

**Rotation Schedule**:
```
Day 0:   Create new key
Day 1:   Update AWS secret
Day 2:   Deploy to production
Day 3:   Verify functionality
Day 7:   Delete old key
```

---

## Part 8: Advanced Features

### Enhanced Search Strategies

**Content Search vs Filename Search**:

```python
# Filename search (fast, specific)
result = gdrive_search(
    query="Q4 Product Review",
    searchType="name"
)

# Content search (comprehensive, slower)
result = gdrive_search(
    query="competitive analysis",
    searchType="fullText"
)

# Both (most comprehensive)
result = gdrive_search(
    query="feature prioritization",
    searchType="both"
)
```

**Combining Multiple Filters**:

```python
# Find recent customer interview docs
result = gdrive_search(
    query="customer interview",
    mimeType="document",
    modifiedAfter="2024-09-01T00:00:00",
    orderBy="modifiedTime",
    orderDirection="desc",
    pageSize=10
)

# Find old planning spreadsheets
result = gdrive_search(
    query="roadmap",
    mimeType="spreadsheet",
    createdBefore="2024-01-01T00:00:00",
    orderBy="createdTime"
)
```

**Date Range Queries**:

```python
# Files modified in specific month
result = gdrive_search(
    query="sprint planning",
    modifiedAfter="2024-10-01T00:00:00",
    modifiedBefore="2024-10-31T23:59:59"
)
```

### Qualitative Data Investigation Patterns

**From GDrive Agent Context** (see `src/agents/gdrive_agent.py`):

Product Oracle's GDrive agent has contextual knowledge of organizational Drive structure:

**Key Folders Referenced**:
- **Product Management**: Product context, roadmaps, strategy docs
- **Employee Reference**: Templates, onboarding materials
- **Engineering**: Technical specs, architecture docs
- **Hackathon**: Innovation projects and prototypes
- **Operations**: Process documentation

**Important Files**:
- **User NPS Overview**: Customer satisfaction tracking and insights
- **Research Tracking Sheets**: Aggregated interview findings
- **Meeting Notes**: Stakeholder and customer conversations

**Strategic Search Patterns**:
```python
# For customer feedback
gdrive_search(query="NPS", mimeType="spreadsheet")
gdrive_search(query="user research", searchType="fullText")

# For product context
gdrive_search(query="product requirements", mimeType="document")
gdrive_search(query="roadmap", modifiedAfter="2024-09-01T00:00:00")

# For strategic insights
gdrive_search(query="stakeholder interview", searchType="fullText")
gdrive_search(query="cross-functional", mimeType="document")
```

---

## Part 9: Next Steps & External Resources

### Continue Configuration

After setting up Google Drive MCP, configure additional integrations:

1. **HubSpot MCP** → [HUBSPOT.md](./HUBSPOT.md)
   - CRM data and customer insights
   - 21+ tools for sales and support data

2. **Slack MCP** → [SLACK_MCP.md](./SLACK_MCP.md)
   - Team communications and discussions
   - 5 tools for channel analysis

3. **Jira MCP** → [JIRA.md](./JIRA.md)
   - Project management and issue tracking
   - 17 tools for agile workflow data

### Related Documentation

- **Environment Variables**: [ENV_TEMPLATE.md](../../reference/ENV_TEMPLATE.md)
  - Note: GDrive environment variables (local file path and AWS secret name) are optional
  - Default paths work for most deployments
- **Getting Started**: [OVERVIEW.md](../../getting-started/OVERVIEW.md)
- **Architecture**: [ARCHITECTURE.md](../../getting-started/ARCHITECTURE.md)
- **Security Best Practices**: [SECURITY.md](../../guides/SECURITY.md)

---

## Attribution & External Resources

### Anthropic Foundation

**Original MCP gdrive Implementation**:
- **Developer**: Anthropic, PBC
- **License**: MIT License
- **Description**: Core Google Drive API integration for MCP protocol
- **Key Contributions**: Basic authentication, file reading, sheets integration

### Isaac Phi Base Implementation

**Public OAuth-based MCP Server**:
- **Repository**: [github.com/isaacphi/mcp-gdrive](https://github.com/isaacphi/mcp-gdrive)
- **Version Used as Base**: v0.2.0
- **License**: MIT License
- **Description**: OAuth authentication, basic search and read functionality
- **Key Features**:
  - Browser-based authentication flow
  - User token management
  - Google Docs/Sheets reading
  - Basic search capabilities

**Documentation**: See repository README for OAuth setup guide

### AsherJN Enhancements (Product Oracle)

**Service Account & Advanced Features**:
- **Repository**: [github.com/AsherJN/mcp-gdrive-service-account](https://github.com/AsherJN/mcp-gdrive-service-account)
- **Package**: @asherjn/mcp-gdrive-service-account v1.0.0
- **Based On**: @isaacphi/mcp-gdrive v0.2.0
- **License**: MIT License with contributor copyright
- **Developer**: Joshua A. Nelson (AsherJN)

**Key Enhancements**:

1. **Service Account Authentication** (October 9, 2024)
   - Automatic service account detection via `GOOGLE_SERVICE_ACCOUNT_JSON`
   - No browser interaction required
   - Perfect for CI/CD pipelines and production deployments
   - AWS Secrets Manager integration
   - Full backward compatibility with OAuth2

2. **Advanced Search Filters** (October 10, 2024)
   - `searchType`: Content search inside documents ("fullText", "name", "both")
   - `mimeType`: Friendly file type names (document, spreadsheet, pdf)
   - Date filters: `modifiedAfter/Before`, `createdAfter/Before` (ISO 8601)
   - Custom sorting: `orderBy` + `orderDirection`
   - Pagination support with `pageSize` and `pageToken`

3. **URL Links in Responses** (October 9, 2024)
   - Added `webViewLink` field to all search results
   - Changed output from plain text to JSON format
   - Structured responses with file metadata
   - Constructed spreadsheet URLs for citations
   - Enables clickable links in Product Oracle reports

4. **PDF Text Extraction Fix** (October 15, 2024)
   - Replaced broken `pdf-parse` library with `pdf.js-extract`
   - Fixed ES module initialization bugs
   - Automatic text extraction from all PDF pages
   - Graceful fallback to base64 on extraction failure
   - Built on Mozilla's pdf.js (more robust and actively maintained)

5. **Contextual Database Documentation** (October 10, 2024)
   - Documented Drive organizational structure in agent
   - Added strategic search guidance for specific folders
   - Important file references (User NPS Overview with ID)
   - Investigation strategy patterns
   - Enhanced agent prompt with contextual knowledge

**Technical Improvements**:
- ES module compatibility throughout
- Better error handling with TypeScript annotations
- Increased max_token limit from 8000 → 30000
- Full backward compatibility maintained

### Google APIs Documentation

Official Google Drive API documentation:

- **Google Drive API**: [developers.google.com/drive](https://developers.google.com/drive)
- **Google Sheets API**: [developers.google.com/sheets](https://developers.google.com/sheets)
- **Service Accounts**: [cloud.google.com/iam/docs/service-accounts](https://cloud.google.com/iam/docs/service-accounts)
- **Search Query Language**: [developers.google.com/drive/api/guides/search-files](https://developers.google.com/drive/api/guides/search-files)

---

## Summary

**What You've Accomplished**:
- ✅ Created Google Cloud project with required APIs enabled
- ✅ Generated service account with JSON credentials
- ✅ Shared Google Drive files with service account
- ✅ Stored credentials securely (local or AWS Secrets Manager)
- ✅ Built Node.js MCP server locally
- ✅ Verified tool loading and authentication
- ✅ Tested document search and reading

**Next Steps**:
1. Configure additional MCP servers (HubSpot, Slack, Jira)
2. Run test investigation via Slack bot
3. Review security and access patterns
4. Set up key rotation schedule

**Support**:
- Questions? Check [TROUBLESHOOTING.md](../../guides/TROUBLESHOOTING.md)
- Issues? See [FAQ.md](../../reference/FAQ.md)
- Need help? Open issue on GitHub

---

*Complete Google Drive MCP configuration guide for Product Oracle v2. For questions or improvements, see the [Product Oracle GitHub repository](https://github.com/asherjn/product-oracle).*
