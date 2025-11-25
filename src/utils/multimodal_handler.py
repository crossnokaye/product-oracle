"""
File Processing Handler for Product Oracle v2
Processes Slack file attachments into text format for investigation context.
Converts PDFs to text (with optional summarization) and images to markdown descriptions.
"""

import base64
import logging
from typing import List, Tuple, Dict, Any, Optional
from io import BytesIO
from langchain_core.messages import HumanMessage

logger = logging.getLogger(__name__)

# Configuration
PDF_SUMMARIZATION_THRESHOLD = 20000  # Characters - summarize PDFs above this size
MAX_TOTAL_FILE_CHARS = 180000  # Hard limit for all files combined

# Supported MIME types
SUPPORTED_MIME_TYPES = {
    'image/jpeg': 'image',
    'image/jpg': 'image',
    'image/png': 'image',
    'image/gif': 'image',
    'image/webp': 'image',
    'application/pdf': 'pdf',
    'text/plain': 'text',
    'text/markdown': 'text',
    'text/csv': 'text',
}


async def download_slack_file(app_client, file_info: Dict[str, Any]) -> Tuple[Optional[bytes], str, str]:
    """
    Download a file from Slack API using the app client.
    
    Args:
        app_client: Slack app client with files:read permissions
        file_info: File information from Slack event
    
    Returns:
        Tuple of (file_data, mime_type, filename)
    """
    file_id = file_info.get('id')
    filename = file_info.get('name', 'unknown')
    mime_type = file_info.get('mimetype', 'application/octet-stream')
    url_private = file_info.get('url_private')
    
    logger.info(f"Downloading file: {filename} (ID: {file_id}, MIME: {mime_type})")
    
    try:
        # Use Slack's files.info to get file details
        response = await app_client.files_info(file=file_id)
        
        if not response.get('ok'):
            error = response.get('error', 'Unknown error')
            logger.error(f"Failed to get file info for {filename}: {error}")
            return None, mime_type, filename
        
        file_data = response.get('file', {})
        url_private_download = file_data.get('url_private_download', url_private)
        
        # Download the actual file content
        import httpx
        import os
        
        bot_token = os.environ.get("STAGING_SLACK_BOT_TOKEN")
        
        async with httpx.AsyncClient() as client:
            headers = {"Authorization": f"Bearer {bot_token}"}
            file_response = await client.get(url_private_download, headers=headers)
            file_response.raise_for_status()
            
            file_bytes = file_response.content
            logger.info(f"Successfully downloaded {filename}: {len(file_bytes)} bytes")
            
            return file_bytes, mime_type, filename
            
    except Exception as e:
        logger.error(f"Error downloading file {filename}: {str(e)}")
        return None, mime_type, filename


async def extract_pdf_text(file_data: bytes, filename: str) -> str:
    """
    Extract text content from PDF using pdfplumber.
    
    Args:
        file_data: Raw PDF bytes
        filename: Name of the file for logging
    
    Returns:
        Extracted text as string
    """
    try:
        import pdfplumber
        
        text_parts = []
        with pdfplumber.open(BytesIO(file_data)) as pdf:
            for page_num, page in enumerate(pdf.pages, 1):
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(f"[Page {page_num}]\n{page_text}")
        
        full_text = "\n\n".join(text_parts)
        logger.info(f"Extracted {len(full_text)} characters from PDF: {filename}")
        return full_text
        
    except Exception as e:
        logger.error(f"Error extracting PDF text from {filename}: {str(e)}")
        return f"[Error extracting PDF text: {str(e)}]"


async def process_pdf_file(file_data: bytes, filename: str, query: str) -> str:
    """
    Extract and conditionally summarize PDF content.
    Summarizes if text exceeds PDF_SUMMARIZATION_THRESHOLD (20k chars).
    
    Args:
        file_data: Raw PDF bytes
        filename: Name of the file
        query: User's query for summarization context
    
    Returns:
        Processed text (raw or summarized)
    """
    text = await extract_pdf_text(file_data, filename)
    
    if len(text) > PDF_SUMMARIZATION_THRESHOLD:
        logger.info(f"PDF {filename} exceeds {PDF_SUMMARIZATION_THRESHOLD} chars - summarizing...")
        
        try:
            from src.utils.summarization import summarize_large_content
            
            summarized = await summarize_large_content(
                content=text,
                context_str=query,
                tool_name=f"pdf_{filename}",
                agent_type="investigation"
            )
            
            return f"[PDF: {filename}]\n[Summarized from {len(text):,} characters]\n\n{summarized}"
            
        except Exception as e:
            logger.error(f"Error summarizing PDF {filename}: {str(e)}")
            # Fall back to truncated text if summarization fails
            truncated = text[:PDF_SUMMARIZATION_THRESHOLD] + f"\n\n[...truncated {len(text) - PDF_SUMMARIZATION_THRESHOLD:,} characters]"
            return f"[PDF: {filename}]\n[Summarization failed - showing first {PDF_SUMMARIZATION_THRESHOLD:,} chars]\n\n{truncated}"
    
    return f"[PDF: {filename}]\n\n{text}"


