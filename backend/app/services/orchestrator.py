"""Task orchestration service connecting FastAPI, SQLAlchemy persistence, and LangGraph."""

from __future__ import annotations

import asyncio
import threading
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from app.agents.graph import WorkflowCallbacks, build_agentflow_graph
from app.agents.state import AgentFlowState, SubtaskState
from app.config import get_settings
from app.db.models import (
    AgentActivityRecord,
    SharedMemoryRecord,
    SubtaskRecord,
    TaskRecord,
    utc_now,
)
from app.db.session import SessionLocal
from app.llm.factory import build_llm_client
from app.services.event_bus import event_bus


class TaskExecutionRegistry:
    """Tracks cooperative cancellation flags and active background asyncio tasks."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cancel_flags: dict[str, threading.Event] = {}
        self._running_jobs: dict[str, asyncio.Task[None]] = {}

    def register(self, task_id: str) -> threading.Event:
        with self._lock:
            flag = threading.Event()
            self._cancel_flags[task_id] = flag
            return flag

    def attach_job(self, task_id: str, job: asyncio.Task[None]) -> None:
        with self._lock:
            self._running_jobs[task_id] = job

    def request_cancel(self, task_id: str) -> bool:
        with self._lock:
            flag = self._cancel_flags.get(task_id)
            if flag is not None:
                flag.set()
                return True
            return False

    def is_cancelled(self, task_id: str) -> bool:
        with self._lock:
            flag = self._cancel_flags.get(task_id)
            return flag.is_set() if flag is not None else False

    def cleanup(self, task_id: str) -> None:
        with self._lock:
            self._cancel_flags.pop(task_id, None)
            self._running_jobs.pop(task_id, None)


execution_registry = TaskExecutionRegistry()


def _derive_title(prompt: str, explicit_title: str | None) -> str:
    if explicit_title and explicit_title.strip():
        return explicit_title.strip()[:200]
    compact = " ".join(prompt.strip().split())
    return compact[:77] + "..." if len(compact) > 80 else compact


def create_task_record(
    db: Session,
    prompt: str,
    title: str | None,
    provider: str | None,
    model: str | None,
    max_revisions: int | None,
) -> TaskRecord:
    """Create and persist a new queued task."""
    cfg = get_settings()
    chosen_provider = provider or cfg.default_llm_provider
    if model and model.strip():
        chosen_model = model.strip()
    elif chosen_provider == "anthropic":
        chosen_model = cfg.anthropic_model
    elif chosen_provider == "ollama":
        chosen_model = cfg.ollama_model
    else:
        chosen_model = "agentflow-demo-simulator-v1"

    task = TaskRecord(
        title=_derive_title(prompt, title),
        prompt=prompt.strip(),
        status="queued",
        provider=chosen_provider,
        model=chosen_model,
        max_revisions=cfg.max_revisions if max_revisions is None else max_revisions,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def run_task_synchronously(
    task_id: str,
    session_factory: sessionmaker[Session] = SessionLocal,
    api_key: str | None = None,
    ollama_base_url: str | None = None,
) -> None:
    """Execute a task end-to-end inside LangGraph, persisting state and streaming SSE events."""
    cancel_flag = execution_registry.register(task_id)

    def with_db(fn) -> Any:
        with session_factory() as db:
            result = fn(db)
            db.commit()
            return result

    def mark_started(db: Session) -> tuple[str, str, str, int]:
        task = db.get(TaskRecord, task_id)
        if task is None:
            raise ValueError(f"Task {task_id} not found")
        task.status = "running"
        task.started_at = utc_now()
        task.current_agent = "planner"
        return task.prompt, task.provider, task.model, task.max_revisions

    try:
        prompt, provider, model, max_revisions = with_db(mark_started)
        event_bus.publish(task_id, "task_status", {"status": "running", "current_agent": "planner"})

        llm = build_llm_client(
            provider=provider,  # type: ignore[arg-type]
            model=model,
            api_key=api_key,
            ollama_base_url=ollama_base_url,
        )

        def on_agent_start(agent: str, message: str) -> None:
            def _update(db: Session) -> None:
                task = db.get(TaskRecord, task_id)
                if task:
                    task.current_agent = agent

            with_db(_update)
            event_bus.publish(task_id, "agent_started", {"agent": agent, "message": message})

        def on_activity(agent: str, action: str, message: str, metadata: dict[str, Any]) -> None:
            def _insert(db: Session) -> dict[str, Any]:
                record = AgentActivityRecord(
                    task_id=task_id,
                    agent_role=agent,
                    action=action,
                    message=message,
                    metadata_json=metadata,
                )
                db.add(record)
                db.flush()
                return {
                    "id": record.id,
                    "agent_role": record.agent_role,
                    "action": record.action,
                    "message": record.message,
                    "metadata_json": record.metadata_json,
                    "created_at": record.created_at.isoformat(),
                }

            payload = with_db(_insert)
            event_bus.publish(task_id, "activity_logged", payload)

        def on_plan_created(title: str, strategy: str, subtasks: list[SubtaskState]) -> None:
            def _save(db: Session) -> list[dict[str, Any]]:
                task = db.get(TaskRecord, task_id)
                if task:
                    task.title = title[:200]
                serialized = []
                for sub in subtasks:
                    rec = SubtaskRecord(
                        task_id=task_id,
                        step_index=sub["step_index"],
                        title=sub["title"],
                        description=sub["description"],
                        assigned_agent=sub["assigned_agent"],
                        status=sub["status"],
                        depends_on=sub["depends_on"],
                        output=sub["output"],
                    )
                    db.add(rec)
                    db.flush()
                    serialized.append(
                        {
                            "id": rec.id,
                            "step_index": rec.step_index,
                            "title": rec.title,
                            "description": rec.description,
                            "assigned_agent": rec.assigned_agent,
                            "status": rec.status,
                            "depends_on": rec.depends_on,
                            "output": rec.output,
                        }
                    )
                return serialized

            serialized_subtasks = with_db(_save)
            event_bus.publish(
                task_id,
                "plan_created",
                {"title": title, "strategy_summary": strategy, "subtasks": serialized_subtasks},
            )

        def on_subtask_updated(subtask: SubtaskState) -> None:
            def _save(db: Session) -> dict[str, Any] | None:
                rec = (
                    db.query(SubtaskRecord)
                    .filter(
                        SubtaskRecord.task_id == task_id,
                        SubtaskRecord.step_index == subtask["step_index"],
                    )
                    .first()
                )
                if not rec:
                    return None
                rec.status = subtask["status"]
                rec.output = subtask["output"]
                if subtask["status"] == "in_progress" and rec.started_at is None:
                    rec.started_at = utc_now()
                if subtask["status"] in ("completed", "failed"):
                    rec.completed_at = utc_now()
                return {
                    "id": rec.id,
                    "step_index": rec.step_index,
                    "title": rec.title,
                    "description": rec.description,
                    "assigned_agent": rec.assigned_agent,
                    "status": rec.status,
                    "depends_on": rec.depends_on,
                    "output": rec.output,
                }

            payload = with_db(_save)
            if payload:
                event_bus.publish(task_id, "subtask_updated", payload)

        def on_subtask_added(subtask: SubtaskState) -> None:
            def _save(db: Session) -> dict[str, Any]:
                rec = SubtaskRecord(
                    task_id=task_id,
                    step_index=subtask["step_index"],
                    title=subtask["title"],
                    description=subtask["description"],
                    assigned_agent=subtask["assigned_agent"],
                    status=subtask["status"],
                    depends_on=subtask["depends_on"],
                    output=subtask["output"],
                )
                db.add(rec)
                db.flush()
                return {
                    "id": rec.id,
                    "step_index": rec.step_index,
                    "title": rec.title,
                    "description": rec.description,
                    "assigned_agent": rec.assigned_agent,
                    "status": rec.status,
                    "depends_on": rec.depends_on,
                    "output": rec.output,
                }

            payload = with_db(_save)
            event_bus.publish(task_id, "subtask_added", payload)

        def on_memory_updated(key: str, author: str, value: Any) -> None:
            def _save(db: Session) -> dict[str, Any]:
                rec = (
                    db.query(SharedMemoryRecord)
                    .filter(
                        SharedMemoryRecord.task_id == task_id,
                        SharedMemoryRecord.memory_key == key,
                    )
                    .first()
                )
                if rec is None:
                    rec = SharedMemoryRecord(
                        task_id=task_id,
                        memory_key=key,
                        author_agent=author,
                        value_json=value,
                    )
                    db.add(rec)
                else:
                    rec.author_agent = author
                    rec.value_json = value
                    rec.updated_at = utc_now()
                db.flush()
                return {
                    "id": rec.id,
                    "memory_key": rec.memory_key,
                    "author_agent": rec.author_agent,
                    "value_json": rec.value_json,
                    "updated_at": rec.updated_at.isoformat(),
                }

            payload = with_db(_save)
            event_bus.publish(task_id, "memory_updated", payload)

        def on_review_completed(score: int, approved: bool, revision_count: int) -> None:
            def _save(db: Session) -> None:
                task = db.get(TaskRecord, task_id)
                if task:
                    task.quality_score = score
                    task.revision_count = revision_count

            with_db(_save)
            event_bus.publish(
                task_id,
                "review_completed",
                {"quality_score": score, "approved": approved, "revision_count": revision_count},
            )

        callbacks = WorkflowCallbacks(
            on_agent_start=on_agent_start,
            on_activity=on_activity,
            on_plan_created=on_plan_created,
            on_subtask_updated=on_subtask_updated,
            on_subtask_added=on_subtask_added,
            on_memory_updated=on_memory_updated,
            on_review_completed=on_review_completed,
            is_cancelled=cancel_flag.is_set,
        )

        compiled_graph = build_agentflow_graph(llm=llm, callbacks=callbacks)
        initial_state: AgentFlowState = {
            "task_id": task_id,
            "user_prompt": prompt,
            "task_title": "",
            "strategy_summary": "",
            "subtasks": [],
            "active_subtask_index": None,
            "next_agent": "researcher",
            "shared_memory": {},
            "revision_count": 0,
            "max_revisions": max_revisions,
            "quality_score": None,
            "final_response": None,
            "cancelled": False,
        }

        final_state = compiled_graph.invoke(initial_state)

        if cancel_flag.is_set() or final_state.get("cancelled"):
            def _mark_cancelled(db: Session) -> None:
                task = db.get(TaskRecord, task_id)
                if task:
                    task.status = "cancelled"
                    task.current_agent = None
                    task.completed_at = utc_now()
                    db.add(
                        AgentActivityRecord(
                            task_id=task_id,
                            agent_role="system",
                            action="task_cancelled",
                            message="Execution was cancelled by the user.",
                            metadata_json={},
                        )
                    )

            with_db(_mark_cancelled)
            event_bus.publish(task_id, "task_finished", {"status": "cancelled"})
            return

        def _mark_completed(db: Session) -> None:
            task = db.get(TaskRecord, task_id)
            if task:
                task.status = "completed"
                task.current_agent = None
                task.final_response = final_state.get("final_response")
                task.quality_score = final_state.get("quality_score")
                task.revision_count = final_state.get("revision_count", 0)
                task.completed_at = utc_now()

        with_db(_mark_completed)
        event_bus.publish(
            task_id,
            "task_finished",
            {
                "status": "completed",
                "quality_score": final_state.get("quality_score"),
                "final_response": final_state.get("final_response"),
            },
        )

    except Exception as exc:
        err_msg = str(exc)

        def _mark_failed(db: Session) -> None:
            task = db.get(TaskRecord, task_id)
            if task:
                task.status = "failed"
                task.current_agent = None
                task.error_message = err_msg
                task.completed_at = utc_now()
                db.add(
                    AgentActivityRecord(
                        task_id=task_id,
                        agent_role="system",
                        action="task_failed",
                        message=f"Execution failed: {err_msg}",
                        metadata_json={"error": err_msg},
                    )
                )

        with_db(_mark_failed)
        event_bus.publish(task_id, "task_finished", {"status": "failed", "error": err_msg})
    finally:
        execution_registry.cleanup(task_id)


async def launch_task_background(
    task_id: str,
    api_key: str | None = None,
    ollama_base_url: str | None = None,
) -> None:
    """Schedule LangGraph execution on FastAPI's worker thread pool."""

    async def _runner() -> None:
        await asyncio.to_thread(
            run_task_synchronously,
            task_id,
            SessionLocal,
            api_key,
            ollama_base_url,
        )

    job = asyncio.create_task(_runner())
    execution_registry.attach_job(task_id, job)
