"""
Test script to debug state access issues in the brainstorm subgraph.
This script isolates the problem and provides detailed debugging information.
"""

import asyncio
import sys
from pathlib import Path
from typing import TypedDict, Optional, List
import json

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
load_dotenv()

# Import necessary components
from src.state_schemas import OverallState
from src.llm_factory import create_llm
from src.subgraphs.brainstorm import build_brainstorm_subgraph
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver

# ========== Test 1: TypedDict Behavior ==========

def test_typeddict_access():
    """Test how TypedDict instances behave with different access patterns."""
    print("\n" + "="*60)
    print("TEST 1: TypedDict Access Patterns")
    print("="*60)
    
    # Create a simple TypedDict for testing
    class TestState(TypedDict):
        key1: str
        key2: Optional[str]
        key3: List[str]
    
    # Test with dict literal
    state_dict = {
        "key1": "value1",
        "key2": "value2",
        "key3": ["item1", "item2"]
    }
    
    print("\n1. Testing with dict literal:")
    print(f"   Type: {type(state_dict)}")
    print(f"   Has .get() method: {hasattr(state_dict, 'get')}")
    print(f"   state_dict.get('key1'): {state_dict.get('key1', 'DEFAULT')}")
    print(f"   state_dict['key1']: {state_dict['key1']}")
    
    # Test TypedDict annotation behavior
    typed_state: TestState = state_dict
    print("\n2. Testing with TypedDict annotation:")
    print(f"   Type: {type(typed_state)}")
    print(f"   Has .get() method: {hasattr(typed_state, 'get')}")
    if hasattr(typed_state, 'get'):
        print(f"   typed_state.get('key1'): {typed_state.get('key1', 'DEFAULT')}")
    print(f"   typed_state['key1']: {typed_state['key1']}")
    
    # Test with 'in' operator
    print("\n3. Testing 'in' operator:")
    print(f"   'key1' in state_dict: {'key1' in state_dict}")
    print(f"   'key4' in state_dict: {'key4' in state_dict}")

# ========== Test 2: Resource Loading ==========

def test_resource_loading():
    """Test loading of resource files."""
    print("\n" + "="*60)
    print("TEST 2: Resource File Loading")
    print("="*60)
    
    resources_dir = Path(__file__).parent / "resources"
    
    # Test product context
    product_context_file = resources_dir / "product_context_summary.txt"
    print(f"\n1. Product context file:")
    print(f"   Path: {product_context_file}")
    print(f"   Exists: {product_context_file.exists()}")
    
    if product_context_file.exists():
        with open(product_context_file, 'r', encoding='utf-8') as f:
            content = f.read()
        print(f"   Size: {len(content)} characters")
        print(f"   First 100 chars: {content[:100]}...")
    
    # Test PM context
    pm_context_file = resources_dir / "product_manager_context_summary.csv"
    print(f"\n2. PM context file:")
    print(f"   Path: {pm_context_file}")
    print(f"   Exists: {pm_context_file.exists()}")
    
    if pm_context_file.exists():
        with open(pm_context_file, 'r', encoding='utf-8') as f:
            content = f.read()
        print(f"   Size: {len(content)} characters")
        print(f"   First 100 chars: {content[:100]}...")

# ========== Test 3: State Initialization ==========

def test_state_initialization():
    """Test how state is initialized in main.py."""
    print("\n" + "="*60)
    print("TEST 3: State Initialization")
    print("="*60)
    
    # Load resource files as done in main.py
    from src.main import PRODUCT_CONTEXT_SUMMARY, PRODUCT_MANAGER_CONTEXT_SUMMARY
    
    print(f"\n1. Module-level constants:")
    print(f"   PRODUCT_CONTEXT_SUMMARY type: {type(PRODUCT_CONTEXT_SUMMARY)}")
    print(f"   PRODUCT_CONTEXT_SUMMARY is None: {PRODUCT_CONTEXT_SUMMARY is None}")
    if PRODUCT_CONTEXT_SUMMARY:
        print(f"   PRODUCT_CONTEXT_SUMMARY length: {len(PRODUCT_CONTEXT_SUMMARY)}")
        print(f"   First 50 chars: {PRODUCT_CONTEXT_SUMMARY[:50]}...")
    
    print(f"\n   PRODUCT_MANAGER_CONTEXT_SUMMARY type: {type(PRODUCT_MANAGER_CONTEXT_SUMMARY)}")
    print(f"   PRODUCT_MANAGER_CONTEXT_SUMMARY is None: {PRODUCT_MANAGER_CONTEXT_SUMMARY is None}")
    if PRODUCT_MANAGER_CONTEXT_SUMMARY:
        print(f"   PRODUCT_MANAGER_CONTEXT_SUMMARY length: {len(PRODUCT_MANAGER_CONTEXT_SUMMARY)}")
        print(f"   First 50 chars: {PRODUCT_MANAGER_CONTEXT_SUMMARY[:50]}...")
    
    # Create initial state as in main.py
    initial_state = {
        "user_query": "Test query",
        "messages": [HumanMessage(content="Test query")],
        "investigation_plan": "",
        "final_report": None,
        "selected_agents": [],
        "agent_summaries": [],
        "agent_call_history": [],
        "investigation_complete": False,
        "approval_status": None,
        "user_feedback": None,
        "context": {},
        "context_questions": None,
        "product_context_summary": PRODUCT_CONTEXT_SUMMARY,
        "product_manager_context_summary": PRODUCT_MANAGER_CONTEXT_SUMMARY,
        "data_sources": ["hubspot", "slack", "jira", "pendo"],
        "revision_feedback": None,
        "revision_count": 0,
        "current_task": None,
        "structured_response": None,
        "remaining_steps": None,
        "intro": None,
        "agent_insights": None,
        "recommendations": None,
        "approval_history": None,
    }
    
    print(f"\n2. Initial state created:")
    print(f"   Type: {type(initial_state)}")
    print(f"   Has .get() method: {hasattr(initial_state, 'get')}")
    print(f"   product_context_summary present: {'product_context_summary' in initial_state}")
    print(f"   product_context_summary is None: {initial_state['product_context_summary'] is None}")
    if initial_state['product_context_summary']:
        print(f"   product_context_summary length: {len(initial_state['product_context_summary'])}")

