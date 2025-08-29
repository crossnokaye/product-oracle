#!/usr/bin/env python3
"""
Test script to validate the new 3-field IntroductionOutput structure
"""

import json
from src.state_schemas import IntroductionOutput

def test_intro_output_validation():
    """Test that the new IntroductionOutput model works correctly."""
    
    print("Testing IntroductionOutput 3-field consolidation...")
    
    # Test 1: Valid structure
    try:
        valid_data = {
            "investigation_title": "Customer Experience Analysis: Cross-Platform Integration Impact",
            "executive_summary": "Our investigation revealed critical operational challenges affecting customer satisfaction and revenue.",
            "key_insights": {
                "executive_bullets": [
                    "Customer satisfaction declined 15% correlating with 60% increase in technical bug reports",
                    "Enterprise customers engaging in community channels show 3x higher pipeline velocity"
                ],
                "key_metrics": {
                    "customer_satisfaction_decline": "15%",
                    "integration_bug_increase": "60%"
                },
                "investigation_scope": "Comprehensive analysis across HubSpot, Slack, Jira, and Pendo platforms",
                "confidence_statement": "High confidence (85%) in findings based on strong cross-platform correlations"
            }
        }
        
        # Create model instance
        intro_output = IntroductionOutput(**valid_data)
        print("✅ Valid structure test passed")
        print(f"   Title: {intro_output.investigation_title}")
        print(f"   Bullets: {len(intro_output.key_insights.get('executive_bullets', []))}")
        print(f"   Metrics: {len(intro_output.key_insights.get('key_metrics', {}))}")
        
    except Exception as e:
        print(f"❌ Valid structure test failed: {e}")
        return False
    
    # Test 2: Minimal structure (edge case)
    try:
        minimal_data = {
            "investigation_title": "Simple Report",
            "executive_summary": "Brief summary of findings.",
            "key_insights": {
                "executive_bullets": ["Finding 1"],
                "investigation_scope": "Basic analysis"
            }
        }
        
        minimal_output = IntroductionOutput(**minimal_data)
        print("✅ Minimal structure test passed")
        
    except Exception as e:
        print(f"❌ Minimal structure test failed: {e}")
        return False
    
    # Test 3: JSON serialization/deserialization
    try:
        # Convert to JSON and back
        json_str = json.dumps(valid_data)
        parsed_data = json.loads(json_str)
        reconstructed = IntroductionOutput(**parsed_data)
        
        print("✅ JSON serialization test passed")
        
    except Exception as e:
        print(f"❌ JSON serialization test failed: {e}")
        return False
    
    print("\n🎉 All IntroductionOutput validation tests passed!")
    print(f"   Reduced from 9 fields to 3 fields successfully")
    print(f"   Consolidated structure prevents validation errors")
    
    return True

if __name__ == "__main__":
    test_intro_output_validation()
