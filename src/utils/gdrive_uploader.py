"""
Google Drive Uploader for Product Oracle Reports
Handles automatic archiving of investigation reports to Google Drive.
"""

import os
import logging
from typing import Optional, Dict, Any
from datetime import datetime
import asyncio
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2 import service_account
from google.auth.transport.requests import Request

logger = logging.getLogger(__name__)

# Google Drive API scopes
SCOPES = ['https://www.googleapis.com/auth/drive.file']

# Service account credentials path
SERVICE_ACCOUNT_FILE = os.path.join(
    os.path.dirname(__file__), 
    '..', '..', 
    'resources', 
    'gdrive-service-account.json'
)


def _get_credentials():
    """
    Get Google Drive API credentials from service account.
    
    Returns:
        Service account credentials
        
    Raises:
        FileNotFoundError: If service account file not found
        ValueError: If credentials are invalid
    """
    if not os.path.exists(SERVICE_ACCOUNT_FILE):
        raise FileNotFoundError(f"Service account file not found: {SERVICE_ACCOUNT_FILE}")
    
    try:
        credentials = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE,
            scopes=SCOPES
        )
        return credentials
    except Exception as e:
        logger.error(f"Failed to load service account credentials: {str(e)}")
        raise ValueError(f"Invalid service account credentials: {str(e)}")


def _get_drive_service():
    """
    Build and return Google Drive API service.
    
    Returns:
        Google Drive service object
    """
    credentials = _get_credentials()
    return build('drive', 'v3', credentials=credentials)


def _get_or_create_month_folder(service, root_folder_id: str, year_month: str) -> str:
    """
    Get or create a month folder in the format YYYY-MM.
    
    Args:
        service: Google Drive service object
        root_folder_id: ID of the root "Product Oracle Reports" folder
        year_month: Folder name in format "YYYY-MM" (e.g., "2025-10")
        
    Returns:
        Folder ID of the month folder
        
    Raises:
        Exception: If folder creation/retrieval fails
    """
    try:
        # Search for existing folder with this name under root
        query = (
            f"name='{year_month}' and "
            f"'{root_folder_id}' in parents and "
            f"mimeType='application/vnd.google-apps.folder' and "
            f"trashed=false"
        )
        
        results = service.files().list(
            q=query,
            spaces='drive',
            fields='files(id, name)'
        ).execute()
        
        files = results.get('files', [])
        
        if files:
            # Folder exists
            folder_id = files[0]['id']
            logger.info(f"Found existing month folder: {year_month} (ID: {folder_id})")
            return folder_id
        else:
            # Create new folder
            folder_metadata = {
                'name': year_month,
                'mimeType': 'application/vnd.google-apps.folder',
                'parents': [root_folder_id]
            }
            
            folder = service.files().create(
                body=folder_metadata,
                fields='id, name'
            ).execute()
            
            folder_id = folder['id']
            logger.info(f"Created new month folder: {year_month} (ID: {folder_id})")
            return folder_id
            
    except Exception as e:
        logger.error(f"Failed to get or create month folder {year_month}: {str(e)}")
        raise


def _sanitize_filename(filename: str) -> str:
    """
    Sanitize filename for Google Drive upload.
    
    Args:
        filename: Original filename
        
    Returns:
        Sanitized filename safe for Google Drive
    """
    # Remove invalid characters
    invalid_chars = ['/', '\\', ':', '*', '?', '"', '<', '>', '|']
    sanitized = filename
    for char in invalid_chars:
        sanitized = sanitized.replace(char, '_')
    
    # Limit length
    if len(sanitized) > 200:
        sanitized = sanitized[:200]
    
    return sanitized


