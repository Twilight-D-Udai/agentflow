import { useMemo, useState } from "react";
import {
  Activity,
  Check,
  Code2,
  Copy,
  Database,
  Download,
  FileText,
  ListChecks,
  XCircle,
} from "lucide-react";
import type { CodeArtifactItem, CodeBundleItem, TaskDetail } from "../types";

interface Props {
  task: TaskDetail;
  onCancel: (taskId: string) => void;
}

type TabKey = "response" | "code" | "subtasks" | "memory" | "activity";

export function TaskInspector({ task, onCancel }: Props) {
  const [activeTab, setActiveTab] = useState<TabKey>("response");
  const [copiedFile, setCopiedFile] = useState<string | null>(null);

  const codeBundles = useMemo(() => {
    const entry = task.memories.find((m) => m.memory_key === "code_artifacts");
    if (!entry || !Array.isArray(entry.value_json)) return [] as CodeBundleItem[];
    return entry.value_json as CodeBundleItem[];
  }, [task.memories]);

  const codeFiles = useMemo(() => {
    const all: CodeArtifactItem[] = [];
    for (const bundle of codeBundles) {
      if (Array.isArray(bundle.files)) {
        all.push(...bundle.files);
      }
    }
    return all;
  }, [codeBundles]);

  const handleCopyCode = async (filename: string, code: string) => {
    try {
      await navigator.clipboard.writeText(code);
      setCopiedFile(filename);
      setTimeout(() => setCopiedFile((prev) => (prev === filename ? null : prev)), 1800);
    } catch {
      // clipboard unavailable
    }
  };

  const handleDownloadFile = (filename: string, code: string) => {
    const blob = new Blob([code], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="card">
      <div className="tabs" style={{ justifyContent: "space-between", alignItems: "center" }}>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button
            type="button"
            className={`tab-btn ${activeTab === "response" ? "active" : ""}`}
            onClick={() => setActiveTab("response")}
          >
            <FileText size={15} />
            Final Response
          </button>
          <button
            type="button"
            className={`tab-btn ${activeTab === "code" ? "active" : ""}`}
            onClick={() => setActiveTab("code")}
          >
            <Code2 size={15} />
            Code Builder ({codeFiles.length})
          </button>
          <button
            type="button"
            className={`tab-btn ${activeTab === "subtasks" ? "active" : ""}`}
            onClick={() => setActiveTab("subtasks")}
          >
            <ListChecks size={15} />
            Subtasks ({task.subtasks.length})
          </button>
          <button
            type="button"
            className={`tab-btn ${activeTab === "memory" ? "active" : ""}`}
            onClick={() => setActiveTab("memory")}
          >
            <Database size={15} />
            Shared Memory ({task.memories.length})
          </button>
          <button
            type="button"
            className={`tab-btn ${activeTab === "activity" ? "active" : ""}`}
            onClick={() => setActiveTab("activity")}
          >
            <Activity size={15} />
            Activity Log ({task.activities.length})
          </button>
        </div>

        {(task.status === "running" || task.status === "queued") && (
          <button type="button" className="btn btn-danger" onClick={() => onCancel(task.id)}>
            <XCircle size={15} />
            Cancel Run
          </button>
        )}
      </div>

      {task.error_message && (
        <div className="error-banner" style={{ marginBottom: 14 }}>
          <strong>Execution Error:</strong> {task.error_message}
        </div>
      )}

      {activeTab === "response" && (
        <div>
          {task.final_response ? (
            <div className="final-markdown">{task.final_response}</div>
          ) : (
            <div style={{ color: "var(--text-muted)", fontSize: "0.9rem" }}>
              {task.status === "running" || task.status === "queued"
                ? "Agents are collaborating on your request. Switch to Subtasks or Activity Log to watch live progress..."
                : "No final response was generated for this task."}
            </div>
          )}
        </div>
      )}

      {activeTab === "code" && (
        <div>
          {codeFiles.length === 0 ? (
            <div style={{ color: "var(--text-muted)", fontSize: "0.88rem" }}>
              No code files generated for this run yet. Ask AgentFlow to build, create, or implement
              a script/tool to trigger the Builder Agent.
            </div>
          ) : (
            codeBundles.map((bundle) => (
              <div key={bundle.step_index} style={{ marginBottom: 16 }}>
                {bundle.summary && (
                  <p style={{ marginTop: 0, fontSize: "0.88rem", color: "var(--text-muted)" }}>
                    {bundle.summary}
                  </p>
                )}
                {bundle.files.map((file) => (
                  <div key={`${bundle.step_index}-${file.filename}`} className="memory-block">
                    <div className="subtask-head" style={{ marginBottom: 6 }}>
                      <div>
                        <strong>{file.filename}</strong>{" "}
                        <span className="badge badge-queued" style={{ marginLeft: 6 }}>
                          {file.language}
                        </span>
                        <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", marginTop: 3 }}>
                          {file.purpose}
                        </div>
                      </div>
                      <div style={{ display: "flex", gap: 8 }}>
                        <button
                          type="button"
                          className="btn"
                          style={{ padding: "5px 10px", fontSize: "0.78rem" }}
                          onClick={() => handleCopyCode(file.filename, file.code)}
                        >
                          {copiedFile === file.filename ? <Check size={14} /> : <Copy size={14} />}
                          {copiedFile === file.filename ? "Copied" : "Copy"}
                        </button>
                        <button
                          type="button"
                          className="btn"
                          style={{ padding: "5px 10px", fontSize: "0.78rem" }}
                          onClick={() => handleDownloadFile(file.filename, file.code)}
                        >
                          <Download size={14} />
                          Download
                        </button>
                      </div>
                    </div>
                    <pre className="memory-pre">{file.code}</pre>
                    {file.run_instructions && (
                      <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", marginTop: 8 }}>
                        Run: <code>{file.run_instructions}</code>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            ))
          )}
        </div>
      )}

      {activeTab === "subtasks" && (
        <div>
          {task.subtasks.length === 0 ? (
            <div style={{ color: "var(--text-muted)", fontSize: "0.88rem" }}>
              Waiting for Planner Agent to decompose subtasks...
            </div>
          ) : (
            task.subtasks.map((sub) => (
              <div key={sub.id || sub.step_index} className="subtask-card">
                <div className="subtask-head">
                  <div>
                    <strong>
                      Step {sub.step_index}: {sub.title}
                    </strong>
                    <div style={{ fontSize: "0.8rem", color: "var(--text-muted)", marginTop: 2 }}>
                      {sub.description}
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                    <span className="badge badge-queued">{sub.assigned_agent}</span>
                    <span className={`badge badge-${sub.status}`}>{sub.status}</span>
                  </div>
                </div>
                {sub.output && <div className="subtask-output">{sub.output}</div>}
              </div>
            ))
          )}
        </div>
      )}

      {activeTab === "memory" && (
        <div>
          {task.memories.length === 0 ? (
            <div style={{ color: "var(--text-muted)", fontSize: "0.88rem" }}>
              Shared memory is empty until agents begin publishing context.
            </div>
          ) : (
            task.memories.map((mem) => (
              <div key={mem.memory_key} className="memory-block">
                <div className="subtask-head">
                  <strong>{mem.memory_key}</strong>
                  <span className="badge badge-queued">Written by {mem.author_agent}</span>
                </div>
                <pre className="memory-pre">{JSON.stringify(mem.value_json, null, 2)}</pre>
              </div>
            ))
          )}
        </div>
      )}

      {activeTab === "activity" && (
        <div>
          {task.activities.length === 0 ? (
            <div style={{ color: "var(--text-muted)", fontSize: "0.88rem" }}>
              No agent activity recorded yet.
            </div>
          ) : (
            task.activities.map((act) => (
              <div key={act.id} className="activity-item">
                <span className="badge badge-queued">{act.agent_role}</span>
                <div>
                  <div style={{ fontWeight: 500 }}>{act.message}</div>
                  <div style={{ fontSize: "0.74rem", color: "var(--text-muted)", marginTop: 2 }}>
                    Action: {act.action}
                  </div>
                </div>
                <span style={{ fontSize: "0.74rem", color: "var(--text-muted)" }}>
                  {new Date(act.created_at).toLocaleTimeString()}
                </span>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
