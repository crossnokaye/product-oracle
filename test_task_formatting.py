#!/usr/bin/env python3
"""
Comprehensive test for task progress formatting for PDF conversion.
Tests all sections: headers, tasks, and separators.
"""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from subgraphs.report import format_task_progress_for_pdf

# Sample task progress content matching supervisor.py output
SAMPLE_TASK_PROGRESS = """## 📋 INVESTIGATION PROGRESS
**User's Query**: how many product tickets are under review
**Objective**: Determine the exact number of product tickets currently under review status in HubSpot to provide accurate count for product management visibility
**Tasks**:
✅ Task 1 [HUBSPOT]: Query HubSpot for all product tickets with status 'under review' and count the total number
   → 40 product tickets currently in Under Review status (Pipeline: 689603079, Stage: 1009718374). Date range: Oct 2024 - Oct 2025. Direct HubSpot access available...
✅ Task 2 [HUBSPOT]: Analyze the product tickets under review to identify common themes, priority levels, and product areas affected
   → Priority breakdown: 1 HIGH, 3 MEDIUM, 1 LOW, 35 unassigned. Key themes: Building automation (shutdown/restart), defrost scheduling, sensor management, UI improvements, blast operations. Customer-driven requests from Butterball, Tyson, Americold, Lineage. 87.5% tickets lack priority assignment indicating potential workflow optimization need...
**Progress**: 2/2 tasks completed (100%)
---"""


def test_comprehensive_formatting():
    """Test all aspects of task progress formatting."""
    print("="*80)
    print("COMPREHENSIVE TASK PROGRESS FORMATTING TEST")
    print("="*80)
    print()
    
    # Format the sample content
    formatted = format_task_progress_for_pdf(SAMPLE_TASK_PROGRESS)
    lines = formatted.split('\n')
    
    # Test results tracker
    tests_passed = 0
    tests_failed = 0
    
    # TEST 1: Section Headers
    print("TEST 1: Section Header Formatting")
    print("-" * 80)
    
    section_headers = ["**User's Query**:", "**Objective**:", "**Tasks**:", "**Progress**:"]
    for header in section_headers:
        header_indices = [i for i, line in enumerate(lines) if header in line]
        
        if header_indices:
            idx = header_indices[0]
            next_line = lines[idx + 1] if idx + 1 < len(lines) else None
            next_next_line = lines[idx + 2] if idx + 2 < len(lines) else None
            
            has_double_newline = (next_line == '' and next_next_line == '')
            
            if has_double_newline:
                print(f"✅ PASS: '{header}' has double newline")
                tests_passed += 1
            else:
                print(f"❌ FAIL: '{header}' missing double newline")
                print(f"   Next line: '{next_line}'")
                print(f"   Second line: '{next_next_line}'")
                tests_failed += 1
        else:
            print(f"⚠️  SKIP: '{header}' not found in content")
    
    print()
    
    # TEST 2: Task Items
    print("TEST 2: Task Item Formatting")
    print("-" * 80)
    
    task_indices = [i for i, line in enumerate(lines) if line.strip().startswith(('✅', '⬜'))]
    print(f"Found {len(task_indices)} task items")
    
    for idx in task_indices:
        next_line = lines[idx + 1] if idx + 1 < len(lines) else None
        next_next_line = lines[idx + 2] if idx + 2 < len(lines) else None
        
        has_double_newline = (next_line == '' and next_next_line == '')
        
        if has_double_newline:
            print(f"✅ PASS: Task at line {idx} has double newline")
            tests_passed += 1
        else:
            print(f"❌ FAIL: Task at line {idx} missing double newline")
            print(f"   Task: {lines[idx][:60]}...")
            print(f"   Next line: '{next_line}'")
            print(f"   Second line: '{next_next_line}'")
            tests_failed += 1
    
    print()
    
    # TEST 3: Separator Lines
    print("TEST 3: Separator Line Formatting")
    print("-" * 80)
    
    separator_indices = [i for i, line in enumerate(lines) if line.strip() == '---']
    print(f"Found {len(separator_indices)} separator lines")
    
    for idx in separator_indices:
        next_line = lines[idx + 1] if idx + 1 < len(lines) else None
        next_next_line = lines[idx + 2] if idx + 2 < len(lines) else None
        
        has_double_newline = (next_line == '' and next_next_line == '')
        
        if has_double_newline:
            print(f"✅ PASS: Separator at line {idx} has double newline")
            tests_passed += 1
        else:
            print(f"❌ FAIL: Separator at line {idx} missing double newline")
            print(f"   Next line: '{next_line}'")
            print(f"   Second line: '{next_next_line}'")
            tests_failed += 1
    
    print()
    
    # TEST 4: Write output file
    print("TEST 4: Generate Test Markdown File")
    print("-" * 80)
    
    test_md_path = os.path.join("test_output", "task_formatting_test.md")
    os.makedirs("test_output", exist_ok=True)
    
    with open(test_md_path, 'w', encoding='utf-8') as f:
        f.write("# Task Progress Formatting Test\n\n")
        f.write("This document tests comprehensive formatting for PDF conversion.\n\n")
        f.write("All sections (headers, tasks, separators) should have proper spacing.\n\n")
        f.write("---\n\n")
        f.write(formatted)
    
    print(f"✅ Test markdown written to: {test_md_path}")
    print()
    
    # TEST SUMMARY
    print("="*80)
    print("TEST SUMMARY")
    print("="*80)
    print(f"Tests Passed: {tests_passed}")
    print(f"Tests Failed: {tests_failed}")
    print(f"Total Tests:  {tests_passed + tests_failed}")
    print()
    
    if tests_failed == 0:
        print("🎉 ALL TESTS PASSED!")
        print()
        print("Next steps:")
        print(f"1. Review the markdown file: {test_md_path}")
        print("2. Convert to PDF using your PDF converter")
        print("3. Verify proper spacing in the PDF output")
    else:
        print("⚠️  SOME TESTS FAILED")
        print()
        print("The formatting function may need adjustments.")
    
    print()
    print("="*80)
    
    return tests_failed == 0


if __name__ == "__main__":
    success = test_comprehensive_formatting()
    sys.exit(0 if success else 1)
