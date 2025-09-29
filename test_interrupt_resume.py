"""
Comprehensive test suite for interrupt/resume patterns in Product Oracle v2.
Tests the human-in-the-loop functionality using LangGraph's interrupt() and Command(resume=...) patterns.
"""

import asyncio
import uuid
from typing import Dict, Any, Optional
from unittest.mock import Mock, patch, MagicMock
import pytest
from datetime import datetime, timezone

from langchain_core.messages import HumanMessage, AIMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

# Import the components we're testing
from src.main import build_main_graph, initialize_subgraphs
from src.subgraphs.brainstorm import build_brainstorm_subgraph
from src.investigation_runner import InvestigationRunner
from src.utils.thread_manager import ThreadManager
from src.slack_formatters import format_interrupt_message


# ========== Test Fixtures ==========

@pytest.fixture
def mock_llm():
    """Create a mock LLM for testing."""
    llm = MagicMock()
    
    # Mock structured output responses
    llm.with_structured_output.return_value.invoke = MagicMock()
    
    return llm


@pytest.fixture
def checkpointer():
    """Create an in-memory checkpointer for testing."""
    return MemorySaver()


@pytest.fixture
def thread_manager():
    """Create a ThreadManager instance for testing."""
    return ThreadManager()


@pytest.fixture
def sample_state():
    """Create a sample initial state for testing."""
    return {
        "user_query": "What are our top customer pain points?",
        "messages": [HumanMessage(content="What are our top customer pain points?")],
        "investigation_objective": None,
        "investigation_tasks": None,
        "final_report": None,
        "selected_agents": [],
        "investigation_complete": False,
        "approval_status": None,
        "user_feedback": None,
        "context": {},
        "context_questions": None,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "product_context_summary": "Test product context",
        "product_manager_context_summary": "Test PM context",
        "data_sources": ["hubspot", "slack", "jira", "pendo"],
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


# ========== Direct Graph Testing ==========

class TestInterruptResume:
    """Test the core interrupt/resume functionality."""
    
    def test_context_clarification_interrupt(self, mock_llm, checkpointer, sample_state):
        """Test that context_checker properly triggers interrupt when context is insufficient."""
        
        # Configure mock to return insufficient context
        mock_context_eval = MagicMock()
        mock_context_eval.context_sufficient = False
        mock_context_eval.clarifying_questions = [
            "What timeframe should we analyze?",
            "Are there specific user segments to focus on?"
        ]
        mock_llm.with_structured_output.return_value.invoke.return_value = mock_context_eval
        
        # Build brainstorm subgraph
        brainstorm_graph = build_brainstorm_subgraph(mock_llm, checkpointer)
        
        # Create config with thread ID
        config = {
            "configurable": {"thread_id": f"test_{uuid.uuid4()}"},
            "recursion_limit": 10
        }
        
        # Invoke the graph - should hit interrupt at human_feedback_1
        result = brainstorm_graph.invoke(sample_state, config)
        
        # Verify interrupt was triggered
        assert "__interrupt__" in result
        interrupt_info = result["__interrupt__"][0]
        
        # Verify interrupt payload contains questions
        assert "questions" in interrupt_info.value
        assert interrupt_info.value["questions"] == mock_context_eval.clarifying_questions
        assert "message" in interrupt_info.value
        
        print(f"✅ Context clarification interrupt triggered successfully")
        print(f"   Interrupt payload: {interrupt_info.value}")
        
        # Test resuming with additional context
        resume_response = "We should focus on Q4 2024, specifically enterprise customers"
        resumed_result = brainstorm_graph.invoke(
            Command(resume=resume_response),
            config
        )
        
        # After resume, should have updated messages
        assert any("Additional context received" in str(msg.content) 
                  for msg in resumed_result.get("messages", [])
                  if hasattr(msg, 'content'))
        
        print(f"✅ Successfully resumed after context clarification")
    
    def test_plan_approval_interrupt(self, mock_llm, checkpointer, sample_state):
        """Test that brainstorm properly triggers interrupt for plan approval."""
        
        # Configure mock for context sufficient → create plan → approval needed
        mock_context_eval = MagicMock()
        mock_context_eval.context_sufficient = True
        
        mock_plan = MagicMock()
        mock_plan.investigation_objective = "Investigate top customer pain points in Q4"
        mock_plan.tasks = [
            MagicMock(id=1, description="Analyze support tickets", agent="hubspot", priority=1),
            MagicMock(id=2, description="Review team discussions", agent="slack", priority=2)
        ]
        mock_plan.selected_agents = ["hubspot", "slack"]
        
        # Setup mock responses in sequence
        mock_llm.with_structured_output.return_value.invoke.side_effect = [
            mock_context_eval,  # First call: context checker
            mock_plan,          # Second call: brainstorm planning
        ]
        
        # Build brainstorm subgraph
        brainstorm_graph = build_brainstorm_subgraph(mock_llm, checkpointer)
        
        # Create config with thread ID
        config = {
            "configurable": {"thread_id": f"test_{uuid.uuid4()}"},
            "recursion_limit": 10
        }
        
        # Invoke the graph - should hit interrupt at human_feedback_2
        result = brainstorm_graph.invoke(sample_state, config)
        
        # Verify interrupt was triggered
        assert "__interrupt__" in result
        interrupt_info = result["__interrupt__"][0]
        
        # Verify interrupt payload contains plan
        assert "plan" in interrupt_info.value
        assert "selected_agents" in interrupt_info.value
        assert interrupt_info.value["selected_agents"] == ["hubspot", "slack"]
        
        print(f"✅ Plan approval interrupt triggered successfully")
        print(f"   Plan in interrupt: {interrupt_info.value['plan']}")
        
        # Test approving the plan
        mock_interpretation = MagicMock()
        mock_interpretation.approval_status = "approved"
        mock_llm.with_structured_output.return_value.invoke.side_effect = [mock_interpretation]
        
        resumed_result = brainstorm_graph.invoke(
            Command(resume="looks good, approved!"),
            config
        )
        
        # Verify plan was set in state
        assert resumed_result.get("investigation_objective") == mock_plan.investigation_objective
        assert resumed_result.get("selected_agents") == mock_plan.selected_agents
        
        print(f"✅ Successfully approved plan and completed brainstorm")
    
    def test_plan_revision_flow(self, mock_llm, checkpointer, sample_state):
        """Test the plan revision flow when user requests changes."""
        
        # Configure initial mocks
        mock_context_eval = MagicMock()
        mock_context_eval.context_sufficient = True
        
        initial_plan = MagicMock()
        initial_plan.investigation_objective = "Initial investigation objective"
        initial_plan.tasks = [
            MagicMock(id=1, description="Task 1", agent="hubspot", priority=1)
        ]
        initial_plan.selected_agents = ["hubspot"]
        
        mock_llm.with_structured_output.return_value.invoke.side_effect = [
            mock_context_eval,
            initial_plan,
        ]
        
        # Build brainstorm subgraph
        brainstorm_graph = build_brainstorm_subgraph(mock_llm, checkpointer)
        
        config = {
            "configurable": {"thread_id": f"test_{uuid.uuid4()}"},
            "recursion_limit": 10
        }
        
        # First invocation - get initial plan
        result = brainstorm_graph.invoke(sample_state, config)
        assert "__interrupt__" in result
        
        # Request revision
        mock_interpretation = MagicMock()
        mock_interpretation.approval_status = "revision_requested"
        mock_interpretation.specific_feedback = "Please also check Jira for development issues"
        mock_interpretation.agents_to_add = ["jira"]
        mock_interpretation.agents_to_remove = []
        mock_interpretation.investigation_modifications = "Include development perspective"
        
        revised_plan = MagicMock()
        revised_plan.investigation_objective = "Revised investigation with development focus"
        revised_plan.tasks = [
            MagicMock(id=1, description="Task 1", agent="hubspot", priority=1),
            MagicMock(id=2, description="Check dev issues", agent="jira", priority=2)
        ]
        revised_plan.selected_agents = ["hubspot", "jira"]
        
        mock_llm.with_structured_output.return_value.invoke.side_effect = [
            mock_interpretation,  # Interpret revision request
            revised_plan,        # Generate revised plan
        ]
        
        # Resume with revision request
        result = brainstorm_graph.invoke(
            Command(resume="Also check jira for any development issues"),
            config
        )
        
        # Should get another interrupt for revised plan approval
        assert "__interrupt__" in result
        interrupt_info = result["__interrupt__"][0]
        assert "jira" in interrupt_info.value["selected_agents"]
        
        # Verify revision count increased
        assert result.get("revision_count", 0) == 1
        
        print(f"✅ Plan revision flow completed successfully")
        print(f"   Revision count: {result.get('revision_count')}")
        print(f"   Updated agents: {interrupt_info.value['selected_agents']}")


# ========== Slack Integration Testing ==========

class TestSlackIntegration:
    """Test the Slack bot's handling of interrupts."""
    
    @pytest.mark.asyncio
    async def test_investigation_with_interrupt(self, thread_manager):
        """Test full investigation flow with interrupt handling."""
        
        # Create mock say function to simulate Slack
        messages_sent = []
        async def mock_say(thread_ts=None, text=None, blocks=None):
            messages_sent.append({
                "thread_ts": thread_ts,
                "text": text,
                "blocks": blocks
            })
            return {"ts": thread_ts or "test_thread_ts"}
        
        # Create investigation runner with mocked graph
        runner = InvestigationRunner(thread_manager)
        
        # Mock the graph to return an interrupt
        mock_graph = MagicMock()
        mock_result_with_interrupt = {
            "__interrupt__": [{
                "value": {
                    "questions": ["What timeframe?", "Which customers?"],
                    "message": "Need more context"
                },
                "resumable": True
            }],
            "messages": [],
            "investigation_complete": False
        }
        
        # Configure mock graph behavior
        mock_graph.invoke.side_effect = [
            mock_result_with_interrupt,  # First call returns interrupt
            {"investigation_complete": True, "final_report": "Test report"}  # After resume
        ]
        
        runner.graph = mock_graph
        
        # Start investigation in background
        thread_ts = "test_thread_123"
        channel = "test_channel"
        query = "Test query"
        
        # Run investigation with simulated interrupt/resume
        investigation_task = asyncio.create_task(
            runner.run_investigation(thread_ts, channel, query, mock_say)
        )
        
        # Wait a bit for interrupt to be hit
        await asyncio.sleep(0.1)
        
        # Verify thread is waiting for input
        assert thread_manager.is_waiting_for_input(thread_ts)
        
        # Simulate user providing input
        await thread_manager.provide_user_input(thread_ts, "Focus on Q4 2024")
        
        # Wait for investigation to complete
        await investigation_task
        
        # Verify messages were sent
        assert len(messages_sent) > 0
        
        # Check that interrupt message was formatted and sent
        interrupt_messages = [m for m in messages_sent if m.get("text") == "Input needed for investigation"]
        assert len(interrupt_messages) > 0
        
        # Check that final report was sent
        final_messages = [m for m in messages_sent if "Complete" in str(m.get("text", ""))]
        assert len(final_messages) > 0
        
        print(f"✅ Slack integration with interrupt/resume working correctly")
        print(f"   Messages sent: {len(messages_sent)}")
        print(f"   Interrupt messages: {len(interrupt_messages)}")
    
    def test_interrupt_message_formatting(self):
        """Test that interrupt messages are properly formatted for Slack."""
        
        # Test context questions formatting
        context_interrupt = MagicMock()
        context_interrupt.value = {
            "questions": ["What timeframe?", "Which customer segment?"],
            "message": "I need more information"
        }
        
        blocks = format_interrupt_message(context_interrupt)
        
        # Verify block structure
        assert len(blocks) > 0
        assert any(block.get("type") == "header" for block in blocks)
        assert any("Need More Information" in str(block.get("text", {}).get("text", "")) 
                  for block in blocks)
        
        # Verify questions are included
        questions_text = str(blocks)
        assert "What timeframe?" in questions_text
        assert "Which customer segment?" in questions_text
        
        print(f"✅ Context interrupt message formatted correctly")
        
        # Test plan approval formatting
        plan_interrupt = MagicMock()
        plan_interrupt.value = {
            "plan": "Investigation plan:\n1. Check HubSpot\n2. Review Slack",
            "selected_agents": ["hubspot", "slack"],
            "message": "Please review this plan"
        }
        
        blocks = format_interrupt_message(plan_interrupt)
        
        # Verify plan is included
        assert any("Investigation Plan" in str(block.get("text", {}).get("text", ""))
                  for block in blocks)
        
        plan_text = str(blocks)
        assert "hubspot" in plan_text.lower()
        assert "slack" in plan_text.lower()
        
        print(f"✅ Plan approval interrupt message formatted correctly")


# ========== State Persistence Testing ==========

class TestStatePersistence:
    """Test state persistence across interrupts."""
    
    def test_state_preserved_across_interrupt(self, mock_llm, checkpointer, sample_state):
        """Test that state is properly preserved when interrupt occurs."""
        
        # Configure mock for interrupt
        mock_context_eval = MagicMock()
        mock_context_eval.context_sufficient = False
        mock_context_eval.clarifying_questions = ["Test question"]
        mock_llm.with_structured_output.return_value.invoke.return_value = mock_context_eval
        
        # Build brainstorm subgraph
        brainstorm_graph = build_brainstorm_subgraph(mock_llm, checkpointer)
        
        thread_id = f"test_{uuid.uuid4()}"
        config = {"configurable": {"thread_id": thread_id}}
        
        # Add some test data to state
        sample_state["test_data"] = "should_be_preserved"
        
        # First invocation - hit interrupt
        result1 = brainstorm_graph.invoke(sample_state, config)
        assert "__interrupt__" in result1
        
        # Get state from checkpointer
        saved_state = brainstorm_graph.get_state(config)
        
        # Verify state was saved
        assert saved_state is not None
        assert saved_state.values.get("test_data") == "should_be_preserved"
        assert saved_state.values.get("user_query") == sample_state["user_query"]
        
        print(f"✅ State properly saved at interrupt point")
        
        # Resume with new context
        mock_context_eval.context_sufficient = True
        mock_plan = MagicMock()
        mock_plan.investigation_objective = "Test objective"
        mock_plan.tasks = []
        mock_plan.selected_agents = []
        mock_llm.with_structured_output.return_value.invoke.side_effect = [
            mock_context_eval,
            mock_plan
        ]
        
        result2 = brainstorm_graph.invoke(
            Command(resume="Additional context here"),
            config
        )
        
        # Verify original state data is still present
        assert result2.get("test_data") == "should_be_preserved"
        assert result2.get("user_query") == sample_state["user_query"]
        
        print(f"✅ State properly restored and maintained after resume")
    
    def test_multiple_interrupts_in_sequence(self, mock_llm, checkpointer, sample_state):
        """Test handling multiple interrupts in the same conversation."""
        
        # Configure mocks for multiple interrupts
        mock_context_eval = MagicMock()
        mock_context_eval.context_sufficient = False
        mock_context_eval.clarifying_questions = ["First question"]
        
        mock_llm.with_structured_output.return_value.invoke.return_value = mock_context_eval
        
        brainstorm_graph = build_brainstorm_subgraph(mock_llm, checkpointer)
        
        thread_id = f"test_{uuid.uuid4()}"
        config = {"configurable": {"thread_id": thread_id}}
        
        # First interrupt
        result1 = brainstorm_graph.invoke(sample_state, config)
        assert "__interrupt__" in result1
        
        # Resume but hit second interrupt (for plan approval)
        mock_context_eval.context_sufficient = True
        mock_plan = MagicMock()
        mock_plan.investigation_objective = "Test"
        mock_plan.tasks = [MagicMock(id=1, description="Test", agent="hubspot", priority=1)]
        mock_plan.selected_agents = ["hubspot"]
        
        mock_llm.with_structured_output.return_value.invoke.side_effect = [
            mock_context_eval,
            mock_plan
        ]
        
        result2 = brainstorm_graph.invoke(
            Command(resume="Answer to first question"),
            config
        )
        
        # Should hit second interrupt for plan approval
        assert "__interrupt__" in result2
        assert result2.get("investigation_objective") == "Test"
        
        print(f"✅ Multiple interrupts handled correctly in sequence")


# ========== Error Handling Testing ==========

class TestErrorHandling:
    """Test error handling in interrupt/resume flows."""
    
    @pytest.mark.asyncio
    async def test_timeout_handling(self, thread_manager):
        """Test that investigations handle timeouts gracefully."""
        
        runner = InvestigationRunner(thread_manager)
        
        # Mock graph that never completes
        mock_graph = MagicMock()
        mock_graph.invoke.side_effect = asyncio.TimeoutError("Test timeout")
        runner.graph = mock_graph
        
        messages = []
        async def mock_say(thread_ts=None, text=None, **kwargs):
            messages.append(text)
            return {"ts": thread_ts}
        
        # Run investigation
        await runner.run_investigation(
            "test_thread", "test_channel", "test_query", mock_say
        )
        
        # Verify timeout message was sent
        timeout_messages = [m for m in messages if "timed out" in str(m).lower()]
        assert len(timeout_messages) > 0
        
        # Verify thread was cleaned up
        assert not thread_manager.is_waiting_for_input("test_thread")
        
        print(f"✅ Timeout handling working correctly")
    
    @pytest.mark.asyncio
    async def test_concurrent_investigations(self, thread_manager):
        """Test that multiple concurrent investigations don't interfere."""
        
        runner = InvestigationRunner(thread_manager)
        
        # Track which threads received messages
        thread_messages = {}
        
        async def mock_say(thread_ts=None, text=None, **kwargs):
            if thread_ts not in thread_messages:
                thread_messages[thread_ts] = []
            thread_messages[thread_ts].append(text)
            return {"ts": thread_ts}
        
        # Mock graph with different behaviors for different threads
        def mock_invoke(state, config):
            thread_id = config.get("configurable", {}).get("thread_id", "")
            if "thread1" in thread_id:
                return {
                    "__interrupt__": [{"value": {"message": "Thread 1 interrupt"}}],
                    "investigation_complete": False
                }
            else:
                return {"investigation_complete": True, "final_report": "Thread 2 report"}
        
        mock_graph = MagicMock()
        mock_graph.invoke.side_effect = mock_invoke
        runner.graph = mock_graph
        
        # Start two investigations concurrently
        task1 = asyncio.create_task(
            runner.run_investigation("thread1", "channel", "query1", mock_say)
        )
        task2 = asyncio.create_task(
            runner.run_investigation("thread2", "channel", "query2", mock_say)
        )
        
        # Thread 1 should be waiting, thread 2 should complete
        await asyncio.sleep(0.1)
        
        assert thread_manager.is_waiting_for_input("thread1")
        assert not thread_manager.is_waiting_for_input("thread2")
        
        # Provide input to thread1
        await thread_manager.provide_user_input("thread1", "Resume thread 1")
        
        # Clean up
        try:
            await asyncio.wait_for(task1, timeout=1.0)
        except:
            pass
        
        await task2
        
        print(f"✅ Concurrent investigations handled independently")


# ========== Integration Test Runner ==========

def run_all_tests():
    """Run all tests and report results."""
    
    print("\n" + "="*60)
    print("🧪 INTERRUPT/RESUME PATTERN TEST SUITE")
    print("="*60 + "\n")
    
    # Create fixtures
    mock_llm = Mock()
    mock_llm.with_structured_output.return_value.invoke = Mock()
    checkpointer = MemorySaver()
    thread_manager = ThreadManager()
    sample_state = {
        "user_query": "Test query",
        "messages": [HumanMessage(content="Test query")],
        "investigation_objective": None,
        "investigation_tasks": None,
        "final_report": None,
        "selected_agents": [],
        "investigation_complete": False,
        "approval_status": None,
        "user_feedback": None,
        "context": {},
        "context_questions": None,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "product_context_summary": "Test context",
        "product_manager_context_summary": "Test PM context",
        "data_sources": ["hubspot", "slack", "jira", "pendo"],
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
    
    # Run tests
    test_interrupt = TestInterruptResume()
    test_slack = TestSlackIntegration()
    test_persistence = TestStatePersistence()
    test_errors = TestErrorHandling()
    
    try:
        print("📋 Testing Core Interrupt/Resume Functionality...")
        test_interrupt.test_context_clarification_interrupt(mock_llm, checkpointer, sample_state.copy())
        test_interrupt.test_plan_approval_interrupt(mock_llm, checkpointer, sample_state.copy())
        test_interrupt.test_plan_revision_flow(mock_llm, checkpointer, sample_state.copy())
        
        print("\n📱 Testing Slack Integration...")
        asyncio.run(test_slack.test_investigation_with_interrupt(thread_manager))
        test_slack.test_interrupt_message_formatting()
        
        print("\n💾 Testing State Persistence...")
        test_persistence.test_state_preserved_across_interrupt(mock_llm, checkpointer, sample_state.copy())
        test_persistence.test_multiple_interrupts_in_sequence(mock_llm, checkpointer, sample_state.copy())
        
        print("\n⚠️ Testing Error Handling...")
        asyncio.run(test_errors.test_timeout_handling(ThreadManager()))
        asyncio.run(test_errors.test_concurrent_investigations(ThreadManager()))
        
        print("\n" + "="*60)
        print("✅ ALL TESTS PASSED SUCCESSFULLY!")
        print("="*60 + "\n")
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {str(e)}")
        raise


if __name__ == "__main__":
    run_all_tests()
