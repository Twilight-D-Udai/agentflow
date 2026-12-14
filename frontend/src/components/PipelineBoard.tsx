import {
  Brain,
  CheckCircle2,
  ClipboardCheck,
  Code2,
  FileSearch,
  LineChart,
  Loader2,
  Sparkles,
} from "lucide-react";
import type { TaskDetail } from "../types";

interface Props {
  task: TaskDetail;
}

const STAGES = [
  {
    key: "planner",
    label: "Planner Agent",
    desc: "Decomposes goal into delegated subtasks",
    icon: Brain,
  },
  {
    key: "researcher",
    label: "Researcher Agent",
    desc: "Gathers facts, constraints & context",
    icon: FileSearch,
  },
  {
    key: "analyst",
    label: "Analyst Agent",
    desc: "Synthesizes insights, risks & strategy",
    icon: LineChart,
  },
  {
    key: "builder",
    label: "Builder Agent",
    desc: "Writes runnable code & implementation",
    icon: Code2,
  },
  {
    key: "reviewer",
    label: "Reviewer Agent",
    desc: "Audits accuracy & triggers revisions",
    icon: ClipboardCheck,
  },
  {
    key: "synthesizer",
    label: "Synthesizer",
    desc: "Compiles structured final response",
    icon: Sparkles,
  },
] as const;

export function PipelineBoard({ task }: Props) {
  const seenRoles = new Set(task.activities.map((a) => a.agent_role));

  return (
    <div className="card">
      <div className="composer-header" style={{ marginBottom: 14 }}>
        <div>
          <h2 style={{ marginBottom: 4 }}>{task.title}</h2>
          <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
            Provider: <strong>{task.provider}</strong> ({task.model}) · Revisions:{" "}
            <strong>
              {task.revision_count}/{task.max_revisions}
            </strong>
            {task.quality_score !== null ? (
              <>
                {" "}
                · Quality Score: <strong>{task.quality_score}/100</strong>
              </>
            ) : null}
          </div>
        </div>
        <span className={`badge badge-${task.status}`}>{task.status}</span>
      </div>

      <div className="pipeline-grid">
        {STAGES.map((stage) => {
          const Icon = stage.icon;
          const isActive = task.status === "running" && task.current_agent === stage.key;
          const isDone =
            (seenRoles.has(stage.key) && task.current_agent !== stage.key) ||
            (task.status === "completed" && stage.key !== "builder");

          return (
            <div
              key={stage.key}
              className={`agent-node ${isActive ? "active" : ""} ${isDone && !isActive ? "done" : ""}`}
            >
              <div className="agent-node-header">
                <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                  <Icon size={16} />
                  {stage.label}
                </span>
                {isActive ? (
                  <Loader2 size={15} className="spin" style={{ color: "var(--info)" }} />
                ) : isDone ? (
                  <CheckCircle2 size={15} style={{ color: "var(--success)" }} />
                ) : null}
              </div>
              <div className="agent-node-desc">{stage.desc}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
