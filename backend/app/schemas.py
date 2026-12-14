"""Pydantic schemas for API payloads and structured multi-agent outputs."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

AgentRole = Literal["planner", "researcher", "analyst", "builder", "reviewer", "synthesizer", "system"]
TaskStatus = Literal["queued", "running", "completed", "failed", "cancelled"]
ProviderName = Literal["anthropic", "ollama", "demo"]


# --- Structured Agent Output Contracts ---


class PlannedSubtaskSpec(BaseModel):
    """Single subtask produced by the Planner Agent."""

    step_index: int = Field(ge=1)
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5)
    assigned_agent: Literal["researcher", "analyst", "builder"]
    depends_on: list[int] = Field(default_factory=list)


class PlannerOutput(BaseModel):
    """Structured plan emitted by the Planner Agent."""

    task_title: str = Field(min_length=3, max_length=200)
    strategy_summary: str
    subtasks: list[PlannedSubtaskSpec] = Field(min_length=2, max_length=6)


class ResearchOutput(BaseModel):
    """Structured findings emitted by the Researcher Agent."""

    summary: str
    key_facts: list[str] = Field(min_length=2)
    evidence_and_context: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)


class AnalysisOutput(BaseModel):
    """Structured synthesis emitted by the Analyst Agent."""

    executive_insights: list[str] = Field(min_length=2)
    tradeoffs_and_risks: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(min_length=1)
    structured_summary: str


class CodeArtifact(BaseModel):
    """Single runnable code file produced by the Builder Agent."""

    filename: str = Field(min_length=1, max_length=120)
    language: str = Field(default="python", max_length=32)
    purpose: str
    code: str = Field(min_length=10)
    run_instructions: str = ""


class BuilderOutput(BaseModel):
    """Structured code deliverables emitted by the Builder Agent."""

    summary: str
    files: list[CodeArtifact] = Field(min_length=1, max_length=4)
    setup_commands: list[str] = Field(default_factory=list)
    verification_notes: list[str] = Field(default_factory=list)


class ReviewOutput(BaseModel):
    """Quality evaluation emitted by the Reviewer Agent."""

    approved: bool
    quality_score: int = Field(ge=0, le=100)
    strengths: list[str] = Field(default_factory=list)
    gaps_or_errors: list[str] = Field(default_factory=list)
    revision_instructions: str = ""
    revision_agent: Literal["researcher", "analyst", "builder"] = "analyst"


# --- API Request / Response Schemas ---


class TaskCreateRequest(BaseModel):
    """Payload to submit a new task to AgentFlow."""

    prompt: str = Field(min_length=5, max_length=8000)
    title: str | None = Field(default=None, max_length=200)
    provider: ProviderName | None = None
    model: str | None = Field(default=None, max_length=120)
    max_revisions: int | None = Field(default=None, ge=0, le=5)
    api_key: str | None = Field(
        default=None,
        description="Optional per-request Anthropic API key override (used in memory only).",
    )
    ollama_base_url: str | None = Field(
        default=None,
        description="Optional per-request Ollama server URL override.",
    )


class SubtaskResponse(BaseModel):
    """Serialized subtask item."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    step_index: int
    title: str
    description: str
    assigned_agent: str
    status: str
    depends_on: list[Any]
    output: str | None
    started_at: datetime | None
    completed_at: datetime | None


class AgentActivityResponse(BaseModel):
    """Serialized agent activity log item."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    agent_role: str
    action: str
    message: str
    metadata_json: dict[str, Any]
    created_at: datetime


class SharedMemoryResponse(BaseModel):
    """Serialized shared memory entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    memory_key: str
    author_agent: str
    value_json: Any
    updated_at: datetime


class TaskSummaryResponse(BaseModel):
    """Compact task representation for execution history lists."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    prompt: str
    status: str
    provider: str
    model: str
    current_agent: str | None
    max_revisions: int
    revision_count: int
    quality_score: int | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class TaskDetailResponse(TaskSummaryResponse):
    """Full task payload including subtasks, shared memory, and activity history."""

    final_response: str | None
    error_message: str | None
    subtasks: list[SubtaskResponse] = Field(default_factory=list)
    activities: list[AgentActivityResponse] = Field(default_factory=list)
    memories: list[SharedMemoryResponse] = Field(default_factory=list)


class ProviderInfo(BaseModel):
    """Describes an LLM provider and its availability."""

    id: ProviderName
    name: str
    configured: bool
    default_model: str
    available_models: list[str] = Field(default_factory=list)
    notes: str


class ProvidersResponse(BaseModel):
    """Response for GET /api/providers."""

    default_provider: ProviderName
    providers: list[ProviderInfo]
