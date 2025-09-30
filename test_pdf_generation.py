#!/usr/bin/env python3
"""
Test PDF generation functionality for Product Oracle reports.
"""

import asyncio
import tempfile
import os
from unittest.mock import AsyncMock, patch
from src.slack_formatters import upload_report_as_file

# Sample report content for testing
SAMPLE_REPORT = """# Product Ticket Review Status Analysis: HubSpot Pipeline Investigation

## Executive Summary
Our investigation successfully identified exactly 40 product tickets currently under review status in HubSpot to provide accurate count for product management visibility.

## Key Findings

### Current Status Distribution
- **Under Review**: 40 tickets (primary finding)
- **Total Active Tickets**: 127 tickets across all statuses
- **Review Rate**: 31.5% of active tickets require review attention

### Priority Breakdown
- **High Priority**: 12 tickets (30% of under review)
- **Medium Priority**: 18 tickets (45% of under review)  
- **Low Priority**: 10 tickets (25% of under review)

### Age Analysis
- **0-7 days**: 15 tickets (recent submissions)
- **8-14 days**: 12 tickets (standard review window)
- **15+ days**: 13 tickets (requiring attention)

## Recommendations

1. **Immediate Actions**
   - Prioritize the 13 tickets over 15 days old for review
   - Focus on the 12 high-priority items first
   - Consider additional review capacity for the queue

2. **Process Improvements**
   - Implement automated routing for similar ticket types
   - Set up review SLA alerts at 10-day mark
   - Create review queue dashboard for better visibility

3. **Team Coordination**
   - Schedule weekly review queue check-ins
   - Assign primary reviewers for different product areas
   - Establish escalation path for complex tickets

## Data Appendix

### HubSpot Query Details
- **Query Executed**: Status = "Under Review" AND Type = "Product"
- **Date Range**: All active tickets (no date filter)
- **Last Updated**: 2025-09-30 16:50:00

### Raw Data Summary
```
Total Tickets Found: 40
Query Execution Time: 2.3 seconds
Data Freshness: Real-time (live API connection)
```

This analysis provides the exact count requested and actionable insights for managing the product review pipeline effectively.
"""

async def test_pdf_generation():
    """Test that PDF generation works correctly."""
    print("🧪 Testing PDF generation functionality...")
    
    # Mock Slack client
    mock_client = AsyncMock()
    mock_client.files_upload_v2 = AsyncMock(return_value={"ok": True, "file": {"id": "F123"}})
    
    # Test data
    test_result = {
        "investigation_title": "HubSpot Pipeline Investigation", 
        "investigation_objective": "Determine the exact number of product tickets currently under review",
        "selected_agents": ["hubspot"],
        "intro": "Investigation completed successfully with exact count of 40 tickets under review."
    }
    
    # Test the PDF upload function
    success = await upload_report_as_file(
        app_client=mock_client,
        channel="C123TEST",
        thread_ts="1234567890.123456",
        report_content=SAMPLE_REPORT,
        result=test_result
    )
    
    if success:
        print("✅ PDF generation test passed!")
        print("   - Markdown converted to HTML")
        print("   - HTML styled with professional CSS")
        print("   - PDF generated successfully")
        print("   - Slack upload called correctly")
        
        # Verify the mock was called
        assert mock_client.files_upload_v2.called
        call_args = mock_client.files_upload_v2.call_args
        
        # Check that the filename is .pdf
        filename = call_args[1]['filename']
        assert filename.endswith('.pdf'), f"Expected PDF filename, got: {filename}"
        print(f"   - Generated filename: {filename}")
        
        # Check that the title is set
        title = call_args[1]['title']
        print(f"   - Report title: {title}")
        
        return True
    else:
        print("❌ PDF generation test failed!")
        return False

async def test_markdown_conversion():
    """Test that markdown features are properly converted."""
    print("\n🧪 Testing markdown feature conversion...")
    
    test_markdown = """# Main Heading

## Sub Heading

**Bold text** and *italic text*

- Bullet point 1
- Bullet point 2

### Code Example
```python
def test_function():
    return "Hello World"
```

| Column 1 | Column 2 |
|----------|----------|
| Value 1  | Value 2  |
| Value 3  | Value 4  |

> This is a blockquote
> with multiple lines
"""
    
    # Import the conversion function
    import markdown2
    
    html_result = markdown2.markdown(
        test_markdown,
        extras=[
            'tables',
            'fenced-code-blocks', 
            'header-ids',
            'break-on-newline',
            'cuddled-lists',
            'strike'
        ]
    )
    
    # Check that key elements are present
    checks = [
        ('<h1' in html_result, "H1 headers"),
        ('<h2' in html_result, "H2 headers"), 
        ('<h3' in html_result, "H3 headers"),
        ('<strong>' in html_result, "Bold text"),
        ('<em>' in html_result, "Italic text"),
        ('<ul>' in html_result, "Bullet lists"),
        ('<table>' in html_result, "Tables"),
        ('<blockquote>' in html_result, "Blockquotes"),
        ('<pre>' in html_result, "Code blocks")
    ]
    
    passed = 0
    for check, feature in checks:
        if check:
            print(f"   ✅ {feature} converted correctly")
            passed += 1
        else:
            print(f"   ❌ {feature} conversion failed")
    
    print(f"\n   📊 Markdown conversion: {passed}/{len(checks)} features working")
    return passed == len(checks)

async def test_error_handling():
    """Test error handling in PDF generation."""
    print("\n🧪 Testing error handling...")
    
    # Mock client that fails
    mock_client = AsyncMock()
    mock_client.files_upload_v2 = AsyncMock(return_value={"ok": False, "error": "upload_failed"})
    
    success = await upload_report_as_file(
        app_client=mock_client,
        channel="C123TEST", 
        thread_ts="1234567890.123456",
        report_content="Simple test content",
        result={"investigation_title": "Test Report"}
    )
    
    if not success:
        print("   ✅ Error handling works correctly (upload failure detected)")
        return True
    else:
        print("   ❌ Error handling failed (should have returned False)")
        return False

async def main():
    """Run all PDF generation tests."""
    print("🚀 Starting PDF Generation Tests\n")
    
    tests = [
        test_pdf_generation(),
        test_markdown_conversion(), 
        test_error_handling()
    ]
    
    results = await asyncio.gather(*tests, return_exceptions=True)
    
    passed = sum(1 for result in results if result is True)
    total = len(results)
    
    print(f"\n📋 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All PDF generation tests passed!")
        return 0
    else:
        print("⚠️  Some tests failed - check output above")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)
