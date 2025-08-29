#!/usr/bin/env python3
"""
Test script to verify the streamlined ToolOutputSummary model works correctly
and resolves Pydantic validation issues with large outputs.
"""

import asyncio
from src.state_schemas import ToolOutputSummary
from src.llm_factory import create_llm

async def test_tool_output_summary():
    """Test the streamlined ToolOutputSummary model with a large mock tool output."""
    
    print("🧪 Testing Streamlined ToolOutputSummary Model")
    print("=" * 60)
    
    # Create a large mock tool output (simulating a 60K+ token response)
    large_tool_output = """
    This is a mock large tool output that would normally cause Pydantic validation errors.
    """ + "Mock data content. " * 2000  # Simulate large content
    
    # Create LLM instance
    llm = create_llm(model_name="claude-sonnet-4-20250514")
    
    # Create the summarization prompt
    summary_prompt = f"""You are analyzing a large tool output that needs to be condensed while preserving ALL critical information for a HubSpot investigation.

TOOL OUTPUT TO SUMMARIZE:
Tool Name: test_tool
Original Token Count: {len(large_tool_output.split())}

{large_tool_output}

TASK:
Generate a comprehensive summary that integrates all important information into well-structured text, plus extract critical data separately.

FORMAT YOUR RESPONSE AS:
1. content_summary: Write a detailed summary that naturally incorporates:
   - Key findings and insights
   - Important entities (people, companies, projects) mentioned
   - Critical metrics and numbers in context
   - Action items and next steps
   - Any data quality observations

2. critical_data: Extract only the most essential metrics, IDs, dates, and numerical data that must be preserved for citations

Target: Less than 1000 tokens while maintaining complete data integrity."""

    try:
        # Test with structured output
        structured_llm = llm.with_structured_output(ToolOutputSummary)
        
        print("🔄 Generating structured summary...")
        summary_result = await structured_llm.ainvoke(summary_prompt)
        
        print("✅ SUCCESS: Streamlined ToolOutputSummary validation passed!")
        print(f"📝 Content Summary Length: {len(summary_result.content_summary.split())} words")
        print(f"📊 Critical Data Fields: {len(summary_result.critical_data)} items")
        
        print("\n📋 Sample Content Summary:")
        print("-" * 40)
        print(summary_result.content_summary[:300] + "..." if len(summary_result.content_summary) > 300 else summary_result.content_summary)
        
        if summary_result.critical_data:
            print("\n📊 Critical Data:")
            print("-" * 40)
            for key, value in list(summary_result.critical_data.items())[:3]:  # Show first 3 items
                print(f"  {key}: {value}")
            if len(summary_result.critical_data) > 3:
                print(f"  ... and {len(summary_result.critical_data) - 3} more items")
        
        print("\n✨ RESULT: Model successfully handles large content without validation errors!")
        
    except Exception as e:
        print(f"❌ ERROR: Validation failed - {e}")
        print("🔍 This indicates the model still needs refinement")
        return False
    
    return True

def test_model_structure():
    """Test the model structure directly."""
    print("\n🔬 Testing Model Structure")
    print("=" * 60)
    
    try:
        # Test with sample data
        sample_summary = ToolOutputSummary(
            content_summary="This is a comprehensive summary that integrates key findings, entities, and metrics.",
            critical_data={"user_count": 150, "conversion_rate": 0.23, "primary_entity": "CrossnoKaye"}
        )
        
        print("✅ SUCCESS: Model structure validation passed!")
        print(f"📝 Content Summary: {sample_summary.content_summary[:100]}...")
        print(f"📊 Critical Data: {sample_summary.critical_data}")
        
        # Test with empty critical_data (should use default)
        minimal_summary = ToolOutputSummary(
            content_summary="Minimal summary test"
        )
        
        print("✅ SUCCESS: Minimal model validation passed!")
        print(f"📊 Default Critical Data: {minimal_summary.critical_data}")
        
        return True
        
    except Exception as e:
        print(f"❌ ERROR: Model structure validation failed - {e}")
        return False

async def main():
    """Run all tests."""
    print("🚀 Starting ToolOutputSummary Streamlining Tests")
    print("=" * 60)
    
    # Test model structure
    structure_test = test_model_structure()
    
    # Test with actual LLM (only if structure test passes)
    if structure_test:
        llm_test = await test_tool_output_summary()
    else:
        llm_test = False
    
    print("\n" + "=" * 60)
    print("📊 TEST RESULTS")
    print("=" * 60)
    print(f"Model Structure: {'✅ PASS' if structure_test else '❌ FAIL'}")
    print(f"LLM Integration: {'✅ PASS' if llm_test else '❌ FAIL'}")
    
    if structure_test and llm_test:
        print("\n🎉 ALL TESTS PASSED! The streamlined model should resolve validation errors with large tool outputs.")
    else:
        print("\n⚠️  Some tests failed. The model may need further adjustment.")

if __name__ == "__main__":
    asyncio.run(main())