async def generate_image_description(file_data: bytes, mime_type: str, filename: str, query: str) -> str:
    """
    Generate detailed markdown description of image using Claude Sonnet 4.
    
    Args:
        file_data: Raw image bytes
        mime_type: Image MIME type
        filename: Name of the file
        query: User's query for context
    
    Returns:
        Markdown description of the image
    """
    try:
        from src.llm_factory import create_llm
        
        llm = create_llm()
        
        base64_image = base64.b64encode(file_data).decode('utf-8')
        
        vision_prompt = f"""Analyze this image in detail and provide a comprehensive markdown description.

Context: This image was attached to the following investigation query: "{query}"

Please describe:
1. **Main Content**: What does the image show?
2. **Key Details**: Important elements, text, data, or patterns
3. **Relevance**: How might this relate to the investigation query?
4. **Data/Metrics**: Any specific numbers, dates, or quantifiable information

Format as clean markdown suitable for investigation analysis."""
        
        message = HumanMessage(content=[
            {"type": "text", "text": vision_prompt},
            {"type": "image", "source_type": "base64", "data": base64_image, "mime_type": mime_type}
        ])
        
        response = await llm.ainvoke([message])
        
        description = response.content if hasattr(response, 'content') else str(response)
        
        logger.info(f"Generated description for image {filename}: {len(description)} characters")
        return f"[IMAGE: {filename}]\n\n{description}"
        
    except Exception as e:
        logger.error(f"Error generating image description for {filename}: {str(e)}")
        return f"[IMAGE: {filename}]\n[Error generating description: {str(e)}]"


async def process_text_file(file_data: bytes, filename: str) -> str:
    """
    Process plain text files.
    
    Args:
        file_data: Raw file bytes
        filename: Name of the file
    
    Returns:
        Formatted text content
    """
    try:
        text_content = file_data.decode('utf-8', errors='ignore')
        return f"[TEXT FILE: {filename}]\n\n{text_content}"
    except Exception as e:
        logger.error(f"Error processing text file {filename}: {str(e)}")
        return f"[TEXT FILE: {filename}]\n[Error reading file: {str(e)}]"


async def process_files_to_text(
    app_client,
    files: List[Dict[str, Any]],
    query: str,
    thread_ts: str,
    say
) -> str:
    """
    Process all attached files into consolidated text format with progress updates.
    
    Args:
        app_client: Slack app client
        files: List of file info dicts from Slack event
        query: User's query for context
        thread_ts: Slack thread timestamp for progress updates
        say: Slack say function for posting updates
    
    Returns:
        Consolidated text from all processed files
    """
    if not files:
        return ""
    
    processed_parts = []
    total_chars = 0
    
    logger.info(f"Processing {len(files)} file(s) for thread {thread_ts}")
    
    for i, file_info in enumerate(files, 1):
        filename = file_info.get('name', f'file_{i}')
        mime_type = file_info.get('mimetype', 'unknown')
        
        # Progress update per file
        await say(
            thread_ts=thread_ts,
            text=f"📄 Processing file {i}/{len(files)}: {filename}..."
        )
        
        try:
            # Download file
            file_data, mime_type, filename = await download_slack_file(app_client, file_info)
            
            if file_data is None:
                await say(thread_ts=thread_ts, text=f"⚠️ Could not download: {filename}")
                continue
            
            # Get file type
            file_type = SUPPORTED_MIME_TYPES.get(mime_type)
            
            if not file_type:
                await say(thread_ts=thread_ts, text=f"⚠️ Unsupported file type: {filename}")
                continue
            
            # Process based on type
            if file_type == 'pdf':
                processed_text = await process_pdf_file(file_data, filename, query)
                processed_parts.append(processed_text)
                total_chars += len(processed_text)
                await say(thread_ts=thread_ts, text=f"✅ PDF processed: {filename}")
                
            elif file_type == 'image':
                description = await generate_image_description(file_data, mime_type, filename, query)
                processed_parts.append(description)
                total_chars += len(description)
                await say(thread_ts=thread_ts, text=f"✅ Image analyzed: {filename}")
                
            elif file_type == 'text':
                text_content = await process_text_file(file_data, filename)
                processed_parts.append(text_content)
                total_chars += len(text_content)
                await say(thread_ts=thread_ts, text=f"✅ Text file processed: {filename}")
            
        except Exception as e:
            logger.error(f"Error processing file {filename}: {str(e)}")
            await say(thread_ts=thread_ts, text=f"❌ Error processing {filename}: {str(e)}")
    
    # Check total size limit
    if total_chars > MAX_TOTAL_FILE_CHARS:
        error_msg = (
            f"⚠️ **Total file content too large**: {total_chars:,} characters "
            f"exceeds limit of {MAX_TOTAL_FILE_CHARS:,} characters.\n"
            f"Please provide fewer or smaller files."
        )
        await say(thread_ts=thread_ts, text=error_msg)
        raise ValueError(error_msg)
    
    if processed_parts:
        logger.info(f"Successfully processed {len(processed_parts)} file(s), total: {total_chars:,} characters")
        return "\n\n---\n\n".join(processed_parts)
    
    return ""


def get_file_summary_text(files: List[Dict[str, Any]]) -> str:
    """
    Generate a human-readable summary of attached files.
    
    Args:
        files: List of file info dicts from Slack
    
    Returns:
        Summary string like "2 files: report.pdf, screenshot.png"
    """
    if not files:
        return "no files"
    
    file_descriptions = []
    for file_info in files:
        name = file_info.get('name', 'unknown')
        mime_type = file_info.get('mimetype', 'unknown')
        
        # Create friendly type description
        if mime_type.startswith('image/'):
            type_desc = mime_type.split('/')[1].upper() + ' image'
        elif mime_type == 'application/pdf':
            type_desc = 'PDF document'
        elif mime_type.startswith('text/'):
            type_desc = 'text file'
        else:
            type_desc = mime_type
        
        file_descriptions.append(f"{name} ({type_desc})")
    
    count = len(files)
    files_text = "file" if count == 1 else "files"
    
    return f"{count} {files_text}: {', '.join(file_descriptions)}"
