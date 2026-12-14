"""Lifecycle callbacks and dependency helpers for LangGraph workflow execution."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from app.agents.state import SubtaskState


@dataclass
class WorkflowCallbacks:
    """Hooks invoked by LangGraph nodes to persist state and stream live events."""

    on_agent_start: Callable[[str, str], None] = lambda agent, msg: None
    on_activity: Callable[[str, str, str, dict[str, Any]], None] = (
        lambda agent, action, msg, meta: None
    )
    on_plan_created: Callable[[str, str, list[SubtaskState]], None] = (
        lambda title, strategy, subtasks: None
    )
    on_subtask_updated: Callable[[SubtaskState], None] = lambda subtask: None
    on_subtask_added: Callable[[SubtaskState], None] = lambda subtask: None
    on_memory_updated: Callable[[str, str, Any], None] = lambda key, author, value: None
    on_review_completed: Callable[[int, bool, int], None] = (
        lambda score, approved, revision_count: None
    )
    is_cancelled: Callable[[], bool] = lambda: False


def dependencies_satisfied(subtask: SubtaskState, all_subtasks: list[SubtaskState]) -> bool:
    """Return True when every dependency step_index has completed."""
    completed_indices = {s["step_index"] for s in all_subtasks if s["status"] == "completed"}
    return all(dep in completed_indices for dep in subtask.get("depends_on", []))
