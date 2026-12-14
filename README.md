# AgentFlow — Multi-Agent AI Task Automation System

**AgentFlow** is a full-stack multi-agent AI orchestration platform built with **LangGraph**, **FastAPI**, **SQLAlchemy** (SQLite / PostgreSQL), and **React + TypeScript**. Instead of relying on a single prompt to an LLM, AgentFlow routes complex tasks through a coordinated team of specialized AI agents that plan, research, analyze, write runnable code, review quality, and store full execution history.

---

## What AgentFlow Actually Does (And Why It Helps)

| Single-Prompt AI | AgentFlow Multi-Agent Pipeline |
|---|---|
| One model guesses an answer in a single pass | **Planner** decomposes the goal into dependent subtasks |
| Easy to miss edge cases or skip research | **Researcher** & **Analyst** collaborate through **Shared Memory** |
| Hard to tell why an answer was produced | Full transparency: live **Subtasks**, **Shared Memory**, and **Activity Log** |
| High-level advice only | **Builder Agent** generates runnable code files with Copy & Download |
| No automatic quality verification | **Reviewer Agent** scores outputs (`0–100`) and triggers revision passes |

### Practical Use Cases
- **Technical & Architecture Planning:** Break down system designs into requirements research, risk/trade-off analysis, and phased roadmaps.
- **Code & Automation Prototyping:** Generate starter Python/TypeScript scripts via the **Builder Agent** and download them directly from the **Code Builder** tab.
- **Decision Support & Research Audits:** Compare tools or strategies with traceable findings saved in **Execution History**.

---

## Multi-Agent Workflow Architecture

```
User Prompt ─▶ Planner Agent ─▶ Coordinator (Dependency Router)
                                      │
        ┌─────────────────────────────┼─────────────────────────────┐
        ▼                             ▼                             ▼
 Researcher Agent              Analyst Agent                 Builder Agent
 (Facts & Context)          (Insights & Risks)            (Runnable Code Files)
        │                             │                             │
        └──────────────────▶   Shared Memory   ◀────────────────────┘
                                      │
                                      ▼
                               Reviewer Agent ──(Score < 80 & revisions left)──▶ Coordinator
                                      │
                                  (Approved)
                                      ▼
                                 Synthesizer ─▶ Final Structured Response
```

### Specialized Roles
1. **Planner Agent** (`backend/app/agents/prompts.py`): Decomposes instructions into 2–5 subtasks with step dependencies (`depends_on`) and delegates each step.
2. **Researcher Agent**: Gathers constraints, facts, and domain context into `shared_memory["research_findings"]`.
3. **Analyst Agent**: Synthesizes patterns, trade-offs, risks, and recommendations into `shared_memory["analysis_insights"]`.
4. **Builder Agent (Code Builder)**: Writes runnable source code files (`filename`, `language`, `purpose`, `code`, `run_instructions`) into `shared_memory["code_artifacts"]`.
5. **Reviewer Agent**: Evaluates completeness and accuracy (`0–100`), scheduling targeted revision subtasks up to `max_revisions` when gaps remain.
6. **Synthesizer**: Compiles all validated outputs into a structured Markdown report.

---

## Technology Stack

- **Orchestration:** Python, LangGraph (`StateGraph`), LangChain Core
- **LLM Providers:**
  - **Anthropic Claude** (`langchain-anthropic`) — cloud reasoning via `ANTHROPIC_API_KEY`
  - **Ollama** (`langchain-ollama`) — 100% offline local models with live `/api/tags` discovery
  - **Demo Simulator** — built-in deterministic mode for zero-config testing
- **Backend API & Streaming:** FastAPI, Uvicorn, Pydantic v2, Server-Sent Events (SSE)
- **Database:** SQLAlchemy 2 (`sqlite:///./agentflow.db` by default; PostgreSQL via `DATABASE_URL` + `psycopg`)
- **Frontend:** React 18, TypeScript, Vite, Lucide Icons

---

## Project Structure

