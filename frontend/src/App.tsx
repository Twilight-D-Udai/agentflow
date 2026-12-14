import { useCallback, useEffect, useRef, useState } from "react";
import { Play, Sparkles } from "lucide-react";
import {
  cancelTask,
  createTask,
  deleteTask,
  fetchProviders,
  fetchTaskDetail,
  fetchTasks,
  subscribeTaskEvents,
} from "./api";
import { PipelineBoard } from "./components/PipelineBoard";
import { TaskHistorySidebar } from "./components/TaskHistorySidebar";
import { TaskInspector } from "./components/TaskInspector";
import type { ProviderId, ProviderInfo, TaskDetail, TaskSummary } from "./types";

const EXAMPLE_PROMPTS = [
  "Design a fault-tolerant event-driven architecture for processing 10,000 webhook events/sec.",
  "Create a launch readiness checklist and risk mitigation plan for a SaaS multi-tenant migration.",
  "Evaluate adopting local Ollama LLMs vs. Anthropic Claude for an internal customer-support triage workflow.",
];

export default function App() {
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [provider, setProvider] = useState<ProviderId>("demo");
  const [model, setModel] = useState<string>("");
  const [apiKey, setApiKey] = useState<string>("");
  const [ollamaBaseUrl, setOllamaBaseUrl] = useState<string>("http://localhost:11434");
  const [maxRevisions, setMaxRevisions] = useState<number>(2);

  const [prompt, setPrompt] = useState<string>("");
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [tasks, setTasks] = useState<TaskSummary[]>([]);
  const [search, setSearch] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [selectedTask, setSelectedTask] = useState<TaskDetail | null>(null);

  const cleanupStreamRef = useRef<(() => void) | null>(null);

  const refreshTasks = useCallback(async () => {
    try {
      const list = await fetchTasks(search, statusFilter);
      setTasks(list);
    } catch {
      // handled gracefully in UI if backend offline
    }
  }, [search, statusFilter]);

  useEffect(() => {
    fetchProviders()
      .then((res) => {
        setProviders(res.providers);
        setProvider(res.default_provider);
        const def = res.providers.find((p) => p.id === res.default_provider);
        if (def) setModel(def.default_model);
      })
      .catch(() => {
        setErrorMsg("Unable to reach AgentFlow backend API at /api/providers.");
      });
  }, []);

  useEffect(() => {
    refreshTasks();
  }, [refreshTasks]);

  const loadTaskAndStream = useCallback(
    async (taskId: string) => {
      cleanupStreamRef.current?.();
      cleanupStreamRef.current = null;

      try {
        const detail = await fetchTaskDetail(taskId);
        setSelectedTask(detail);

        if (detail.status === "queued" || detail.status === "running") {
          cleanupStreamRef.current = subscribeTaskEvents(taskId, {
            onEvent: (eventType) => {
              // Sync authoritative state from backend on milestone events
              fetchTaskDetail(taskId)
                .then((fresh) => setSelectedTask(fresh))
                .catch(() => undefined);
              if (eventType === "task_finished") {
                refreshTasks();
              }
            },
          });
        }
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : "Failed to load task details");
      }
    },
    [refreshTasks]
  );

  useEffect(() => {
    return () => {
      cleanupStreamRef.current?.();
    };
  }, []);

  const handleProviderChange = (nextProvider: ProviderId) => {
    setProvider(nextProvider);
    const info = providers.find((p) => p.id === nextProvider);
    if (info) setModel(info.default_model);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt.trim()) return;
    setErrorMsg(null);
    setSubmitting(true);

    try {
      const created = await createTask({
        prompt: prompt.trim(),
        provider,
        model: model.trim() || undefined,
        max_revisions: maxRevisions,
        api_key: provider === "anthropic" && apiKey.trim() ? apiKey.trim() : undefined,
        ollama_base_url:
          provider === "ollama" && ollamaBaseUrl.trim() ? ollamaBaseUrl.trim() : undefined,
      });
      await refreshTasks();
      await loadTaskAndStream(created.id);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to submit task");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancel = async (taskId: string) => {
    try {
      await cancelTask(taskId);
      await loadTaskAndStream(taskId);
      await refreshTasks();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to cancel task");
    }
  };

  const handleDelete = async (taskId: string) => {
    try {
      await deleteTask(taskId);
      if (selectedTask?.id === taskId) {
        cleanupStreamRef.current?.();
        setSelectedTask(null);
      }
      await refreshTasks();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to delete task");
    }
  };

  const activeProviderInfo = providers.find((p) => p.id === provider);

  return (
    <div className="app-shell">
      <TaskHistorySidebar
        tasks={tasks}
        selectedTaskId={selectedTask?.id ?? null}
        search={search}
        statusFilter={statusFilter}
        onSearchChange={setSearch}
        onStatusFilterChange={setStatusFilter}
        onSelectTask={loadTaskAndStream}
        onDeleteTask={handleDelete}
        onNewTask={() => {
          cleanupStreamRef.current?.();
          setSelectedTask(null);
          setErrorMsg(null);
        }}
      />

      <main className="main-content">
        <form className="card" onSubmit={handleSubmit}>
          <div className="composer-header">
            <h2>
              <Sparkles size={17} style={{ verticalAlign: "text-bottom", marginRight: 7 }} />
              Submit Complex Task to Multi-Agent Team
            </h2>
            {activeProviderInfo && (
              <span style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
                {activeProviderInfo.notes}
              </span>
            )}
          </div>

          <textarea
            className="textarea"
            placeholder="Describe a complex task... Planner Agent will decompose it and coordinate Researcher, Analyst, and Reviewer agents."
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            required
          />

          <div className="preset-row">
            {EXAMPLE_PROMPTS.map((example) => (
              <button
                key={example}
                type="button"
                className="preset-chip"
                onClick={() => setPrompt(example)}
              >
                {example.slice(0, 56)}...
              </button>
            ))}
          </div>

          <div className="composer-controls">
            <div>
              <label className="field-label">LLM Provider</label>
              <select
                className="select"
                value={provider}
                onChange={(e) => handleProviderChange(e.target.value as ProviderId)}
              >
                {providers.length > 0 ? (
                  providers.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))
                ) : (
                  <>
                    <option value="demo">AgentFlow Demo Simulator</option>
                    <option value="anthropic">Anthropic Claude</option>
                    <option value="ollama">Ollama (Local LLMs)</option>
                  </>
                )}
              </select>
            </div>

            <div>
              <label className="field-label">Model</label>
              <input
                className="input"
                list="provider-models"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                placeholder="Model name"
              />
              <datalist id="provider-models">
                {(activeProviderInfo?.available_models ?? []).map((m) => (
                  <option key={m} value={m} />
                ))}
              </datalist>
            </div>

            {provider === "anthropic" && (
              <div>
                <label className="field-label">Anthropic API Key (optional if in .env)</label>
                <input
                  type="password"
                  className="input"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="sk-ant-..."
                />
              </div>
            )}

            {provider === "ollama" && (
              <div>
                <label className="field-label">Ollama Base URL</label>
                <input
                  className="input"
                  value={ollamaBaseUrl}
                  onChange={(e) => setOllamaBaseUrl(e.target.value)}
                  placeholder="http://localhost:11434"
                />
              </div>
            )}

            <div>
              <label className="field-label">Max Reviewer Revisions</label>
              <select
                className="select"
                value={maxRevisions}
                onChange={(e) => setMaxRevisions(Number(e.target.value))}
              >
                <option value={0}>0 (Single pass)</option>
                <option value={1}>1 revision</option>
                <option value={2}>2 revisions</option>
                <option value={3}>3 revisions</option>
              </select>
            </div>

            <button type="submit" className="btn btn-primary" disabled={submitting || !prompt.trim()}>
              <Play size={15} />
              {submitting ? "Launching Agents..." : "Run AgentFlow"}
            </button>
          </div>
        </form>

        {errorMsg && <div className="error-banner">{errorMsg}</div>}

        {selectedTask ? (
          <>
            <PipelineBoard task={selectedTask} />
            <TaskInspector task={selectedTask} onCancel={handleCancel} />
          </>
        ) : (
          <div className="card" style={{ color: "var(--text-muted)", fontSize: "0.9rem" }}>
            Submit a new task above or pick a previous run from <strong>Execution History</strong>{" "}
            to inspect the Planner, Researcher, Analyst, Reviewer pipeline, Shared Memory, and live
            agent logs.
          </div>
        )}
      </main>
    </div>
  );
}