# ========== Test 4: Brainstorm Subgraph Isolation ==========

async def test_brainstorm_subgraph():
    """Test the brainstorm subgraph in isolation."""
    print("\n" + "="*60)
    print("TEST 4: Brainstorm Subgraph Isolation Test")
    print("="*60)
    
    # Create LLM
    llm = create_llm(temperature=0.1)
    print("\n1. LLM created successfully")
    
    # Build brainstorm subgraph
    brainstorm_subgraph = build_brainstorm_subgraph(llm=llm)
    print("2. Brainstorm subgraph built successfully")
    
    # Load resources
    from src.main import PRODUCT_CONTEXT_SUMMARY, PRODUCT_MANAGER_CONTEXT_SUMMARY
    
    # Create test state
    test_state = {
        "user_query": "What are our top customer pain points?",
        "messages": [HumanMessage(content="What are our top customer pain points?")],
        "investigation_plan": "",
        "selected_agents": [],
        "agent_summaries": [],
        "agent_call_history": [],
        "investigation_complete": False,
        "context": {},
        "context_questions": None,
        "product_context_summary": PRODUCT_CONTEXT_SUMMARY or "Test product context content",
        "product_manager_context_summary": PRODUCT_MANAGER_CONTEXT_SUMMARY or "Test PM context content",
        "data_sources": ["hubspot", "slack", "jira", "pendo"],
        "revision_feedback": None,
        "revision_count": 0,
    }
    
    print("\n3. Test state created:")
    print(f"   user_query: {test_state['user_query']}")
    print(f"   product_context_summary exists: {test_state['product_context_summary'] is not None}")
    print(f"   product_context_summary length: {len(test_state['product_context_summary']) if test_state['product_context_summary'] else 0}")
    
    # Add debug wrapper to inspect state passed to subgraph
    from src.subgraphs.brainstorm import context_checker
    
    def debug_context_checker(state, llm):
        """Wrapper to debug state access."""
        print("\n4. Inside context_checker wrapper:")
        print(f"   State type: {type(state)}")
        print(f"   State is dict: {isinstance(state, dict)}")
        print(f"   State has .get(): {hasattr(state, 'get')}")
        print(f"   Keys in state: {list(state.keys()) if hasattr(state, 'keys') else 'No keys() method'}")
        
        # Try different access methods
        print("\n5. Attempting different access patterns:")
        
        # Method 1: Direct key access
        try:
            user_query = state['user_query']
            print(f"   state['user_query'] SUCCESS: {user_query[:50]}...")
        except Exception as e:
            print(f"   state['user_query'] FAILED: {e}")
        
        # Method 2: .get() method
        try:
            user_query = state.get('user_query', '')
            print(f"   state.get('user_query') SUCCESS: {user_query[:50] if user_query else 'Empty'}...")
        except Exception as e:
            print(f"   state.get('user_query') FAILED: {e}")
        
        # Method 3: Conditional access
        try:
            user_query = state['user_query'] if 'user_query' in state else ''
            print(f"   Conditional access SUCCESS: {user_query[:50] if user_query else 'Empty'}...")
        except Exception as e:
            print(f"   Conditional access FAILED: {e}")
        
        # Call original function
        return context_checker(state, llm)
    
    # Temporarily replace context_checker for debugging
    import src.subgraphs.brainstorm as brainstorm_module
    original_context_checker = brainstorm_module.context_checker
    brainstorm_module.context_checker = debug_context_checker
    
    try:
        # Run the subgraph
        print("\n6. Invoking brainstorm subgraph...")
        config = {"recursion_limit": 50}
        
        # Since interrupts are involved, we'll use stream instead of invoke
        events = []
        async for event in brainstorm_subgraph.astream(test_state, config):
            events.append(event)
            print(f"   Event: {list(event.keys())}")
            
            # Check first event to see state handling
            if len(events) == 1:
                for key, value in event.items():
                    if isinstance(value, dict) and 'product_context_summary' in value:
                        print(f"   Found product_context_summary in {key}")
                        print(f"   Value is None: {value['product_context_summary'] is None}")
                        if value['product_context_summary']:
                            print(f"   Length: {len(value['product_context_summary'])}")
    
    except Exception as e:
        print(f"\n   ERROR during subgraph execution: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # Restore original function
        brainstorm_module.context_checker = original_context_checker

# ========== Main Test Runner ==========

async def main():
    """Run all tests."""
    print("\n" + "="*60)
    print("DEBUGGING STATE ACCESS ISSUES")
    print("="*60)
    
    # Run synchronous tests
    test_typeddict_access()
    test_resource_loading()
    test_state_initialization()
    
    # Run async tests
    await test_brainstorm_subgraph()
    
    print("\n" + "="*60)
    print("ALL TESTS COMPLETED")
    print("="*60)

if __name__ == "__main__":
    asyncio.run(main())
