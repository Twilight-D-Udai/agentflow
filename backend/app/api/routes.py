"""REST and Server-Sent Events (SSE) API endpoints for AgentFlow."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, or_, text
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.db.models import TaskRecord
from app.db.session import get_db
from app.llm.factory import discover_ollama_models
from app.schemas import (
    ProviderInfo,
    ProvidersResponse,
    TaskCreateRequest,
    TaskDetailResponse,
    TaskSummaryResponse,
)
from app.services.event_bus import event_bus
from app.services.orchestrator import (
    create_task_record,
    execution_registry,
    launch_task_background,
)

router = APIRouter(prefix="/api", tags=["agentflow"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    """Verify API and database connectivity."""
    db.execute(text("SELECT 1"))
    settings = get_settings()
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "database": "sqlite" if settings.database_url.startswith("sqlite") else "postgresql",
    }


@router.get("/providers", response_model=ProvidersResponse)
def list_providers() -> ProvidersResponse:
    """Return available LLM providers (Anthropic Claude, Ollama, Demo Simulator)."""
    settings = get_settings()
    ollama_online, ollama_models = discover_ollama_models(settings.ollama_base_url)

    providers = [
        ProviderInfo(
            id="demo",
            name="AgentFlow Demo Simulator",
            configured=True,
            default_model="agentflow-demo-simulator-v1",
            available_models=["agentflow-demo-simulator-v1"],
            notes="Built-in deterministic multi-agent simulator. Runs immediately with zero API keys.",
        ),
        ProviderInfo(
            id="anthropic",
            name="Anthropic Claude",
            configured=bool(settings.anthropic_api_key.strip()),
            default_model=settings.anthropic_model,
            available_models=[
                "claude-sonnet-4-20250514",
                "claude-3-7-sonnet-latest",
                "claude-3-5-haiku-latest",
            ],
            notes="Requires ANTHROPIC_API_KEY in .env or provided per request in the UI.",
        ),
        ProviderInfo(
            id="ollama",
            name="Ollama (Local LLMs)",
            configured=ollama_online,
            default_model=ollama_models[0] if ollama_models else settings.ollama_model,
            available_models=ollama_models or [settings.ollama_model, "qwen2.5", "mistral"],
            notes=(
                f"Connected to {settings.ollama_base_url} ({len(ollama_models)} model(s) found)."
                if ollama_online
                else f"Ollama not detected at {settings.ollama_base_url}. Start Ollama locally to use local models."
            ),
        ),
    ]
    return ProvidersResponse(default_provider=settings.default_llm_provider, providers=providers)


@router.post("/tasks", response_model=TaskDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreateRequest,
    db: Session = Depends(get_db),
) -> TaskRecord:
    """Submit a new complex task and start multi-agent LangGraph execution."""
    if (payload.provider or get_settings().default_llm_provider) == "anthropic":
        effective_key = (payload.api_key or get_settings().anthropic_api_key).strip()
        if not effective_key:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Anthropic provider requires ANTHROPIC_API_KEY in .env or api_key in the request.",
            )

    task = create_task_record(
        db=db,
        prompt=payload.prompt,
        title=payload.title,
        provider=payload.provider,
        model=payload.model,
        max_revisions=payload.max_revisions,
    )
    await launch_task_background(
        task_id=task.id,
        api_key=payload.api_key,
        ollama_base_url=payload.ollama_base_url,
    )
    return task


@router.get("/tasks", response_model=list[TaskSummaryResponse])
def list_tasks(
    search: str | None = Query(default=None, max_length=120),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[TaskRecord]:
    """List past and active task executions ordered newest first."""
    query = db.query(TaskRecord)
    if status_filter and status_filter != "all":
        query = query.filter(TaskRecord.status == status_filter)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(TaskRecord.title.ilike(pattern), TaskRecord.prompt.ilike(pattern))
        )
    return query.order_by(desc(TaskRecord.created_at)).limit(limit).all()


@router.get("/tasks/{task_id}", response_model=TaskDetailResponse)
def get_task(task_id: str, db: Session = Depends(get_db)) -> TaskRecord:
    """Return full task details, subtasks, shared memory, and agent activities."""
    task = (
        db.query(TaskRecord)
        .options(
            selectinload(TaskRecord.subtasks),
            selectinload(TaskRecord.activities),
            selectinload(TaskRecord.memories),
        )
        .filter(TaskRecord.id == task_id)
        .first()
    )
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


@router.post("/tasks/{task_id}/cancel")
def cancel_task(task_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    """Request cooperative cancellation of a running or queued task."""
    task = db.get(TaskRecord, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    if task.status in ("completed", "failed", "cancelled"):
        return {"status": task.status, "message": f"Task is already {task.status}."}

    requested = execution_registry.request_cancel(task_id)
    if not requested and task.status == "queued":
        task.status = "cancelled"
        db.commit()
    return {"status": "cancelling", "message": "Cancellation signal sent."}


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: str, db: Session = Depends(get_db)) -> None:
    """Delete a task and its execution history."""
    task = db.get(TaskRecord, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    if task.status == "running":
        execution_registry.request_cancel(task_id)
    db.delete(task)
    db.commit()


@router.get("/tasks/{task_id}/events")
async def stream_task_events(task_id: str, db: Session = Depends(get_db)) -> StreamingResponse:
    """Server-Sent Events endpoint streaming real-time agent updates for a task."""
    task = db.get(TaskRecord, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    async def event_generator():
        queue = event_bus.subscribe(task_id)
        try:
            initial_payload = json.dumps({"status": task.status, "current_agent": task.current_agent})
            yield f"event: snapshot\ndata: {initial_payload}\n\n"

            if task.status in ("completed", "failed", "cancelled"):
                done_payload = json.dumps({"status": task.status})
                yield f"event: task_finished\ndata: {done_payload}\n\n"
                return

            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    event_type = event["type"]
                    data_json = json.dumps(event["data"])
                    yield f"event: {event_type}\ndata: {data_json}\n\n"
                    if event_type == "task_finished":
                        break
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            event_bus.unsubscribe(task_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
