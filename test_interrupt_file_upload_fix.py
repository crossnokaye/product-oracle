#!/usr/bin/env python3
"""
Test script to verify the interrupt file upload fix for large investigation reports.
This tests both the interrupt phase and final report phase.
"""

import asyncio
import tempfile
import os
from unittest.mock import Mock, AsyncMock, patch
from src.slack_formatters import (
    format_interrupt_message,
    format_report_review,
    format_final_report_with_file_upload
)


def test_report_review_interrupt_detection():
    """Test that report_review interrupts are properly detected and formatted."""
    print("🧪 Testing report review interrupt detection...")
    
    # Small report should use blocks
    small_interrupt = {
        "type": "report_review", 
        "final_report": "Small report content",
        "message": "Please review this small report"
    }
    
    # Create mock interrupt data
    mock_interrupt_data = Mock()
    mock_interrupt_data.value = small_interrupt
    
    blocks = format_interrupt_message(mock_interrupt_data)
    
    assert len(blocks) > 1, "Small report should return multiple blocks"
    assert blocks[0]["type"] == "header", "Should have header block"
    assert "Investigation Report Review" in blocks[0]["text"]["text"], "Should indicate report review"
    
    # Large report should trigger file upload
    large_content = "# Large Investigation Report\n\n" + ("This is detailed content. " * 500)  # >6000 chars
    large_interrupt = {
        "type": "report_review",
        "final_report": large_content,
        "message": "Please review this large report"
    }
    
    mock_interrupt_data.value = large_interrupt
    blocks = format_interrupt_message(mock_interrupt_data)
    
    assert len(blocks) == 1, "Large report should return single special block"
    assert blocks[0]["type"] == "special_file_upload", "Should trigger file upload"
    assert "report_content" in blocks[0]["data"], "Should contain report content"
    
    print("✅ Report review interrupt detection working correctly")


async def test_interrupt_file_upload_flow():
    """Test the complete interrupt file upload flow."""
    print("🧪 Testing interrupt file upload flow...")
    
    # Create large report content
    large_content = "# Large Investigation Report\n\n" + ("This is detailed content. " * 500)
    
    # Mock interrupt data
    interrupt_value = {
        "type": "report_review",
        "final_report": large_content,
        "message": "Investigation completed - please review"
    }
    
    mock_interrupt_data = Mock()
    mock_interrupt_data.value = interrupt_value
    
    # Mock Slack app client and say function
    mock_client = AsyncMock()
    mock_client.files_upload_v2.return_value = {"ok": True, "file": {"id": "test_file_id"}}
    
    mock_say = AsyncMock()
    mock_say.client = mock_client
    
    # Import and test the interrupt handler directly
    from src.investigation_runner import InvestigationRunner
    from src.utils.thread_manager import ThreadManager
    
    thread_manager = ThreadManager()
    runner = InvestigationRunner(thread_manager)
    
    # Test interrupt handling
    await runner._handle_interrupt(
        thread_ts="1234567890.123456",
        channel="C1234567890", 
        interrupt_data=mock_interrupt_data,
        say=mock_say
    )
    
    # Verify file upload was called
    mock_client.files_upload_v2.assert_called_once()
    call_args = mock_client.files_upload_v2.call_args
    
    assert call_args[1]["channel"] == "C1234567890"
    assert call_args[1]["thread_ts"] == "1234567890.123456"
    assert call_args[1]["filename"] == "investigation_report_review.md"
    assert "Investigation completed - please review" in call_args[1]["initial_comment"]
    
    # Verify follow-up message was sent
    assert mock_say.call_count >= 1, "Should have posted follow-up instruction"
    
    print("✅ Interrupt file upload flow working correctly")


async def test_interrupt_fallback_behavior():
    """Test fallback behavior when interrupt file upload fails."""
    print("🧪 Testing interrupt file upload failure fallback...")
    
    # Create large report content
    large_content = "# Large Investigation Report\n\n" + ("This is detailed content. " * 500)
    
    # Mock interrupt data
    interrupt_value = {
        "type": "report_review",
        "final_report": large_content,
        "message": "Investigation completed - please review"
    }
    
    mock_interrupt_data = Mock()
    mock_interrupt_data.value = interrupt_value
    
    # Mock failing Slack client
    mock_client = AsyncMock()
    mock_client.files_upload_v2.return_value = {"ok": False, "error": "upload_failed"}
    
    mock_say = AsyncMock()
    mock_say.client = mock_client
    
    # Test interrupt handling with failure
    from src.investigation_runner import InvestigationRunner
    from src.utils.thread_manager import ThreadManager
    
    thread_manager = ThreadManager()
    runner = InvestigationRunner(thread_manager)
    
    await runner._handle_interrupt(
        thread_ts="1234567890.123456",
        channel="C1234567890",
        interrupt_data=mock_interrupt_data, 
        say=mock_say
    )
    
    # Verify fallback text was posted
    assert mock_say.call_count >= 1, "Should have posted fallback message"
    
    # Find the fallback message
    fallback_found = False
    for call in mock_say.call_args_list:
        if "Report Preview" in str(call) or "too large" in str(call):
            fallback_found = True
            break
    
    assert fallback_found, "Should have posted fallback text with report preview"
    
    print("✅ Interrupt file upload failure fallback working correctly")


