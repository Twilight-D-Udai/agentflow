"""End-to-end tests for AgentFlow LangGraph workflow, persistence, and FastAPI routes."""

from __future__ import annotations

from pathlib import Path
import sys

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import Base, create_db_engine, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.orchestrator import create_task_record, run_task_synchronously  # noqa: E402


def _make_test_client(tmp_path: Path):
    db_file = tmp_path / "test_agentflow.db"
    test_engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app), TestingSessionLocal


def test_health_and_providers(tmp_path: Path) -> None:
    client, _ = _make_test_client(tmp_path)

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["database"] == "sqlite"

    providers = client.get("/api/providers")
    assert providers.status_code == 200
    payload = providers.json()
    provider_ids = {p["id"] for p in payload["providers"]}
    assert {"demo", "anthropic", "ollama"}.issubset(provider_ids)


def test_full_multi_agent_workflow_and_history(tmp_path: Path) -> None:
    client, SessionLocal = _make_test_client(tmp_path)

    with SessionLocal() as db:
        task = create_task_record(
            db=db,
            prompt="Design a scalable CI/CD pipeline for microservices with automated rollback.",
            title=None,
            provider="demo",
            model=None,
            max_revisions=2,
        )
        task_id = task.id

    run_task_synchronously(task_id=task_id, session_factory=SessionLocal)

    detail_resp = client.get(f"/api/tasks/{task_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()

    assert detail["status"] == "completed"
    assert detail["quality_score"] == 93
    assert detail["revision_count"] == 1
    assert detail["final_response"] is not None
    assert "Executive Summary" in detail["final_response"]

    # 3 initial subtasks + 1 reviewer-triggered revision subtask = 4 subtasks
    assert len(detail["subtasks"]) == 4
    assert all(sub["status"] == "completed" for sub in detail["subtasks"])

    # Shared memory contains plan, strategy_summary, research_findings, analysis_insights, review_feedback
    memory_keys = {m["memory_key"] for m in detail["memories"]}
    assert {
        "plan",
        "strategy_summary",
        "research_findings",
        "analysis_insights",
        "review_feedback",
    }.issubset(memory_keys)

    # Activity log captures all agent roles
    roles_seen = {act["agent_role"] for act in detail["activities"]}
    assert {"planner", "researcher", "analyst", "reviewer", "synthesizer"}.issubset(roles_seen)

    # History endpoint lists and searches the task
    history_resp = client.get("/api/tasks", params={"search": "CI/CD"})
    assert history_resp.status_code == 200
    assert len(history_resp.json()) == 1

    # Delete task removes it from execution history
    del_resp = client.delete(f"/api/tasks/{task_id}")
    assert del_resp.status_code == 204
    assert client.get(f"/api/tasks/{task_id}").status_code == 404


def test_anthropic_without_key_returns_400(tmp_path: Path) -> None:
    client, _ = _make_test_client(tmp_path)
    resp = client.post(
        "/api/tasks",
        json={
            "prompt": "Analyze cloud cost optimization strategies.",
            "provider": "anthropic",
        },
    )
    assert resp.status_code == 400
    assert "ANTHROPIC_API_KEY" in resp.json()["detail"]


def test_sse_stream_for_completed_task_and_cancel_idempotency(tmp_path: Path) -> None:
    client, SessionLocal = _make_test_client(tmp_path)

    with SessionLocal() as db:
        task = create_task_record(
            db=db,
            prompt="Compare SQLite WAL mode vs PostgreSQL for single-node deployments.",
            title="DB Comparison",
            provider="demo",
            model=None,
            max_revisions=1,
        )
        task_id = task.id

    run_task_synchronously(task_id=task_id, session_factory=SessionLocal)

    with client.stream("GET", f"/api/tasks/{task_id}/events") as sse_resp:
        assert sse_resp.status_code == 200
        body = "".join(sse_resp.iter_text())
        assert "event: snapshot" in body
        assert "event: task_finished" in body

    cancel_resp = client.post(f"/api/tasks/{task_id}/cancel")
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "completed"


def test_llm_factory_extract_json_and_providers() -> None:
    from app.llm.factory import _extract_json_block, build_llm_client

    raw = 'Here is the plan:\n```json\n{"key": "value", "count": 2}\n```\nDone.'
    assert _extract_json_block(raw) == '{"key": "value", "count": 2}'

    demo_client = build_llm_client(provider="demo")
    assert demo_client.provider == "demo"
    assert demo_client.chat_model is None

    ollama_client = build_llm_client(provider="ollama", model="llama3.2")
    assert ollama_client.provider == "ollama"
    assert ollama_client.model_name == "llama3.2"
    assert ollama_client.chat_model is not None


def test_normalize_database_url() -> None:
    from app.db.session import normalize_database_url

    assert normalize_database_url("postgres://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("postgresql://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("sqlite:///./agentflow.db") == "sqlite:///./agentflow.db"


def test_code_builder_agent_generates_code_artifacts(tmp_path: Path) -> None:
    client, SessionLocal = _make_test_client(tmp_path)

    with SessionLocal() as db:
        task = create_task_record(
            db=db,
            prompt="Build a Python trading analyzer that predicts trend outcomes.",
            title=None,
            provider="demo",
            model=None,
            max_revisions=1,
        )
        task_id = task.id

    run_task_synchronously(task_id=task_id, session_factory=SessionLocal)

    detail = client.get(f"/api/tasks/{task_id}").json()
    assert detail["status"] == "completed"
    assigned_agents = {sub["assigned_agent"] for sub in detail["subtasks"]}
    assert "builder" in assigned_agents

    memory_map = {m["memory_key"]: m["value_json"] for m in detail["memories"]}
    assert "code_artifacts" in memory_map
    bundles = memory_map["code_artifacts"]
    assert len(bundles) >= 1
    assert bundles[0]["files"][0]["filename"] == "trading_analyzer.py"
    assert "def analyze_series" in bundles[0]["files"][0]["code"]
    assert "```python" in detail["final_response"]
