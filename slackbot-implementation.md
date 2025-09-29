# Product Oracle Slack Bot Implementation Plan

## Overview
This document outlines the technical implementation plan for integrating Product Oracle v2 with Slack, enabling users to initiate and interact with AI-powered investigations directly through Slack using the `/investigate` command.

## Architecture Summary

### Core Components
1. **Slack Bot Application** - Socket Mode connection for real-time events
2. **Investigation Runner** - Async wrapper for LangGraph execution
3. **Thread Manager** - In-memory tracking of active investigations
4. **Message Formatter** - Rich Slack Block Kit formatting

### Key Design Decisions
- **Socket Mode**: Direct WebSocket connection, no public URLs required
- **Stateless**: Each investigation is independent, no persistence
- **Concurrent**: Multiple investigations can run simultaneously via asyncio
- **Thread-Based**: All communication happens in Slack threads

## Technical Architecture

### 1. Slack Bot Setup (`src/slack_bot.py`)

```python
import os
import asyncio
from slack_bolt.adapter.socket_mode.aiohttp import AsyncSocketModeHandler
from slack_bolt.app.async_app import AsyncApp
from dotenv import load_dotenv

from src.investigation_runner import InvestigationRunner
from src.utils.thread_manager import ThreadManager

# Load environment variables
load_dotenv()

# Initialize the app with tokens
app = AsyncApp(
    token=os.environ.get("SLACK_BOT_TOKEN"),
    app_token=os.environ.get("SLACK_APP_TOKEN")
)

# Initialize managers
thread_manager = ThreadManager()
investigation_runner = InvestigationRunner(thread_manager)

@app.command("/investigate")
async def handle_investigate(ack, command, say):
    """Handle the /investigate slash command"""
    await ack()  # Acknowledge immediately
    
    # Create thread with initial message
    result = await say(
        text="🔍 Starting investigation...",
        blocks=create_investigation_start_blocks(command['text'])
    )
    
    # Start investigation in background
    thread_ts = result['ts']
    asyncio.create_task(
        investigation_runner.run_investigation(
            thread_ts=thread_ts,
            channel=command['channel_id'],
            query=command['text'],
            say=say
        )
    )

@app.event("message")
async def handle_thread_message(event, say):
    """Handle messages in threads for interrupt responses"""
    if 'thread_ts' in event:
        # Check if this thread has an active investigation
        if thread_manager.is_waiting_for_input(event['thread_ts']):
            await thread_manager.provide_user_input(
                thread_ts=event['thread_ts'],
                user_input=event['text']
            )
```

### 2. Investigation Runner (`src/investigation_runner.py`)

```python
import asyncio
import uuid
from typing import Optional
from langgraph.types import Command
from src.main import build_main_graph, initialize_subgraphs
from src.slack_formatters import (
    format_interrupt_message,
    format_progress_update,
    format_final_report
)

class InvestigationRunner:
    def __init__(self, thread_manager):
        self.thread_manager = thread_manager
        self.subgraphs = initialize_subgraphs()
        self.graph = build_main_graph(self.subgraphs)
    
    async def run_investigation(self, thread_ts: str, channel: str, query: str, say):
        """Run a complete investigation with interrupt handling"""
        
        # Create unique LangGraph thread ID
        lg_thread_id = f"slack_{thread_ts}_{uuid.uuid4()}"
        
        # Initialize state
        state = self._create_initial_state(query)
        config = {
            "configurable": {"thread_id": lg_thread_id},
            "recursion_limit": 100
        }
        
        try:
            # Track this investigation
            self.thread_manager.start_investigation(thread_ts)
            
            # Run investigation with interrupt handling
            while True:
                # Execute graph
                result = await self.graph.ainvoke(state, config)
                
                # Check for interrupts
                if "__interrupt__" in result:
                    interrupt_data = result["__interrupt__"][0]
                    
                    # Post interrupt message to Slack
                    await self._handle_interrupt(
                        thread_ts, channel, interrupt_data, say
                    )
                    
                    # Wait for user response
                    user_response = await self.thread_manager.wait_for_input(thread_ts)
                    
                    # Resume with user input
                    state = Command(resume=user_response)
                else:
                    # Investigation complete
                    break
            
            # Format and post final report
            await self._post_final_report(thread_ts, channel, result, say)
            
        except Exception as e:
            await say(
                thread_ts=thread_ts,
                text=f"❌ Investigation failed: {str(e)}"
            )
        finally:
            self.thread_manager.complete_investigation(thread_ts)
    
    async def _handle_interrupt(self, thread_ts, channel, interrupt_data, say):
        """Handle interrupt by posting to Slack and waiting for response"""
        
        # Format interrupt message based on type
        blocks = format_interrupt_message(interrupt_data)
        
        # Post to thread
        await say(
            thread_ts=thread_ts,
            blocks=blocks,
            text="Input needed for investigation"
        )
        
        # Mark thread as waiting for input
        self.thread_manager.mark_waiting_for_input(thread_ts)
```