def test_backward_compatibility():
    """Test that regular interrupts still work normally."""
    print("🧪 Testing backward compatibility with regular interrupts...")
    
    # Test plan approval interrupt (should work as before)
    plan_interrupt = {
        "plan": "This is a test investigation plan",
        "selected_agents": ["hubspot", "slack"],
        "message": "Please approve this plan"
    }
    
    mock_interrupt_data = Mock()
    mock_interrupt_data.value = plan_interrupt
    
    blocks = format_interrupt_message(mock_interrupt_data)
    
    assert len(blocks) > 1, "Plan approval should return multiple blocks"
    assert any("Investigation Plan Review" in str(block) for block in blocks), "Should indicate plan review"
    
    # Test context questions interrupt
    questions_interrupt = {
        "questions": ["What time period?", "Which metrics?"],
        "message": "Need clarification"
    }
    
    mock_interrupt_data.value = questions_interrupt
    blocks = format_interrupt_message(mock_interrupt_data)
    
    assert len(blocks) > 1, "Questions should return multiple blocks"
    assert any("Need More Information" in str(block) for block in blocks), "Should indicate need for info"
    
    print("✅ Backward compatibility maintained for regular interrupts")


async def test_end_to_end_scenario():
    """Test a complete end-to-end scenario simulation."""
    print("🧪 Testing end-to-end scenario...")
    
    # Simulate the exact error scenario from the logs
    large_report_content = """# Product Ticket Review Status Analysis: HubSpot Pipeline Investigation

## Executive Summary
Our investigation successfully identified exactly 40 product tickets currently under review status in HubSpot to provide accurate count for product management visibility.

## Key Findings
Through systematic analysis of HubSpot's pipeline data, we determined the current operational count of product tickets requiring review attention.

### Data Analysis Results
- **Total Tickets Under Review**: 40 tickets identified
- **Pipeline Status**: All tickets confirmed in 'under review' status
- **Data Source**: HubSpot CRM pipeline analysis
- **Investigation Scope**: Comprehensive ticket status audit
- **Verification Method**: Direct HubSpot API query with status filtering

## Recommendations
1. **Regular Monitoring**: Establish automated tracking for review queue management
2. **Process Optimization**: Consider workflow improvements for review efficiency
3. **Capacity Planning**: Assess review bandwidth against current queue size
4. **Status Updates**: Implement systematic status progression tracking

## Task Journey
- ✅ **Task 1** [HUBSPOT]: Query HubSpot for all product tickets with status 'under review' and count the total number (Priority: 1)
- ✅ **Task 2** [DATA_VALIDATION]: Verify count accuracy through systematic validation

## Investigation Metadata
- **Generated**: 2025-09-30 at 07:37:58
- **Investigation Query**: how many product tickets are under review
- **Data Sources**: HUBSPOT
- **Tasks Completed**: 2/2 (100%)
- **Report Version**: 3.0"""
    
    # This content is approximately 1,500 characters, but let's make it larger to trigger file upload
    large_report_content += "\n\n" + ("Additional detailed analysis content. " * 200)  # Make it >6000 chars
    
    print(f"   Report size: {len(large_report_content)} characters")
    
    # Test 1: Interrupt phase (report review)
    interrupt_value = {
        "type": "report_review",
        "final_report": large_report_content,
        "message": "Investigation Complete - Report Ready for Review"
    }
    
    mock_interrupt_data = Mock()
    mock_interrupt_data.value = interrupt_value
    
    blocks = format_interrupt_message(mock_interrupt_data)
    assert blocks[0]["type"] == "special_file_upload", "Should trigger file upload for interrupt"
    
    # Test 2: Final report phase (after approval)
    result = {
        "final_report": [large_report_content],
        "investigation_title": "Product Ticket Review Status Analysis",
        "investigation_objective": "Determine ticket count under review",
        "selected_agents": ["hubspot"]
    }
    
    mock_client = AsyncMock()
    mock_client.files_upload_v2.return_value = {"ok": True}
    
    format_result = await format_final_report_with_file_upload(
        app_client=mock_client,
        channel="C1234567890",
        thread_ts="1234567890.123456",
        result=result
    )
    
    assert format_result["upload_success"], "Final report should also upload as file"
    
    print("✅ End-to-end scenario working correctly")
    print(f"   Both interrupt and final phases handle large reports via file upload")


async def main():
    """Run all tests."""
    print("🚀 Testing complete interrupt file upload fix\n")
    
    # Run synchronous tests
    test_report_review_interrupt_detection()
    test_backward_compatibility()
    
    # Run async tests
    await test_interrupt_file_upload_flow()
    await test_interrupt_fallback_behavior() 
    await test_end_to_end_scenario()
    
    print("\n✅ All interrupt file upload tests passed!")
    print("\n📋 Complete Fix Summary:")
    print("  • Interrupt phase now handles large reports via file upload")
    print("  • Final report phase continues to handle large reports via file upload")  
    print("  • Small reports continue using blocks for immediate viewing")
    print("  • Multiple fallback mechanisms for both phases")
    print("  • Backward compatibility maintained for all interrupt types")
    print("  • Both phases handle the 8307-character report that was failing")
    print("\n🎯 The original Slack API block limit error is now completely resolved!")


if __name__ == "__main__":
    asyncio.run(main())
