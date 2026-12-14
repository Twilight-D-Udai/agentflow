"""ORM models for tasks, subtasks, shared memory, and agent execution logs."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    """Return a string UUID4 identifier."""
    return str(uuid.uuid4())


class TaskRecord(Base):
    """Top-level user task and its aggregated execution status."""

    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued", index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="demo")
    model: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    current_agent: Mapped[str | None] = mapped_column(String(32), nullable=True)
    max_revisions: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    revision_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quality_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    final_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    subtasks: Mapped[list["SubtaskRecord"]] = relationship(
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="SubtaskRecord.step_index",
    )
    activities: Mapped[list["AgentActivityRecord"]] = relationship(
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="AgentActivityRecord.id",
    )
    memories: Mapped[list["SharedMemoryRecord"]] = relationship(
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="SharedMemoryRecord.updated_at",
    )


class SubtaskRecord(Base):
    """Decomposed subtask assigned by the Planner Agent."""

    __tablename__ = "subtasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_index: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    assigned_agent: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    depends_on: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    output: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    task: Mapped[TaskRecord] = relationship(back_populates="subtasks")


class AgentActivityRecord(Base):
    """Chronological execution log emitted by specialized agents."""

    __tablename__ = "agent_activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agent_role: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    task: Mapped[TaskRecord] = relationship(back_populates="activities")


class SharedMemoryRecord(Base):
    """Persisted shared memory entries exchanged across collaborating agents."""

    __tablename__ = "shared_memories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    memory_key: Mapped[str] = mapped_column(String(120), nullable=False)
    author_agent: Mapped[str] = mapped_column(String(32), nullable=False)
    value_json: Mapped[dict | list | str] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    task: Mapped[TaskRecord] = relationship(back_populates="memories")
