// Define base types for our tool system
export interface Tool<T> {
  name: string;
  description: string;
  inputSchema: {
    type: "object";
    properties: Record<string, unknown>;
    required: readonly string[];
  };
  handler: (args: T) => Promise<InternalToolResponse>;
}

// Our internal tool response format
export interface InternalToolResponse {
  content: {
    type: string;
    text: string;
  }[];
  isError: boolean;
}

// Input types for each tool
export interface GDriveSearchInput {
  query: string;
  pageToken?: string;
  pageSize?: number;
  // Phase 2A enhancements
  searchType?: "name" | "fullText" | "both";  // Default: "name"
  mimeType?: string;  // Friendly names like "document", "spreadsheet", or full MIME type
  modifiedAfter?: string;  // ISO 8601 format
  modifiedBefore?: string;
  createdAfter?: string;
  createdBefore?: string;
  orderBy?: "modifiedTime" | "createdTime" | "name" | "quotaBytesUsed";
  orderDirection?: "asc" | "desc";  // Default: "desc"
}

export interface GDriveReadFileInput {
  fileId: string;
}

export interface GSheetsUpdateCellInput {
  fileId: string;
  range: string;
  value: string;
}

export interface GSheetsReadInput {
  spreadsheetId: string;
  ranges?: string[]; // Optional A1 notation ranges like "Sheet1!A1:B10"
  sheetId?: number; // Optional specific sheet ID
}
