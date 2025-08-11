"""
HubSpot MCP Server Configuration
Handles MCP client setup and tool loading for HubSpot integration.
"""

import os
from typing import List
from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient

# Load environment variables
load_dotenv()


async def setup_mcp_tools() -> List:
    """
    Configure MCP client and retrieve tools for HubSpot operations.
    
    This function initializes the HubSpot MCP server with the appropriate
    authentication token and returns a list of available tools.
    
    Returns:
        List: List of MCP tools for HubSpot operations, or empty list if setup fails
    """
    
    # Get HubSpot private app access token from environment
    hubspot_token = os.getenv("HUBSPOT_PRIVATE_APP_ACCESS_TOKEN")
    
    if not hubspot_token:
        print("Warning: HUBSPOT_PRIVATE_APP_ACCESS_TOKEN not found in environment")
        return []
    
    # Configure MCP client with HubSpot server
    client = MultiServerMCPClient({
        "hubspot_server": {
            "command": "npx",
            "args": ["-y", "@hubspot/mcp-server"],
            "transport": "stdio",
            "env": {
                "PRIVATE_APP_ACCESS_TOKEN": hubspot_token
            }
        }
    })
    
    try:
        # Load and return available tools
        mcp_tools = await client.get_tools()
        print(f"Successfully loaded {len(mcp_tools)} HubSpot MCP tools")
        return mcp_tools
    except Exception as e:
        print(f"Error loading HubSpot MCP tools: {e}")
        # Return empty list as fallback - agent will work without tools but with limited functionality
        return []


# Optional: Export specific tool information for documentation
HUBSPOT_MCP_TOOLS = [
    "hubspot-get-user-details",      # Check authentication and get account info
    "hubspot-list-objects",           # List CRM records (contacts, companies, deals, tickets)
    "hubspot-search-objects",         # Search CRM records with specific criteria
    "hubspot-batch-read-objects",     # Get multiple records by ID
    "hubspot-get-schemas",            # Get object type definitions
    "hubspot-list-properties",        # Get property definitions for objects
    "hubspot-get-property",           # Get specific property details
    "hubspot-get-link",               # Generate HubSpot UI links for records
]

# Pipeline configuration constants
PRODUCT_PIPELINE_ID = "689603079"
PRODUCT_PIPELINE_STAGES = {
    "1009718373": "Product Request",
    "1009718374": "Under Review",
    "1009718375": "In Development",
    "1009718376": "Released",
    "1009740647": "Not Planned"
}
