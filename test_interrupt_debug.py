#!/usr/bin/env python3
"""
Test script to debug the interrupt/resume issue in Product Oracle v2.
This script will help identify where the user input flow is breaking.
"""

import asyncio
import logging
import os
from datetime import datetime
from dotenv import load_dotenv

# Configure logging to see debug output
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

async def test_interrupt_flow_components():
    """Test each component of the interrupt flow individually"""
    print("=" * 60)
    print("🧪 PRODUCT ORACLE INTERRUPT FLOW DEBUG TEST")
    print("=" * 60)
    
    # Test 1: Thread Manager
    print("\n1️⃣ Testing Thread Manager...")
    from src.utils.thread_manager import ThreadManager
    
    thread_manager = ThreadManager()
    test_thread_ts = "test_thread_123"
    
    # Start investigation
    thread_manager.start_investigation(test_thread_ts)
    print(f"   ✅ Investigation started for {test_thread_ts}")
    
    # Mark waiting for input
    thread_manager.mark_waiting_for_input(test_thread_ts)
    print(f"   ✅ Thread marked as waiting: {thread_manager.is_waiting_for_input(test_thread_ts)}")
    
    # Test providing input
    test_input = "approve"
    await thread_manager.provide_user_input(test_thread_ts, test_input)
    print(f"   ✅ User input provided: {test_input}")
    
    # Test retrieving input
    retrieved_input = await thread_manager.wait_for_input(test_thread_ts, timeout=1.0)
    print(f"   ✅ Retrieved input: {retrieved_input}")
    
    # Cleanup
    thread_manager.complete_investigation(test_thread_ts)
    print(f"   ✅ Investigation cleaned up")
    
    # Test 2: Investigation Runner Components
    print("\n2️⃣ Testing Investigation Runner Components...")
    try:
        from src.investigation_runner import InvestigationRunner
        
        runner = InvestigationRunner(thread_manager)
        print("   ✅ Investigation runner initialized")
        
        # Test state creation
        test_query = "Test interrupt flow"
        initial_state = runner._create_initial_state(test_query)
        print(f"   ✅ Initial state created: {len(initial_state)} fields")
        
    except Exception as e:
        print(f"   ❌ Error initializing investigation runner: {e}")
    
    # Test 3: LangGraph Graph Construction
    print("\n3️⃣ Testing LangGraph Components...")
    try:
        from src.main import build_main_graph, initialize_subgraphs
        
        subgraphs = initialize_subgraphs()
        print("   ✅ Subgraphs initialized")
        
        graph = build_main_graph(subgraphs)
        print("   ✅ Main graph built")
        
    except Exception as e:
        print(f"   ❌ Error with LangGraph: {e}")
    
    # Test 4: Slack App Components (if tokens available)
    print("\n4️⃣ Testing Slack App Components...")
    slack_token = os.environ.get("SLACK_BOT_TOKEN")
    if slack_token and slack_token.startswith("xoxb-"):
        try:
            from src.slack_bot import app, thread_manager as slack_thread_manager
            print("   ✅ Slack app initialized")
            print(f"   ✅ Thread manager available: {type(slack_thread_manager).__name__}")
        except Exception as e:
            print(f"   ❌ Error with Slack app: {e}")
    else:
        print("   ⚠️ Slack tokens not available - skipping Slack tests")
    
    print("\n" + "=" * 60)
    print("✅ COMPONENT TESTS COMPLETE")
    print("=" * 60)


