"""Shared LangGraph state definition for multi-agent collaboration."""

from typing import Any, Literal, TypedDict


class SubtaskState(TypedDict):
    """Runtime representation of a delegated subtask inside LangGraph state."""

    step_index: int
    title: str
    description: str
    assigned_agent: Literal["researcher", "analyst", "builder"]
    status: Literal["pending", "in_progress", "completed", "failed"]
    depends_on: list[int]
    output: str | None


class AgentFlowState(TypedDict):
    """Shared state passed across Planner, Researcher, Analyst, Reviewer, and Synthesizer."""

    task_id: str
    user_prompt: str
    task_title: str
    strategy_summary: str
    subtasks: list[SubtaskState]
    active_subtask_index: int | None
    next_agent: Literal["researcher", "analyst", "builder", "reviewer", "synthesizer", "cancelled"]
    shared_memory: dict[str, Any]
    revision_count: int
    max_revisions: int
    quality_score: int | None
    final_response: str | None
    cancelled: bool
