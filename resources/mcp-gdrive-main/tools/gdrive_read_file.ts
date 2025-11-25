import { google } from "googleapis";
import { PDFExtract } from "pdf.js-extract";
import { GDriveReadFileInput, InternalToolResponse } from "./types.js";

export const schema = {
  name: "gdrive_read_file",
  description: "Read contents of a file from Google Drive",
  inputSchema: {
    type: "object",
    properties: {
      fileId: {
        type: "string",
        description: "ID of the file to read",
      },
    },
    required: ["fileId"],
  },
} as const;

const drive = google.drive("v3");

interface FileContent {
  uri?: string;
  mimeType: string;
  text?: string;
  blob?: string;
}

export async function readFile(
  args: GDriveReadFileInput,
): Promise<InternalToolResponse> {
  const result = await readGoogleDriveFile(args.fileId);
  
  // Build structured JSON response
  const response = {
    file: {
      id: args.fileId,
      name: result.name,
      webViewLink: result.webViewLink,
      mimeType: result.contents.mimeType,
    },
    content: result.contents.text || result.contents.blob,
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

async function readGoogleDriveFile(
  fileId: string,
): Promise<{ name: string; webViewLink: string; contents: FileContent }> {
  // First get file metadata to check mime type
  const file = await drive.files.get({
    fileId,
    fields: "mimeType,name,webViewLink",
    supportsAllDrives: true,
  });

  // For Google Docs/Sheets/etc we need to export
  if (file.data.mimeType?.startsWith("application/vnd.google-apps")) {
    let exportMimeType: string;
    switch (file.data.mimeType) {
      case "application/vnd.google-apps.document":
        exportMimeType = "text/markdown";
        break;
      case "application/vnd.google-apps.spreadsheet":
        exportMimeType = "text/csv";
        break;
      case "application/vnd.google-apps.presentation":
        exportMimeType = "text/plain";
        break;
      case "application/vnd.google-apps.drawing":
        exportMimeType = "image/png";
        break;
      default:
        exportMimeType = "text/plain";
    }

    const res = await drive.files.export(
      { fileId, mimeType: exportMimeType },
      { responseType: "text" },
    );

    return {
      name: file.data.name || fileId,
      webViewLink: file.data.webViewLink || "",
      contents: {
        mimeType: exportMimeType,
        text: res.data as string,
      },
    };
  }

  // For regular files download content
  const res = await drive.files.get(
    { fileId, alt: "media", supportsAllDrives: true },
    { responseType: "arraybuffer" },
  );
  const mimeType = file.data.mimeType || "application/octet-stream";
  const content = Buffer.from(res.data as ArrayBuffer);

  // Handle PDF files with text extraction
  if (mimeType === "application/pdf") {
    try {
      const pdfExtract = new PDFExtract();
      const data = await pdfExtract.extractBuffer(content);
      
      // Extract text from all pages
      const text = data.pages
        .map((page: any) =>
          page.content.map((item: any) => item.str).join(" ")
        )
        .join("\n\n");
      
      return {
        name: file.data.name || fileId,
        webViewLink: file.data.webViewLink || "",
        contents: {
          mimeType: "text/plain",
          text: text,
        },
      };
    } catch (error) {
      // Graceful fallback to base64 if PDF extraction fails
      console.error(`PDF text extraction failed for ${fileId}:`, error);
      return {
        name: file.data.name || fileId,
        webViewLink: file.data.webViewLink || "",
        contents: {
          mimeType,
          blob: content.toString("base64"),
        },
      };
    }
  }

  // Handle text and other binary files
  const isText =
    mimeType.startsWith("text/") || mimeType === "application/json";

  return {
    name: file.data.name || fileId,
    webViewLink: file.data.webViewLink || "",
    contents: {
      mimeType,
      ...(isText
        ? { text: content.toString("utf-8") }
        : { blob: content.toString("base64") }),
    },
  };
}