### 3. Thread Manager (`src/utils/thread_manager.py`)

```python
import asyncio
from typing import Dict, Optional

class ThreadManager:
    """Manages active investigations and thread state"""
    
    def __init__(self):
        self.active_investigations: Dict[str, asyncio.Event] = {}
        self.user_inputs: Dict[str, asyncio.Queue] = {}
        self.waiting_for_input: set = set()
    
    def start_investigation(self, thread_ts: str):
        """Register a new investigation"""
        self.active_investigations[thread_ts] = asyncio.Event()
        self.user_inputs[thread_ts] = asyncio.Queue()
    
    def mark_waiting_for_input(self, thread_ts: str):
        """Mark thread as waiting for user input"""
        self.waiting_for_input.add(thread_ts)
    
    def is_waiting_for_input(self, thread_ts: str) -> bool:
        """Check if thread is waiting for input"""
        return thread_ts in self.waiting_for_input
    
    async def provide_user_input(self, thread_ts: str, user_input: str):
        """Provide user input to waiting investigation"""
        if thread_ts in self.user_inputs:
            await self.user_inputs[thread_ts].put(user_input)
            self.waiting_for_input.discard(thread_ts)
    
    async def wait_for_input(self, thread_ts: str) -> str:
        """Wait for user input (blocks until available)"""
        if thread_ts in self.user_inputs:
            return await self.user_inputs[thread_ts].get()
        raise ValueError(f"No investigation for thread {thread_ts}")
    
    def complete_investigation(self, thread_ts: str):
        """Clean up completed investigation"""
        self.active_investigations.pop(thread_ts, None)
        self.user_inputs.pop(thread_ts, None)
        self.waiting_for_input.discard(thread_ts)
```

### 4. Slack Formatters (`src/slack_formatters.py`)

```python
def format_interrupt_message(interrupt_data):
    """Format interrupt data into Slack blocks"""
    
    # Extract interrupt details
    value = interrupt_data.value
    
    # Check interrupt type
    if isinstance(value, dict):
        if "questions" in value:
            # Context clarification interrupt
            return format_context_questions(value)
        elif "plan" in value:
            # Plan approval interrupt
            return format_plan_approval(value)
    
    # Default format
    return [{
        "type": "section",
        "text": {
            "type": "mrkdwn",
            "text": f"*Input needed:*\n{str(value)}"
        }
    }]

def format_context_questions(interrupt_value):
    """Format context clarification questions"""
    questions = interrupt_value.get("questions", [])
    message = interrupt_value.get("message", "")
    
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "🤔 Need More Information"
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": message
            }
        }
    ]
    
    if questions:
        questions_text = "\n".join([f"• {q}" for q in questions])
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Questions:*\n{questions_text}"
            }
        })
    
    blocks.append({
        "type": "context",
        "elements": [{
            "type": "mrkdwn",
            "text": "_Reply in this thread to continue, or say 'skip' to proceed without additional context_"
        }]
    })
    
    return blocks

def format_plan_approval(interrupt_value):
    """Format investigation plan for approval"""
    plan = interrupt_value.get("plan", "")
    agents = interrupt_value.get("selected_agents", [])
    
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "📋 Investigation Plan"
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "*Please review the investigation plan:*"
            }
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": plan
            }
        }
    ]
    
    if agents:
        blocks.append({
            "type": "context",
            "elements": [{
                "type": "mrkdwn",
                "text": f"*Agents to use:* {', '.join(agents)}"
            }]
        })
    
    blocks.append({
        "type": "context",
        "elements": [{
            "type": "mrkdwn",
            "text": "_Reply 'approve' to proceed or provide feedback for changes_"
        }]
    })
    
    return blocks

def format_final_report(result):
    """Format the final investigation report with rich formatting"""
    
    # Extract report sections
    final_report = result.get("final_report", "No report generated")
    intro = result.get("intro", "")
    recommendations = result.get("recommendations", "")
    agents_used = result.get("selected_agents", [])
    
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": "📊 Investigation Complete",
                "emoji": True
            }
        },
        {
            "type": "divider"
        }
    ]
    
    # Executive Summary
    if intro:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*📝 Executive Summary*\n{intro[:2000]}"  # Slack limit
            }
        })
        blocks.append({"type": "divider"})
    
    # Main Report
    if isinstance(final_report, list) and final_report:
        report_text = final_report[0] if final_report else ""
    else:
        report_text = str(final_report)
    
    # Split long reports into multiple blocks
    if len(report_text) > 2000:
        chunks = [report_text[i:i+2000] for i in range(0, len(report_text), 2000)]
        for i, chunk in enumerate(chunks[:3]):  # Max 3 chunks
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*🔍 Findings (Part {i+1})*\n{chunk}"
                }
            })
    else:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*🔍 Key Findings*\n{report_text}"
            }
        })
    
    # Recommendations
    if recommendations:
        blocks.append({"type": "divider"})
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*💡 Recommendations*\n{recommendations[:2000]}"
            }
        })
    
    # Metadata
    blocks.append({"type": "divider"})
    blocks.append({
        "type": "context",
        "elements": [
            {
                "type": "mrkdwn",
                "text": f"*Agents Used:* {', '.join(agents_used) if agents_used else 'None'}"
            }
        ]
    })
    
    return blocks
```