```text
Agent Flow/
├── Dockerfile                  # Multi-stage Node + Python production container
├── render.yaml                 # Render Blueprint for cloud deployment
├── .env.example                # Environment configuration template
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py             # FastAPI app, CORS, static SPA serving
│   │   ├── config.py           # Pydantic settings loaded from .env
│   │   ├── schemas.py          # API & structured agent Pydantic contracts
│   │   ├── agents/
│   │   │   ├── state.py        # LangGraph AgentFlowState & SubtaskState
│   │   │   ├── prompts.py      # Role-specific system prompts
│   │   │   ├── callbacks.py    # Persistence/SSE hooks & dependency resolver
│   │   │   ├── graph.py        # Compiled LangGraph StateGraph
│   │   │   └── demo_content.py # Zero-config demo simulator outputs
│   │   ├── api/
│   │   │   └── routes.py       # REST & SSE endpoints
│   │   ├── db/
│   │   │   ├── session.py      # SQLite / PostgreSQL engine & URL normalizer
│   │   │   └── models.py       # Task, Subtask, Activity & SharedMemory tables
│   │   ├── llm/
│   │   │   └── factory.py      # Anthropic, Ollama & Demo LLM client factory
│   │   └── services/
│   │       ├── event_bus.py    # Thread-safe SSE pub/sub queue manager
│   │       └── orchestrator.py # Background execution & cooperative cancel
│   └── tests/
│       └── test_agentflow.py   # End-to-end workflow, SSE & API pytest suite
└── frontend/
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx             # Main workspace, task composer & live sync
        ├── api.ts              # Fetch client & EventSource SSE helper
        ├── types.ts            # TypeScript API & artifact types
        ├── styles.css          # Dashboard UI styling
        └── components/
            ├── PipelineBoard.tsx       # Live 6-stage multi-agent visualizer
            ├── TaskHistorySidebar.tsx  # Searchable execution history
            ├── TaskInspector.tsx       # Tabbed inspector view
            └── CodeArtifactsPanel.tsx  # Code Builder viewer (Copy / Download)
```

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Health check and active database type |
| `GET` | `/api/providers` | List Demo, Anthropic, and live Ollama models |
| `POST` | `/api/tasks` | Submit a task and start background LangGraph run |
| `GET` | `/api/tasks` | Search and filter execution history |
| `GET` | `/api/tasks/{task_id}` | Full task details, subtasks, shared memory, and logs |
| `GET` | `/api/tasks/{task_id}/events` | Real-time Server-Sent Events (SSE) stream |
| `POST` | `/api/tasks/{task_id}/cancel` | Cooperatively cancel a running task |
| `DELETE` | `/api/tasks/{task_id}` | Delete a task from execution history |

---

## Quick Start (Local)

### 1. Backend Setup
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

> Copy `.env.example` to `.env` in the project root to set `ANTHROPIC_API_KEY`, `OLLAMA_BASE_URL`, or a PostgreSQL `DATABASE_URL`.

### 2. Frontend Setup
Requires Node.js 18+:
```powershell
cd frontend
npm install
npm run dev
```
- Development UI: `http://localhost:5173` (proxies `/api/*` to port `8000`)
- Production build: run `npm run build` in `frontend/` and FastAPI serves `frontend/dist` directly on `http://127.0.0.1:8000`.

### 3. Using Offline Local Models with Ollama
```powershell
ollama pull llama3.2
```
Select **Ollama (Local LLMs)** in the UI and set Model to `llama3.2`.

### 4. Run Tests
```powershell
backend\.venv\Scripts\pytest.exe backend\tests -v
```

---

## Deploy Online (Render)

AgentFlow includes [Dockerfile](Dockerfile) and [render.yaml](render.yaml) for one-click cloud hosting on [Render](https://render.com):

1. Push this repository to GitHub.
2. In Render, click **New + → Blueprint** and select your repository.
3. Render builds the React frontend and FastAPI backend inside Docker and exposes a live HTTPS URL.
4. *(Optional)* In Render **Environment**:
   - Set `ANTHROPIC_API_KEY` for cloud LLM reasoning via Claude (or enter your key in the UI, or use **Demo Simulator**).
   - Set `DATABASE_URL` (Render PostgreSQL, Neon, or Supabase) to persist execution history across redeploys. *(Local Ollama is only available when running locally.)*
