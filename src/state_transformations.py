"""
State Utility Functions for Product Oracle v2
Provides context merging and memory management utilities for the shared state pattern.
"""

import time
from typing import Dict, Any, List
from langmem.short_term import RunningSummary, SummarizationNode
from langchain_core.messages.utils import count_tokens_approximately
from langchain_core.messages import AnyMessage

from src.state_schemas import (
    OverallState,
)


# ========== Context Merge Strategy ==========


def merge_context(parent_context: Dict, child_context: Dict) -> Dict:
    """
    Enhanced context merging with better RunningSummary handling.

    Args:
        parent_context: Context from parent state
        child_context: Context from child subgraph

    Returns:
        dict: Merged context preserving memory state and metadata
    """
    merged = parent_context.copy()

    for key, value in child_context.items():
        if key in merged and isinstance(value, RunningSummary):
            # Preserve the most recent RunningSummary state with metadata
            if hasattr(value, "last_updated") and hasattr(merged[key], "last_updated"):
                merged[key] = (
                    value
                    if value.last_updated > merged[key].last_updated
                    else merged[key]
                )
            else:
                merged[key] = value
        else:
            merged[key] = value

    # Add merge metadata
    merged["_merge_timestamp"] = time.time()
    merged["_merge_source"] = "subgraph_merge"

    return merged


# ========== Unified SummarizationNode Strategy ==========


# NOTE: llm will be initialized in main.py and passed to these functions
def get_shared_summarization_config(llm):
    """
    Get shared summarization configuration across all components.

    Args:
        llm: The language model instance to use

    Returns:
        dict: Configuration for SummarizationNode
    """
    return {
        "token_counter": count_tokens_approximately,
        "model": llm,
        "max_tokens": 5000,
        "max_summary_tokens": 2500,
        "output_messages_key": "messages",  # Consistent output key
    }


def get_supervisor_summarization_config(llm):
    """
    Get supervisor-specific configuration with larger context.

    Args:
        llm: The language model instance to use

    Returns:
        dict: Configuration for supervisor SummarizationNode
    """
    config = get_shared_summarization_config(llm)
    config["max_tokens"] = 8000
    config["max_summary_tokens"] = 4000
    return config


def create_agent_summarization_node(llm):
    """Create agent-level summarization node"""
    return SummarizationNode(**get_shared_summarization_config(llm))


def create_supervisor_summarization_node(llm):
    """Create supervisor-level summarization node with larger context"""
    return SummarizationNode(**get_supervisor_summarization_config(llm))
