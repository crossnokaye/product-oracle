"""
Comprehensive test for PDF formatting including bold/italic/code and emoji rendering.
"""

import asyncio
import os
import sys
from datetime import datetime

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from slack_formatters import upload_report_as_file


# Test markdown with all formatting types
TEST_REPORT = """# Investigation Report ✅

## Executive Summary 📊

Our investigation **successfully determined** that 40 product tickets are currently under review. The analysis revealed *significant workflow optimization* opportunities.

### Key Findings

- **Bold in bullet**: Retrieved exactly 40 product tickets
- *Italic in bullet*: Tickets span diverse ATLAS feature areas  
- `Code in bullet`: Priority analysis showed 90% lack assignment
- ✅ **Bold with emoji**: All tests passed successfully

### Numbered List Test

1. **Develop Product Pipeline Health Metrics** - Create dashboards to monitor patterns
2. *Implement Priority Assignment Process* - Address the 90% gap
3. `Execute command: npm install` - Standard installation step
4. ✅ **Complete Implementation** - All features working

#### H4 Header with **Bold** and ✅ Emoji

Regular paragraph with **bold text**, *italic text*, and `inline code` all working together. Plus emojis: ✅ ❌ 📊 🎯

##### H5 Header Test

- Bullet with **bold**, *italic*, `code`, and ✅ emoji
- Another bullet: **Multiple** *formatting* `types` ✅

###### H6 Smallest Header

Final test with **all** *formatting* `types` ✅ working correctly.

## Strategic Recommendations

High Priority Actions:

1. **Implement Priority Assignment Process** - Investigation revealed 90% of tickets
2. **Establish Product Ticket Review Cadence** - With tickets spanning nearly one year
3. ✅ **Monitor Progress** - Track completion status

## Emoji Testing Section

Testing various emojis:
- ✅ Checkmark
- ❌ X mark
- 📊 Chart
- 🎯 Target
- 📈 Trending up
- 💡 Idea
- 🔍 Search
- ✨ Sparkles

## Code Block Test

```python
def test_function():
    return "This should be in Courier font"
```

## Final Verification

**Bold**, *italic*, `code`, and ✅ emoji all working in: headers, bullets, numbered lists, and paragraphs.

---

**Report Metadata**
- Generated: 2025-09-30
- Status: ✅ Complete
- Tests: **All Passed** ✅
"""


async def test_pdf_generation():
    """Test PDF generation with comprehensive formatting."""
    print("=" * 60)
    print("COMPREHENSIVE FORMATTING TEST")
    print("=" * 60)
    
    # Mock result object
    result = {
        "investigation_title": "Comprehensive Formatting Test Report",
        "investigation_objective": "Test all markdown formatting including bold, italic, code, and emojis",
        "selected_agents": ["HUBSPOT", "JIRA"],
        "intro": "Testing comprehensive formatting capabilities"
    }
    
    # Create mock app client (we'll just generate the PDF, not upload)
    class MockAppClient:
        pass
    
    # Create temp directory for output
    os.makedirs("test_output", exist_ok=True)
    output_path = "test_output/comprehensive_formatting_test.pdf"
    
    # Import the PDF generation directly
    from slack_formatters import _parse_markdown_to_elements
    from reportlab.platypus import SimpleDocTemplate
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import inch
    
    print("\n1. Parsing markdown to PDF elements...")
    elements = _parse_markdown_to_elements(TEST_REPORT)
    print(f"   ✓ Generated {len(elements)} PDF elements")
    
    print("\n2. Creating PDF document...")
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=1*inch,
        rightMargin=1*inch,
        topMargin=1*inch,
        bottomMargin=1*inch
    )
    
    print("3. Building PDF...")
    doc.build(elements)
    
    file_size = os.path.getsize(output_path)
    print(f"   ✓ PDF created: {output_path}")
    print(f"   ✓ File size: {file_size:,} bytes")
    
    print("\n" + "=" * 60)
    print("TEST RESULTS")
    print("=" * 60)
    print("\n✅ PDF generated successfully!")
    print(f"\n📁 Location: {os.path.abspath(output_path)}")
    print("\nPlease manually verify:")
    print("  1. ✅ Bold text (**text**) renders in all contexts")
    print("  2. ✅ Italic text (*text*) renders in all contexts")
    print("  3. ✅ Inline code (`text`) renders in all contexts")
    print("  4. ✅ Emojis render as actual glyphs (not boxes or weird characters)")
    print("  5. ✅ All 6 header levels work correctly")
    print("  6. ✅ Bullet points format properly")
    print("  7. ✅ Numbered lists format properly")
    print("  8. ✅ Code blocks use Courier font")
    print("\n" + "=" * 60)


if __name__ == "__main__":
    asyncio.run(test_pdf_generation())
