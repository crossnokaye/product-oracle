# Approval Loop Disable Guide

## Overview

This document explains how the approval loop functionality was temporarily disabled in Product Oracle v2 and how to re-enable it in the future.

## Current State (Approval Loop DISABLED)

### Flow
```
brainstorm → supervisor → report → END
```

The investigation completes immediately after the report is generated and delivered to the user.

### Implementation

#### 1. Environment Variable Control
**File**: `.env`
```bash
ENABLE_APPROVAL_LOOP=false  # Set to "true" to re-enable
```

#### 2. Report Subgraph Modification
**File**: `src/subgraphs/report.py`
- Function: `finalize_report()`
- Added logic to check `ENABLE_APPROVAL_LOOP` environment variable
- Sets `investigation_complete=True` when approval loop is disabled
- This signals to the investigation runner that the workflow is complete

```python
# Check if approval loop is enabled via environment variable
import os
enable_approval_loop = os.getenv("ENABLE_APPROVAL_LOOP", "false").lower() == "true"

# Return with investigation_complete flag based on approval setting
return {
    "messages": [...],
    "final_report": [compiled_report],
    "investigation_complete": not enable_approval_loop,  # Complete if approval disabled
}
```

#### 3. Main Graph Conditional Routing
**File**: `src/main.py`
- Function: `should_run_approval()`
- Added conditional edge after report subgraph
- Routes to END if approval is disabled or investigation is complete
- Routes to approval subgraph only if enabled

```python
def should_run_approval(state: OverallState):
    """
    Route after report completion based on approval loop configuration.
    If approval loop is disabled or investigation is complete, end the workflow.
    Otherwise, proceed to approval subgraph.
    """
    import os
    enable_approval_loop = os.getenv("ENABLE_APPROVAL_LOOP", "false").lower() == "true"
    investigation_complete = state.get("investigation_complete", False)
    
    if not enable_approval_loop or investigation_complete:
        return END
    else:
        return "approval"

builder.add_conditional_edges("report", should_run_approval)
```

## How It Works

1. **Report Generation**: The report subgraph completes normally
2. **Check Flag**: The `finalize_report()` node checks the `ENABLE_APPROVAL_LOOP` environment variable
3. **Set Completion**: If disabled (default), sets `investigation_complete=True`
4. **Route Decision**: Main graph's `should_run_approval()` checks both the env var and completion flag
5. **End Workflow**: If either condition indicates completion, routes to END
6. **Post Report**: Investigation runner detects `investigation_complete=True` and calls `_post_final_report()`
7. **Cleanup**: Thread manager cleans up via `complete_investigation()`

## Re-enabling the Approval Loop (Future)

When you're ready to restore the original approval functionality:

### Step 1: Update Environment Variable
**File**: `.env`
```bash
ENABLE_APPROVAL_LOOP=true  # Change from false to true
```

### Step 2: Restart the Application
The changes will take effect immediately upon restart. No code changes needed.

### Step 3: Expected Behavior
```
brainstorm → supervisor → report → approval → (approved: END | needs_revision: brainstorm)
```

After the report is delivered:
1. User receives the report via Slack
2. System waits for user feedback (interrupt point)
3. User can either:
   - Approve the report → Investigation ends
   - Request revisions → Loops back to brainstorm with feedback

## Files Modified

### Core Changes
1. **`src/subgraphs/report.py`**
   - Added environment variable check in `finalize_report()`
   - Sets `investigation_complete` flag based on approval loop setting

2. **`src/main.py`**
   - Added `should_run_approval()` conditional routing function
   - Routes to END when approval is disabled

3. **`.env`**
   - Added `ENABLE_APPROVAL_LOOP=false` configuration

### Unchanged Files (Preserved for Future Use)
- **`src/subgraphs/approval.py`** - Fully intact, no changes
- **`src/utils/thread_manager.py`** - No changes needed
- **`src/investigation_runner.py`** - Already handles completion detection

## Benefits of This Approach

### ✅ Advantages
1. **Zero Code Deletion**: All approval code remains intact
2. **Single Toggle**: Change one environment variable to switch modes
3. **Easy Restoration**: Just flip the flag back when ready
4. **Clean Separation**: Configuration drives behavior, not code changes
5. **Production Safe**: Investigation runner already handles completion properly
6. **No Breaking Changes**: Existing code paths all work correctly

### ⚠️ Important Notes
- The approval subgraph is still built and included in the graph
- It's simply not reached when the flag is disabled
- All interrupt handling logic remains functional for other use cases
- Thread manager cleanup works identically in both modes

## Testing Recommendations

### When Re-enabling
1. **Test Basic Flow**: Run a simple investigation end-to-end
2. **Test Approval**: Verify interrupt works and user can approve
3. **Test Revision Loop**: Verify revision requests loop back correctly
4. **Test Multiple Investigations**: Ensure concurrent handling still works

### Current State (Disabled)
1. ✅ Investigation completes after report delivery
2. ✅ Thread manager cleans up properly
3. ✅ No hanging interrupts or waiting states
4. ✅ Multiple concurrent investigations work correctly

## Troubleshooting

### Approval Loop Not Disabling
1. Check `.env` file has `ENABLE_APPROVAL_LOOP=false`
2. Restart the application to load new env variable
3. Verify no other `.env` files are overriding (staging, production, etc.)

### Approval Loop Not Re-enabling
1. Check `.env` file has `ENABLE_APPROVAL_LOOP=true`
2. Restart the application
3. Test with a simple investigation
4. Check logs for "Approval loop enabled" message

## Architecture Decision

This approach was chosen over alternatives because:

### Alternative 1: Delete Approval Code ❌
- Would require rewriting when needed
- Risk of losing implementation details
- More work to restore

### Alternative 2: Comment Out Edges ❌
- Code would look messy
- Easy to forget what was commented and why
- Not a clean solution

### Alternative 3: State Field Only ❌
- Would require passing state through all layers
- More complex than environment variable
- Less flexible for deployment scenarios

### Chosen: Environment Variable + Conditional Routing ✅
- Clean, simple, reversible
- Production-ready
- No code deletion
- Single source of truth

## Version History

- **2025-01-14**: Approval loop disabled via `ENABLE_APPROVAL_LOOP=false`
  - Report ends workflow when complete
  - All approval code preserved intact
  - Easy restoration path documented

---

*For questions or issues, refer to the implementation files or this documentation.*
