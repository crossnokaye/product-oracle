import { google } from "googleapis";
import { GDriveSearchInput, InternalToolResponse } from "./types.js";

export const schema = {
  name: "gdrive_search",
  description: "Search for files in Google Drive with enhanced filtering capabilities",
  inputSchema: {
    type: "object",
    properties: {
      query: {
        type: "string",
        description: "Search query",
      },
      pageToken: {
        type: "string",
        description: "Token for the next page of results",
        optional: true,
      },
      pageSize: {
        type: "number",
        description: "Number of results per page (max 100)",
        optional: true,
      },
      searchType: {
        type: "string",
        enum: ["name", "fullText", "both"],
        description: "Search type: 'name' (file names only), 'fullText' (search inside document content), or 'both'. Default: 'name'",
        optional: true,
      },
      mimeType: {
        type: "string",
        description: "Filter by file type. Use friendly names like 'document', 'spreadsheet', 'presentation', 'folder', 'pdf', 'form', 'drawing' or provide a full MIME type",
        optional: true,
      },
      modifiedAfter: {
        type: "string",
        description: "Return files modified after this date (ISO 8601 format, e.g., '2024-01-01T00:00:00')",
        optional: true,
      },
      modifiedBefore: {
        type: "string",
        description: "Return files modified before this date (ISO 8601 format)",
        optional: true,
      },
      createdAfter: {
        type: "string",
        description: "Return files created after this date (ISO 8601 format)",
        optional: true,
      },
      createdBefore: {
        type: "string",
        description: "Return files created before this date (ISO 8601 format)",
        optional: true,
      },
      orderBy: {
        type: "string",
        enum: ["modifiedTime", "createdTime", "name", "quotaBytesUsed"],
        description: "Sort results by field. Default: 'modifiedTime'",
        optional: true,
      },
      orderDirection: {
        type: "string",
        enum: ["asc", "desc"],
        description: "Sort direction: 'asc' (ascending) or 'desc' (descending). Default: 'desc'",
        optional: true,
      },
    },
    required: ["query"],
  },
} as const;

// Helper function to map friendly MIME type names to actual MIME types
function getMimeType(mimeTypeInput: string): string {
  const mimeTypeMap: Record<string, string> = {
    "document": "application/vnd.google-apps.document",
    "spreadsheet": "application/vnd.google-apps.spreadsheet",
    "presentation": "application/vnd.google-apps.presentation",
    "folder": "application/vnd.google-apps.folder",
    "pdf": "application/pdf",
    "form": "application/vnd.google-apps.form",
    "drawing": "application/vnd.google-apps.drawing",
    "photo": "application/vnd.google-apps.photo",
    "video": "application/vnd.google-apps.video",
    "audio": "application/vnd.google-apps.audio",
  };

  // Return mapped value if it exists, otherwise return the input (assuming it's a full MIME type)
  return mimeTypeMap[mimeTypeInput.toLowerCase()] || mimeTypeInput;
}

// Helper function to build the search query
function buildSearchQuery(args: GDriveSearchInput): string {
  const conditions: string[] = [];
  const userQuery = args.query.trim();

  // Handle text search based on searchType parameter
  if (userQuery) {
    const escapedQuery = userQuery.replace(/\\/g, "\\\\").replace(/'/g, "\\'");
    const searchType = args.searchType || "name";

    switch (searchType) {
      case "name":
        conditions.push(`name contains '${escapedQuery}'`);
        break;
      case "fullText":
        conditions.push(`fullText contains '${escapedQuery}'`);
        break;
      case "both":
        conditions.push(`(name contains '${escapedQuery}' or fullText contains '${escapedQuery}')`);
        break;
    }
  }

  // MIME type filtering
  if (args.mimeType) {
    const actualMimeType = getMimeType(args.mimeType);
    conditions.push(`mimeType = '${actualMimeType}'`);
  }

  // Date filtering - modified time
  if (args.modifiedAfter) {
    conditions.push(`modifiedTime > '${args.modifiedAfter}'`);
  }
  if (args.modifiedBefore) {
    conditions.push(`modifiedTime < '${args.modifiedBefore}'`);
  }

  // Date filtering - created time
  if (args.createdAfter) {
    conditions.push(`createdTime > '${args.createdAfter}'`);
  }
  if (args.createdBefore) {
    conditions.push(`createdTime < '${args.createdBefore}'`);
  }

  // Always exclude trashed files
  conditions.push("trashed = false");

  // Combine all conditions with AND
  return conditions.join(" and ");
}

export async function search(
  args: GDriveSearchInput,
): Promise<InternalToolResponse> {
  const drive = google.drive("v3");

  // Build the search query using helper function
  const searchQuery = buildSearchQuery(args);

  // Build orderBy parameter
  const orderBy = args.orderBy || "modifiedTime";
  const orderDirection = args.orderDirection || "desc";
  const orderByParam = `${orderBy} ${orderDirection}`;

  const res = await drive.files.list({
    q: searchQuery,
    pageSize: args.pageSize || 10,
    pageToken: args.pageToken,
    orderBy: orderByParam,
    fields: "nextPageToken, files(id, name, mimeType, modifiedTime, createdTime, size, webViewLink)",
    supportsAllDrives: true,
    includeItemsFromAllDrives: true,
    corpora: 'allDrives',
  });

  // Build structured JSON response
  const results = res.data.files?.map((file: any) => ({
    id: file.id,
    name: file.name,
    mimeType: file.mimeType,
    webViewLink: file.webViewLink,
    modifiedTime: file.modifiedTime,
    createdTime: file.createdTime,
    size: file.size,
  })) || [];

  const response = {
    results: results,
    totalResults: results.length,
    nextPageToken: res.data.nextPageToken || null,
    searchQuery: searchQuery, // Include the generated query for debugging
  };

  return {
    content: [
      {
        type: "text",
        text: JSON.stringify(response, null, 2),
      },
    ],
    isError: false,
  };
}