def _generate_filename(metadata: Dict[str, Any]) -> str:
    """
    Generate a descriptive filename for the report.
    
    Args:
        metadata: Report metadata containing investigation details
        
    Returns:
        Generated filename (without extension)
    """
    # Extract key components
    query = metadata.get('query', 'Investigation')
    date_str = metadata.get('report_date', datetime.now().strftime('%Y-%m-%d'))
    user_name = metadata.get('user_name', 'unknown')
    
    # Create descriptive filename
    # Format: Report_Query-Summary_User_Date
    query_summary = query[:50] if len(query) > 50 else query
    query_summary = _sanitize_filename(query_summary)
    
    filename = f"Report_{query_summary}_{user_name}_{date_str}"
    filename = _sanitize_filename(filename)
    
    return filename


def _upload_file_to_folder(
    service,
    file_path: str,
    folder_id: str,
    filename: str
) -> Dict[str, str]:
    """
    Upload a file to a specific Google Drive folder.
    
    Args:
        service: Google Drive service object
        file_path: Local path to the file
        folder_id: Google Drive folder ID
        filename: Name for the file in Google Drive
        
    Returns:
        Dict with file_id and web_view_link
        
    Raises:
        Exception: If upload fails
    """
    try:
        file_metadata = {
            'name': filename,
            'parents': [folder_id]
        }
        
        media = MediaFileUpload(
            file_path,
            mimetype='application/pdf',
            resumable=True
        )
        
        file = service.files().create(
            body=file_metadata,
            media_body=media,
            fields='id, webViewLink'
        ).execute()
        
        file_id = file.get('id')
        web_view_link = file.get('webViewLink')
        
        logger.info(f"Successfully uploaded file: {filename} (ID: {file_id})")
        
        return {
            'file_id': file_id,
            'web_view_link': web_view_link
        }
        
    except Exception as e:
        logger.error(f"Failed to upload file {filename}: {str(e)}")
        raise


async def upload_report_to_gdrive(
    pdf_path: str,
    metadata: Dict[str, Any],
    root_folder_id: str
) -> Optional[str]:
    """
    Upload investigation report PDF to Google Drive with month/year organization.
    
    This function:
    1. Creates or finds the appropriate year-month folder (e.g., "2025-10")
    2. Uploads the PDF to that folder
    3. Returns a shareable link
    
    This is designed to run in the background without blocking the main investigation.
    
    Args:
        pdf_path: Local path to the PDF file
        metadata: Report metadata containing investigation details
        root_folder_id: ID of the root "Product Oracle Reports" folder
        
    Returns:
        Google Drive web view link if successful, None if failed
    """
    try:
        # Run synchronous Google Drive operations in executor to avoid blocking
        loop = asyncio.get_event_loop()
        
        def _upload_sync():
            # Build service
            service = _get_drive_service()
            
            # Determine year-month folder name
            timestamp = metadata.get('end_time') or datetime.now().isoformat()
            dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            year_month = dt.strftime('%Y-%m')
            
            # Get or create month folder
            month_folder_id = _get_or_create_month_folder(service, root_folder_id, year_month)
            
            # Generate filename
            filename = _generate_filename(metadata)
            filename += '.pdf'
            
            # Upload file
            result = _upload_file_to_folder(
                service,
                pdf_path,
                month_folder_id,
                filename
            )
            
            return result['web_view_link']
        
        # Execute in thread pool to avoid blocking
        web_view_link = await loop.run_in_executor(None, _upload_sync)
        
        logger.info(f"Report archived to Google Drive: {web_view_link}")
        return web_view_link
        
    except FileNotFoundError as e:
        logger.error(f"PDF file not found for upload: {pdf_path}")
        return None
    except Exception as e:
        logger.error(f"Failed to upload report to Google Drive: {str(e)}")
        return None


async def get_archive_folder_link(root_folder_id: str) -> str:
    """
    Generate a link to the archive folder.
    
    Args:
        root_folder_id: ID of the root "Product Oracle Reports" folder
        
    Returns:
        Web view link to the folder
    """
    return f"https://drive.google.com/drive/folders/{root_folder_id}"