async def test_mock_interrupt_scenario():
    """Test a mock interrupt scenario end-to-end"""
    print("\n" + "=" * 60)
    print("🎭 MOCK INTERRUPT SCENARIO TEST")
    print("=" * 60)
    
    from src.utils.thread_manager import ThreadManager
    from src.investigation_runner import InvestigationRunner
    
    # Setup
    thread_manager = ThreadManager()
    runner = InvestigationRunner(thread_manager)
    test_thread_ts = "mock_interrupt_test"
    
    print("\n1️⃣ Setting up mock investigation...")
    thread_manager.start_investigation(test_thread_ts)
    
    print("\n2️⃣ Simulating interrupt detection...")
    thread_manager.mark_waiting_for_input(test_thread_ts)
    
    print(f"   Thread state:")
    print(f"   - Active: {thread_manager.is_investigation_active(test_thread_ts)}")
    print(f"   - Waiting: {thread_manager.is_waiting_for_input(test_thread_ts)}")
    print(f"   - Active count: {thread_manager.get_active_investigation_count()}")
    
    print("\n3️⃣ Simulating user response...")
    user_response = "approve"
    
    # This simulates what should happen when Slack receives the message
    await thread_manager.provide_user_input(test_thread_ts, user_response)
    
    print("\n4️⃣ Simulating investigation resume...")
    try:
        # This simulates the wait_for_input call in investigation_runner
        retrieved_response = await thread_manager.wait_for_input(test_thread_ts, timeout=2.0)
        print(f"   ✅ Successfully retrieved response: '{retrieved_response}'")
        
        if retrieved_response == user_response:
            print("   ✅ Response matches expected input")
        else:
            print(f"   ❌ Response mismatch: expected '{user_response}', got '{retrieved_response}'")
            
    except asyncio.TimeoutError:
        print("   ❌ Timeout waiting for input - this indicates a flow problem")
    except Exception as e:
        print(f"   ❌ Error retrieving input: {e}")
    
    print("\n5️⃣ Cleanup...")
    thread_manager.complete_investigation(test_thread_ts)
    
    print("\n" + "=" * 60)
    print("✅ MOCK SCENARIO TEST COMPLETE")
    print("=" * 60)


async def test_actual_langgraph_interrupt():
    """Test an actual LangGraph interrupt if possible"""
    print("\n" + "=" * 60)
    print("🔄 LANGGRAPH INTERRUPT TEST")
    print("=" * 60)
    
    try:
        from src.main import build_main_graph, initialize_subgraphs
        from langgraph.checkpoint.memory import MemorySaver
        import uuid
        
        # Initialize graph with memory
        subgraphs = initialize_subgraphs()
        graph = build_main_graph(subgraphs)
        
        # Create test state and config
        test_query = "How many product tickets are under review in HubSpot?"
        config = {
            "configurable": {"thread_id": f"test_{uuid.uuid4()}"},
            "recursion_limit": 10  # Limit to avoid long execution
        }
        
        from src.investigation_runner import InvestigationRunner
        from src.utils.thread_manager import ThreadManager
        
        thread_manager = ThreadManager()
        runner = InvestigationRunner(thread_manager)
        
        initial_state = runner._create_initial_state(test_query)
        
        print(f"   🚀 Starting LangGraph execution with query: '{test_query}'")
        print("   ⚠️ This may take a moment and might hit an interrupt...")
        
        # Run graph execution
        result = graph.invoke(initial_state, config)
        
        if "__interrupt__" in result:
            interrupt_data = result["__interrupt__"][0]
            print(f"   ✅ Interrupt detected!")
            print(f"   📝 Interrupt type: {interrupt_data.value if hasattr(interrupt_data, 'value') else 'unknown'}")
            print(f"   🔧 Interrupt resumable: {interrupt_data.resumable if hasattr(interrupt_data, 'resumable') else 'unknown'}")
        else:
            print(f"   ℹ️ No interrupt occurred - result keys: {list(result.keys())}")
            
    except Exception as e:
        print(f"   ❌ Error testing LangGraph interrupt: {e}")
        import traceback
        print(f"   📝 Full traceback: {traceback.format_exc()}")
    
    print("\n" + "=" * 60)
    print("✅ LANGGRAPH INTERRUPT TEST COMPLETE")
    print("=" * 60)


async def main():
    """Run all diagnostic tests"""
    print(f"🕐 Starting diagnostic tests at {datetime.now()}")
    
    try:
        await test_interrupt_flow_components()
        await test_mock_interrupt_scenario()
        await test_actual_langgraph_interrupt()
        
        print(f"\n🎉 ALL DIAGNOSTIC TESTS COMPLETED at {datetime.now()}")
        
    except Exception as e:
        print(f"❌ Test suite failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
