# AgentFlow — Multi-Agent AI Task Automation System

AgentFlow orchestrates specialized AI agents (**Planner**, **Researcher**, **Analyst**, **Reviewer**, and **Synthesizer**) over a shared state graph using **LangGraph**, **FastAPI**, **SQLAlchemy** (SQLite by default, PostgreSQL via `DATABASE_URL`), and **React + TypeScript**.

## Architecture

```
User Prompt ─▶ Planner Agent ─▶ Coordinator
                                  │
          ┌───────────────────────┼───────────────────────┐
          ▼                       ▼                       ▼
   Researcher Agent         Analyst Agent          Reviewer Agent
          │                       │                       │
          └──────────▶ Shared Memory ◀──────────┘         │
                                  ▲                       │
                                  └── Revision Loop ──────┘ (if score < threshold)
                                                          │
                                                          ▼ (approved)
                                                     Synthesizer ─▶ Final Response
```

### Key Features Implemented
- **Multi-Agent Collaboration (`backend/app/agents/graph.py`)**: LangGraph `StateGraph` coordinating Planner, Researcher, Analyst, Reviewer, and Synthesizer nodes.
- **Intelligent Task Planning & Delegation**: Planner decomposes prompts into structured subtasks with dependencies and routes each step to `researcher` or `analyst`.
- **Shared Memory (`shared_memories` table)**: Persisted key-value context (`plan`, `strategy_summary`, `research_findings`, `analysis_insights`, `review_feedback`) shared across agents and inspectable in the UI.
- **Result Evaluation & Revision Loop**: Reviewer Agent scores completeness/accuracy (0–100) and automatically schedules targeted revision subtasks up to `max_revisions`.
- **LLM Providers (`backend/app/llm/factory.py`)**:
  - **Anthropic Claude** (`langchain-anthropic`)
  - **Ollama** (`langchain-ollama` for local models with automatic model discovery)
  - **Demo Simulator** (zero-config mode to test the full multi-agent pipeline immediately)
- **Workflow Automation & Execution History**: SQLite (default) or PostgreSQL persistence (`tasks`, `subtasks`, `agent_activities`, `shared_memories`) plus real-time Server-Sent Events (`/api/tasks/{id}/events`).

## Quick Start

### 1. Backend (FastAPI + LangGraph)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

> Copy `.env.example` to `.env` in the project root to configure `ANTHROPIC_API_KEY`, `OLLAMA_BASE_URL`, or a PostgreSQL `DATABASE_URL`.

### 2. Run Backend Tests

```powershell
cd backend
pytest -v
```

### 3. Frontend (React + Vite)

Requires Node.js 18+:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` (Vite proxies `/api/*` to `http://127.0.0.1:8000`). For production, run `npm run build` in `frontend/` and FastAPI will serve `frontend/dist` directly on `http://127.0.0.1:8000`.

## Deploy Online (Render)

AgentFlow includes a multi-stage `Dockerfile` and `render.yaml` Blueprint for free cloud hosting on [Render](https://render.com):

1. Push this repository to GitHub.
2. In Render, click **New + → Blueprint** (or **Web Service**) and select your GitHub repository.
3. Render builds the React frontend and FastAPI backend automatically from `Dockerfile` and starts the live app.
4. *(Optional)* In Render **Environment**:
   - Add `ANTHROPIC_API_KEY` if you want real cloud LLM runs via Anthropic Claude (users can also enter a key in the UI, or use **Demo Simulator** with zero keys).
   - Add `DATABASE_URL` (e.g., from Render PostgreSQL, Neon, or Supabase) for persistent cloud storage across deploys.
   - Note: Local **Ollama** (`localhost:11434`) only works when running AgentFlow locally on your machine.
