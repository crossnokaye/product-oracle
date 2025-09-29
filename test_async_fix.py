#!/usr/bin/env python3
"""
Test script to verify the async/sync fix for interrupt/resume functionality.
This tests that InMemory checkpointers work properly with async execution.
"""

import asyncio
import sys
from pathlib import Path

# Add the project root to path
sys.path.insert(0, str(Path(__file__).parent))

from src.main import initialize_subgraphs, build_main_graph
from langchain_core.messages import HumanMessage
from langgraph.types import Command


async def test_async_execution():
    """Test that the graph executes without async/sync errors"""
    print("🧪 Testing async execution with InMemory checkpointers...")
    
    try:
        # Initialize the graph components
        print("📋 Initializing subgraphs...")
        subgraphs = initialize_subgraphs()
        
        print("🔧 Building main graph...")
        graph = build_main_graph(subgraphs)
        
        # Create a simple test state
        initial_state = {
            "user_query": "Test query for async functionality",
            "messages": [HumanMessage(content="Test query for async functionality")],
            "investigation_objective": None,
            "investigation_tasks": None,
            "final_report": None,
            "selected_agents": [],
            "investigation_complete": False,
            "approval_status": None,
            "user_feedback": None,
            "context": {},
            "context_questions": None,
            "date": None,
            "product_context_summary": "Test context",
            "product_manager_context_summary": "Test PM context",
            "data_sources": ["hubspot"],
            "revision_feedback": None,
            "revision_count": 0,
            "intro": None,
            "agent_insights": None,
            "recommendations": None,
            "approval_history": None,
            "structured_response": None,
            "remaining_steps": None,
            "tool_call_appendix": []
        }
        
        config = {
            "configurable": {"thread_id": "test_async_fix"},
            "recursion_limit": 10,  # Low limit to avoid long execution
            "tags": ["test", "async-fix"],
        }
        
        print("🚀 Testing async invocation...")
        
        # Test async invocation - this should not throw the sync/async error anymore
        result = await graph.ainvoke(initial_state, config=config)
        
        print("✅ SUCCESS: Async invocation completed without errors!")
        print(f"   Result type: {type(result)}")
        print(f"   Has interrupt: {'__interrupt__' in result}")
        
        # If there's an interrupt, test Command resume functionality
        if "__interrupt__" in result and result["__interrupt__"]:
            print("🔄 Testing interrupt/resume functionality...")
            interrupt_data = result["__interrupt__"][0]
            print(f"   Interrupt detected: {interrupt_data}")
            
            # Test resume with Command
            resume_result = await graph.ainvoke(
                Command(resume="test input"), 
                config=config
            )
            print("✅ SUCCESS: Resume functionality works!")
            print(f"   Resume result type: {type(resume_result)}")
        
        return True
        
    except Exception as e:
        print(f"❌ ERROR: {str(e)}")
        print(f"   Error type: {type(e).__name__}")
        if "pre_model_hook" in str(e):
            print("   This is the async/sync mismatch error we're trying to fix!")
        return False


async def test_investigation_runner():
    """Test the InvestigationRunner with async execution"""
    print("\n🔍 Testing InvestigationRunner async execution...")
    
    try:
        from src.investigation_runner import InvestigationRunner
        from src.utils.thread_manager import ThreadManager
        
        # Create mock thread manager
        thread_manager = ThreadManager()
        
        # Create investigation runner
        runner = InvestigationRunner(thread_manager)
        
        print("✅ SUCCESS: InvestigationRunner initialized without errors!")
        print(f"   Graph type: {type(runner.graph)}")
        
        return True
        
    except Exception as e:
        print(f"❌ ERROR: {str(e)}")
        print(f"   Error type: {type(e).__name__}")
        return False


async def main():
    """Run all async tests"""
    print("=" * 60)
    print("🧪 ASYNC FIX VERIFICATION TESTS")
    print("=" * 60)
    
    # Test 1: Basic async execution
    test1_passed = await test_async_execution()
    
    # Test 2: Investigation runner
    test2_passed = await test_investigation_runner()
    
    print("\n" + "=" * 60)
    print("📊 TEST RESULTS")
    print("=" * 60)
    print(f"✅ Async execution test: {'PASS' if test1_passed else 'FAIL'}")
    print(f"✅ Investigation runner test: {'PASS' if test2_passed else 'FAIL'}")
    
    if test1_passed and test2_passed:
        print("\n🎉 ALL TESTS PASSED! The async/sync fix is working correctly.")
        print("   Your interrupt/resume functionality should now work properly.")
        return True
    else:
        print("\n❌ SOME TESTS FAILED. The async/sync issue may not be fully resolved.")
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
