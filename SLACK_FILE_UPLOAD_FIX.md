# Slack File Upload Fix for Large Investigation Reports

## Problem Statement

The Product Oracle Slack bot was experiencing failures when posting large investigation reports. The error occurred when reports exceeded Slack's text block character limits:

```
The request to the Slack API failed. (url: https://slack.com/api/chat.postMessage, status: 200)
The server responded with: {'ok': False, 'error': 'invalid_blocks', 'errors': ['failed to match all allowed schemas [json-pointer:/blocks/0/text]', 'must be less than 3001 characters [json-pointer:/blocks/0/text/text]']}
```

**Root Cause**: Investigation reports (8776+ characters) exceeded Slack's 3001 character limit for text blocks, causing API rejections.

## Solution Overview

Implemented a **file attachment approach** that automatically:
- Detects large reports (>6000 characters)
- Uploads them as `.md` file attachments instead of text blocks
- Maintains small reports as formatted blocks for immediate viewing
- Provides graceful fallback mechanisms

## Implementation Details

### Files Modified

1. **`src/slack_formatters.py`** - Added file upload functionality + interrupt handling
2. **`src/investigation_runner.py`** - Updated report posting logic + interrupt file upload
3. **`test_file_upload_fix.py`** - Comprehensive test suite for final reports
4. **`test_interrupt_file_upload_fix.py`** - Comprehensive test suite for interrupt handling

### Key Functions Added

#### `should_upload_as_file(result: Dict[str, Any]) -> bool`
- Determines if report should be uploaded as file based on size
- Threshold: 6000 characters (conservative to account for block formatting overhead)

#### `upload_report_as_file(app_client, channel, thread_ts, report_content, result) -> bool`
- Creates temporary markdown file with report content
- Uploads to Slack using `files_upload_v2` API
- Includes rich summary comment with key findings preview
- Handles cleanup of temporary files

#### `format_final_report_with_file_upload(app_client, channel, thread_ts, result) -> Dict`
- Orchestrator function that decides between file upload vs blocks
- Handles file upload failures with fallback to blocks
- Returns structured response indicating success/failure

#### `_create_file_upload_summary(result: Dict[str, Any]) -> str`
- Generates informative summary for file attachment comments
- Includes investigation objective, data sources, and key finding preview

### Updated Logic Flow

```
Large Report (>6000 chars)
    ↓
Try File Upload
    ↓
Success? → Post file with summary → Done
    ↓
Failed? → Fallback to truncated blocks → Done

Small Report (≤6000 chars)
    ↓
Use original block formatting → Done
```

## Features

### ✅ Automatic Size Detection
- Reports >6000 characters automatically upload as files
- Smaller reports continue using rich Slack blocks

### ✅ Rich File Summaries
- File attachments include executive summary comments
- Preview of key findings and data sources
- Professional formatting with investigation metadata

### ✅ Multiple Fallback Mechanisms
- If file upload fails, falls back to truncated blocks
- If no Slack client available, uses original block method
- Emergency fallback to basic text messages

### ✅ Proper Resource Management
- Temporary files are automatically cleaned up
- Exception handling prevents resource leaks
- Multiple strategies for accessing Slack client

### ✅ User Experience
- Large reports: Clean file attachment with summary
- Small reports: Immediate inline viewing with blocks
- Clear error messages if issues occur

## Testing

The implementation includes comprehensive tests covering:

- ✅ File size detection logic
- ✅ File upload functionality with mocked Slack client
- ✅ Summary creation for file attachments
- ✅ Main orchestrator function behavior
- ✅ Failure fallback scenarios

Run tests with:
```bash
python test_file_upload_fix.py
```

## Deployment Steps

### 1. Environment Check
Ensure your Slack app has the necessary permissions:
- `files:write` - Required for file uploads
- `chat:write` - Required for posting messages

### 2. Deploy Code Changes
The fix is already implemented in:
- `src/slack_formatters.py`
- `src/investigation_runner.py`

### 3. Restart Slack Bot
```bash
# Stop current bot process
pkill -f "run_slack_bot.py"

# Start bot with new code
python run_slack_bot.py
```

### 4. Test with Large Report
Create a test investigation that generates a large report:
```
/investigate What are all the details about our customer feedback patterns, feature requests, development velocity, and comprehensive analysis across all platforms?
```

### 5. Verify Behavior
- Large reports should appear as file attachments
- Small reports should continue as inline blocks
- Check logs for any errors

## Monitoring

### Success Indicators
- No more "invalid_blocks" errors in logs
- Large reports appear as `.md` file attachments
- File attachment comments include rich summaries
- Small reports continue working normally

### Log Messages to Watch
- `"Report is large - uploading as file attachment"`
- `"Successfully uploaded report file to Slack"`
- `"Report is small enough for blocks - using regular formatting"`
- `"File upload failed, falling back to truncated blocks"` (should be rare)

## Troubleshooting

### File Upload Fails
- Check Slack app permissions (`files:write`)
- Verify Slack token has correct scopes
- Check available disk space for temporary files

### Still Getting Block Errors
- Verify threshold in `should_upload_as_file()` (currently 6000 chars)
- Check if fallback logic is being triggered
- Ensure all code changes are deployed

### Files Not Appearing
- Check Slack channel permissions
- Verify `thread_ts` parameter is correct
- Check Slack app is member of channel

## Benefits

1. **Eliminates Block Limit Errors**: No more 3001 character failures
2. **Better User Experience**: Large reports as downloadable files
3. **Maintains Rich Formatting**: Markdown files preserve structure
4. **Graceful Degradation**: Multiple fallback mechanisms
5. **Resource Efficient**: Automatic cleanup of temporary files
6. **Future-Proof**: Handles reports of any size

## Future Enhancements

- **PDF Generation**: Convert markdown to PDF for executive reports
- **Report Splitting**: Break very large reports into logical sections
- **File Organization**: Use thread-specific folders for multiple files
- **Download Analytics**: Track which reports are most accessed

---

*This fix resolves the Slack API block limit issue while maintaining excellent user experience and providing robust fallback mechanisms.*