## Integration Points with Product Oracle

### 1. Graph Initialization
- Import and use existing `build_main_graph()` from `src/main.py`
- Reuse `initialize_subgraphs()` for consistency

### 2. State Creation
```python
def _create_initial_state(query: str) -> dict:
    """Create initial state matching Product Oracle's OverallState"""
    from langchain_core.messages import HumanMessage
    
    return {
        "user_query": query,
        "messages": [HumanMessage(content=query)],
        "investigation_objective": None,
        "investigation_tasks": None,
        "final_report": None,
        "selected_agents": [],
        "investigation_complete": False,
        "approval_status": None,
        "user_feedback": None,
        "context": {},
        # All other required fields...
    }
```

### 3. Interrupt Handling
The system handles two types of interrupts:
1. **Context Clarification** (`human_feedback_1` in brainstorm)
2. **Plan Approval** (`human_feedback_2` in brainstorm)

Both use the `interrupt()` function with `Command(resume=...)` pattern.

## Implementation Steps

### Phase 1: Basic Setup (Day 1)
- [ ] Create `src/slack_bot.py` with Socket Mode setup
- [ ] Implement `/investigate` slash command handler
- [ ] Test basic message posting to threads

### Phase 2: Investigation Flow (Day 2)
- [ ] Create `src/investigation_runner.py`
- [ ] Implement async wrapper for LangGraph
- [ ] Add basic investigation execution without interrupts

### Phase 3: Interrupt Handling (Day 3)
- [ ] Create `src/utils/thread_manager.py`
- [ ] Implement interrupt detection and posting
- [ ] Add user input collection from threads
- [ ] Test `Command(resume=...)` flow

### Phase 4: Rich Formatting (Day 4)
- [ ] Create `src/slack_formatters.py`
- [ ] Implement Block Kit formatting for all message types
- [ ] Add progress updates for agent completion
- [ ] Format final reports with sections

### Phase 5: Testing & Polish (Day 5)
- [ ] Test concurrent investigations
- [ ] Add error handling and recovery
- [ ] Implement timeout handling
- [ ] Add loading indicators

## Running the Bot

### Prerequisites
```bash
# Install dependencies
pip install slack-bolt aiohttp

# Ensure environment variables are set
export SLACK_BOT_TOKEN=xoxb-...
export SLACK_APP_TOKEN=xapp-...
```

### Start the Bot
```python
# main_slack.py
import asyncio
from src.slack_bot import app
from slack_bolt.adapter.socket_mode.aiohttp import AsyncSocketModeHandler

async def main():
    handler = AsyncSocketModeHandler(app, os.environ["SLACK_APP_TOKEN"])
    await handler.start_async()

if __name__ == "__main__":
    asyncio.run(main())
```

## Testing Strategy

### 1. Unit Tests
- Test formatters with sample data
- Test thread manager state transitions
- Mock LangGraph for interrupt scenarios

### 2. Integration Tests
- Test full investigation flow with mock graph
- Test interrupt/resume cycles
- Test concurrent investigation handling

### 3. End-to-End Tests
- Test with real Product Oracle graph
- Test all interrupt scenarios
- Verify rich formatting in Slack

## Error Handling

### Investigation Failures
```python
try:
    result = await graph.ainvoke(state, config)
except Exception as e:
    await say(
        thread_ts=thread_ts,
        blocks=[{
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"❌ *Investigation Error*\n```{str(e)}```"
            }
        }]
    )
```

### Timeout Handling
```python
async def run_with_timeout(coro, timeout=300):  # 5 minute timeout
    try:
        return await asyncio.wait_for(coro, timeout=timeout)
    except asyncio.TimeoutError:
        return None
```

## Security Considerations

1. **Token Security**: Use environment variables, never commit tokens
2. **Input Validation**: Sanitize user inputs before passing to LangGraph
3. **Rate Limiting**: Implement per-user investigation limits if needed
4. **Channel Permissions**: Verify user has access to channel

## Future Enhancements

1. **Investigation History**: Add `/investigate-history` command
2. **Cancel Investigation**: Allow users to stop running investigations
3. **Export Results**: Generate PDF or markdown reports
4. **Scheduled Investigations**: Run investigations on a schedule
5. **Investigation Templates**: Pre-defined investigation patterns
